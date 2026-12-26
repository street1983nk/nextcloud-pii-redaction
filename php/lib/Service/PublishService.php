<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\NotPermittedException;
use OCP\Lock\LockedException;
use Psr\Log\LoggerInterface;

/**
 * Puts the finished copy of a job next to its original (RESEARCH Entscheid 8).
 *
 * The bytes come from the container, which is outside the trust boundary:
 * they are copied into a temporary stream under a size ceiling while being
 * hashed, and only when sha256 and size are exactly what the container
 * reported in its ack is anything written. The write happens as the
 * initiator, through the user's own folder, so Nextcloud's permissions,
 * versions and quota answer as for an upload of that user. The original must
 * still be the version the job was started on, readable and not under a
 * download block, and its folder must allow creating files. The name comes
 * from Suffix and from the collision rule of the server, and OverwriteGuard
 * stops the write when a file of that name appeared since, so an existing file
 * is never overwritten.
 *
 * A process can die between the write and the publishing of the job. The next
 * attempt looks for the copy in the folder first and takes a file that has the
 * very bytes of the copy and belongs to no other job, instead of writing a
 * second one.
 *
 * The job may end while the copy is being written, or refuse to be stored.
 * Then nobody would hear of the copy, so it is deleted again, but only as long
 * as it is provably the file of this call and untouched (withdraw()). In doubt
 * it stays: a copy too many is harmless, a deleted file of the user is not. A
 * copy that was only found again stays too: the user may have made it.
 *
 * backend/tests/test_php_gates.py (rule 18) holds file creation to this file.
 */
final class PublishService {
	/** Ceiling of a copy (provisional, phase 2 hardens it). */
	public const MAX_OUTPUT_BYTES = 33554432;
	/** Above this the temporary stream moves from memory to a file. */
	private const TEMP_IN_MEMORY = 'php://temp/maxmemory:8388608';
	private const CHUNK_BYTES = 1048576;
	private const MAX_IDLE_READS = 1000;
	/** Free names tried when somebody else is faster every time. */
	private const MAX_NAMES = 5;

	public function __construct(
		private JobService $jobs,
		private ExAppService $exApp,
		private FileAccess $files,
		private ReaderContext $readerContext,
		private OverwriteGuard $guard,
		private LoggerInterface $logger,
	) {
	}

	public function publish(Job $job): void {
		if ($job->getStatusEnum() !== Status::Verified) {
			$this->logger->info('PII Redaction: publish skipped, job not verified', ['jobId' => $job->getId(), 'status' => $job->getStatus()]);
			return;
		}
		$jobId = $job->getId();
		$uid = $job->getInitiatorUid();

		$response = $this->exApp->output($jobId, $uid);
		if ($response === null) {
			// Away for a moment: CleanupJob queues the copy again.
			return;
		}
		if ($response === false) {
			$this->fail($job, Reason::BackendUnavailable);
			return;
		}

		$temp = fopen(self::TEMP_IN_MEMORY, 'w+b');
		if ($temp === false) {
			$this->fail($job, Reason::CheckError);
			return;
		}
		try {
			$copied = self::copyHashed($response->getBody(), $temp);
			if ($copied === null) {
				$this->fail($job, Reason::CheckError);
				return;
			}
			[$sha256, $size] = $copied;
			if ($size < $job->getOutputSize()) {
				// The connection broke off; a stream does not say so itself.
				$this->logger->warning('PII Redaction: copy broke off, trying again later', ['jobId' => $jobId]);
				return;
			}
			$expected = $job->getOutputSha256() ?? '';
			if ($expected === '' || !hash_equals($expected, $sha256) || $size !== $job->getOutputSize()) {
				$this->fail($job, Reason::CheckError);
				return;
			}

			$this->place($job, $uid, $temp, $sha256, $size);
		} finally {
			// newFile() hands the stream to the server, which closes it after
			// the copy; fclose() on a closed stream is a TypeError since PHP 8.
			if (is_resource($temp)) {
				fclose($temp);
			}
		}
	}

	/**
	 * Puts the copy into the folder and publishes the job, or ends it.
	 *
	 * @param resource $temp
	 */
	private function place(Job $job, string $uid, $temp, string $sha256, int $size): void {
		$outcome = $this->attempt($job, $uid, $temp, $sha256, $size);
		if ($outcome === null && $this->guard->startOver()) {
			$outcome = $this->attempt($job, $uid, $temp, $sha256, $size);
		}
		if ($outcome === null) {
			// CleanupJob queues it again, for another process.
			$this->logger->warning('PII Redaction: copy not written now, trying again later', ['jobId' => $job->getId()]);
			return;
		}

		[$reason, $copy, $written] = $outcome;
		if ($reason === Reason::OriginalDeleted) {
			$this->jobs->toCancelled($job, $reason);
			return;
		}
		if ($reason === Reason::OriginalChanged) {
			$this->jobs->toStale($job);
			return;
		}
		if ($reason !== null) {
			$this->fail($job, $reason);
			return;
		}

		$published = false;
		try {
			$published = $this->jobs->toPublished($job, $copy['id']);
		} finally {
			// Also when it throws; PublishJob ends the job then.
			if (!$published) {
				$this->withdraw($job->getId(), $uid, $copy, $written, $sha256, $size);
			}
		}
	}

	/**
	 * The checks on the original and the write, as the initiator. The file of
	 * the copy comes with whether this very call wrote it. Null when nothing
	 * was written and a later attempt may do better: the write would not have
	 * been guarded, or somebody holds a lock on one of the files.
	 *
	 * @param resource $temp
	 * @return array{0: Reason, 1: null, 2: false}|array{0: null, 1: array{id: int, path: string, etag: string}, 2: bool}|null
	 */
	private function attempt(Job $job, string $uid, $temp, string $sha256, int $size): ?array {
		$original = $this->files->resolve($uid, $job->getFileId());
		if ($original === null) {
			return [Reason::OriginalDeleted, null, false];
		}

		try {
			return $this->readerContext->actAs($uid, function () use ($job, $original, $temp, $sha256, $size): ?array {
				if ($original->getEtag() !== $job->getFileEtag()) {
					return [Reason::OriginalChanged, null, false];
				}
				if ($this->files->downloadBlocked($original)) {
					return [Reason::DownloadBlocked, null, false];
				}
				$folder = $original->getParent();
				if (!$folder->isCreatable()) {
					return [Reason::TargetNotWritable, null, false];
				}
				$name = Suffix::outputName($original->getName(), $job->getModeEnum(), $job->getLangEnum());
				if ($job->getAttempts() > 0) {
					$found = $this->findAgain($folder, $name, $original->getId(), $sha256, $size);
					if ($found !== null) {
						return [null, self::describe($found), false];
					}
				}
				return $this->guard->hears($original) ? $this->write($job->getId(), $folder, $name, $temp) : null;
			});
		} catch (LockedException) {
			return null;
		}
	}

	/**
	 * @param resource $temp
	 * @return array{0: Reason, 1: null, 2: false}|array{0: null, 1: array{id: int, path: string, etag: string}, 2: bool}
	 */
	private function write(int $jobId, Folder $folder, string $name, $temp): array {
		try {
			for ($names = 0; $names < self::MAX_NAMES; $names++) {
				$free = $folder->getNonExistingName($name);
				rewind($temp);
				$created = $this->guard->create($folder->getPath() . '/' . $free, $temp, static fn (): File => $folder->newFile($free, $temp));
				if ($created === null) {
					continue;
				}
				[$file, $guarded] = $created;
				if (!$guarded) {
					// Then the file may have been there before.
					$this->logger->warning('PII Redaction: copy written without protection', ['jobId' => $jobId]);
				}
				return [null, self::describe($file), $guarded];
			}
		} catch (NotPermittedException) {
		}
		return [Reason::TargetNotWritable, null, false];
	}

	/**
	 * The copy an earlier attempt wrote before its process died, or null.
	 * Nothing is written or deleted here.
	 */
	private function findAgain(Folder $folder, string $name, int $originalId, string $sha256, int $size): ?File {
		// The process may have died before the server knew of its file. Asking
		// for it by name lets the server look at the storage: the first name,
		// and the one before the next free name.
		$folder->nodeExists($name);
		$folder->nodeExists((string)preg_replace_callback(
			'/\((\d+)\)(?!.*\(\d+\))/s',
			static fn (array $number): string => '(' . ((int)$number[1] - 1) . ')',
			$folder->getNonExistingName($name),
		));
		foreach ($folder->getDirectoryListing() as $node) {
			if ($node instanceof File && $node->getId() !== $originalId && $node->getSize() === $size
				&& !$this->jobs->isOutput($node->getId()) && self::holds($node, $sha256, $size)) {
				return $node;
			}
		}
		return null;
	}

	/** @return array{id: int, path: string, etag: string} */
	private static function describe(File $file): array {
		return ['id' => $file->getId(), 'path' => $file->getPath(), 'etag' => $file->getEtag()];
	}

	/**
	 * Deletes the copy of this call as its initiator, a normal deletion with
	 * the trash bin of the server. No transaction is open here, and a failure
	 * leaves the copy where it is and the job as it was.
	 *
	 * @param array{id: int, path: string, etag: string} $copy as it was right after the write
	 * @param bool $written whether this very call wrote it, else it stays
	 */
	private function withdraw(int $jobId, string $uid, array $copy, bool $written, string $sha256, int $size): void {
		try {
			// toPublished() can fail after it stored the job, with the
			// notification, and another job may have found the copy again:
			// then it belongs to that job.
			if ($this->jobs->isOutput($copy['id'])) {
				return;
			}
			if (!$written) {
				$this->logger->info('PII Redaction: copy stays, its job was not published', ['jobId' => $jobId]);
				return;
			}
			$gone = $this->readerContext->actAs($uid, function () use ($uid, $copy, $sha256, $size): ?bool {
				// The bytes first, they take the longest; id, path and etag
				// are looked up again right before the deletion.
				$file = $this->files->resolve($uid, $copy['id']);
				if ($file === null || !self::holds($file, $sha256, $size)) {
					return null;
				}
				$file = $this->files->resolve($uid, $copy['id']);
				if ($file === null || $file->getPath() !== $copy['path'] || $file->getEtag() !== $copy['etag']) {
					return null;
				}
				$folder = $file->getParent();
				$name = $file->getName();
				$file->delete();
				// A listener can stop the deletion, and the server does not
				// say so. A failing question ends in the catch below.
				return !$folder->nodeExists($name);
			});
			if ($gone === true) {
				$this->logger->info('PII Redaction: copy of an ended job deleted', ['jobId' => $jobId]);
			} elseif ($gone === false) {
				$this->logger->warning('PII Redaction: copy of an ended job not deleted', ['jobId' => $jobId]);
			} else {
				$this->logger->warning('PII Redaction: copy of an ended job kept, it was changed', ['jobId' => $jobId]);
			}
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: copy of an ended job not deleted', ['jobId' => $jobId, 'class' => $e::class]);
		}
	}

	/** Whether the storage holds exactly these bytes under $file now. */
	private static function holds(File $file, string $sha256, int $size): bool {
		$stream = $file->fopen('rb');
		if (!is_resource($stream)) {
			return false;
		}
		try {
			$hash = hash_init('sha256');
			return hash_update_stream($hash, $stream, $size + 1) === $size && hash_equals($sha256, hash_final($hash));
		} finally {
			fclose($stream);
		}
	}

	/**
	 * Copies a body (stream or string) into $temp, at most MAX_OUTPUT_BYTES,
	 * and returns [sha256, size] of what arrived, or null when it is larger or
	 * no body at all.
	 *
	 * @param resource $temp
	 * @return array{0: string, 1: int}|null
	 */
	private static function copyHashed(mixed $body, $temp): ?array {
		$hash = hash_init('sha256');
		$size = 0;
		if (is_string($body)) {
			$size = strlen($body);
			if ($size > self::MAX_OUTPUT_BYTES || fwrite($temp, $body) !== $size) {
				return null;
			}
			hash_update($hash, $body);
			return [hash_final($hash), $size];
		}
		if (!is_resource($body)) {
			return null;
		}
		$idle = 0;
		while (!feof($body)) {
			$chunk = fread($body, self::CHUNK_BYTES);
			// A stream that neither ends nor delivers must not spin forever.
			if ($chunk === false || ($chunk === '' && ++$idle > self::MAX_IDLE_READS)) {
				break;
			}
			$size += strlen($chunk);
			if ($size > self::MAX_OUTPUT_BYTES) {
				return null;
			}
			if ($chunk !== '' && fwrite($temp, $chunk) !== strlen($chunk)) {
				return null;
			}
			hash_update($hash, $chunk);
		}
		return [hash_final($hash), $size];
	}

	private function fail(Job $job, Reason $reason): void {
		$this->logger->warning('PII Redaction: copy not placed', ['jobId' => $job->getId(), 'reason' => $reason->value]);
		$this->jobs->toFailed($job, $reason);
	}
}
