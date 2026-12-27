<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCP\AppFramework\Utility\ITimeFactory;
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
 * from Suffix, with a number behind it when it is taken, and OverwriteGuard
 * stops the write when a file of that name appeared since, so an existing file
 * is never overwritten.
 *
 * What may pass leaves the job verified, for CleanupJob to queue again until
 * its limit: no answer from the container, a storage that fails, an original
 * out of reach that is not deleted, a file somebody has locked.
 *
 * A process can die between the write and the publishing of the job. The next
 * attempt looks for the copy in the folder first and takes a file that has the
 * very bytes of the copy and belongs to no other job, instead of writing a
 * second one. A write that broke off leaves a part of the copy; it is deleted
 * right away, but only when OverwriteGuard heard this call create it and its
 * bytes are the beginning of the copy.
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
	/**
	 * The time limit of the request (ExAppService) holds for each read of a
	 * stream alone. The whole copy gets this long and one second more for every
	 * COPY_MIN_BYTES_PER_SECOND that have arrived, ten minutes at the most for
	 * the largest one. Same rule and same rate as for the source in the
	 * container (nc.py).
	 */
	private const COPY_GRACE_SECONDS = 120;
	private const COPY_MIN_BYTES_PER_SECOND = 65536;
	/** Free names tried when somebody else is faster every time. */
	private const MAX_NAMES = 5;

	public function __construct(
		private JobService $jobs,
		private ExAppService $exApp,
		private FileAccess $files,
		private ReaderContext $readerContext,
		private OverwriteGuard $guard,
		private ITimeFactory $time,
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

		$temp = fopen(self::TEMP_IN_MEMORY, 'w+b');
		try {
			$copied = $temp === false ? false : $this->copyHashed($response->getBody(), $temp);
			if ($temp === false || $copied === false) {
				// The temporary folder is full.
				$this->logger->warning('PII Redaction: copy not buffered, trying again later', ['jobId' => $jobId]);
				return;
			}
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
		if ($outcome === false && $this->guard->startOver()) {
			$outcome = $this->attempt($job, $uid, $temp, $sha256, $size);
		}
		if (!is_array($outcome)) {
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
			// Also when it throws; the next attempt writes it anew.
			if (!$published) {
				$this->withdraw($job->getId(), $uid, $copy, $written, $sha256, $size);
			}
		}
	}

	/**
	 * The checks on the original and the write, as the initiator. The file of
	 * the copy comes with whether this very call wrote it. False when the write
	 * would not have been guarded and nothing was written; null when a later
	 * attempt may do better, and the copy may even lie there already.
	 *
	 * @param resource $temp
	 * @return array{0: Reason, 1: null, 2: false}|array{0: null, 1: array{id: int, path: string, etag: string}, 2: bool}|false|null
	 */
	private function attempt(Job $job, string $uid, $temp, string $sha256, int $size): array|false|null {
		$original = $this->files->resolve($uid, $job->getFileId());
		if ($original === null) {
			if ($this->files->gone([$job->getFileId()]) !== []) {
				return [Reason::OriginalDeleted, null, false];
			}
			// Its storage may be back in an hour, a withdrawn share will not.
			return $job->getAttempts() < JobMapper::MAX_ATTEMPTS ? null : [Reason::NotReadable, null, false];
		}

		try {
			return $this->readerContext->actAs($uid, function () use ($job, $uid, $original, $temp, $sha256, $size): array|false|null {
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
				return $this->guard->hears($original) ? $this->write($job->getId(), $uid, $original, $folder, $name, $temp, $size) : false;
			});
		} catch (LockedException) {
			return null;
		}
	}

	/**
	 * @param resource $temp
	 * @return array{0: Reason, 1: null, 2: false}|array{0: null, 1: array{id: int, path: string, etag: string}, 2: bool}|null
	 */
	private function write(int $jobId, string $uid, File $original, Folder $folder, string $name, $temp, int $size): ?array {
		$path = $original->getPath();
		for ($names = 0; $names < self::MAX_NAMES; $names++) {
			if (self::isFull($folder, $size)) {
				return [Reason::StorageFull, null, false];
			}
			$free = self::freeName($folder, $name);
			$body = self::duplicate($temp, $size);
			if ($body === null) {
				return null;
			}
			$refused = null;
			try {
				$created = $this->guard->create($folder->getPath() . '/' . $free, $body, static fn (): File => $folder->newFile($free, $body));
				if ($created === null) {
					continue;
				}
				[$file, $guarded] = $created;
				if (!$guarded) {
					// Then the file may have been there before.
					$this->logger->warning('PII Redaction: copy written without protection', ['jobId' => $jobId]);
				}
				// Not every server says that it stored only a part. Other
				// bytes come from somebody who changed the copy already, and
				// a short file nobody can look into is no copy.
				if ($file->getSize() >= $size || self::begins($temp, $file, $size) === false) {
					return [null, self::describe($file), $guarded];
				}
			} catch (\Throwable $e) {
				$refused = $e;
			} finally {
				// The server closes it after the write; fclose() on a closed
				// stream is a TypeError since PHP 8.
				if (is_resource($body)) {
					fclose($body);
				}
			}

			// Without a word of the guard and without a file from the server
			// nothing was written, and a file of that name is somebody else's.
			$left = $refused === null || $this->guard->began() ? $this->clear($jobId, $uid, $folder, $free, $temp, $size) : null;
			if ($refused !== null && !$refused instanceof NotPermittedException) {
				throw $refused;
			}
			if ($left === $size) {
				// All of it is there, the next attempt takes it.
				return null;
			}
			if (self::isFull($folder, $size)) {
				return [Reason::StorageFull, null, false];
			}
			if ($left !== null || $refused === null || $this->files->resolve($uid, $original->getId())?->getPath() !== $path) {
				// It broke off, or the folder moved in between.
				return null;
			}
			break;
		}
		return [Reason::TargetNotWritable, null, false];
	}

	/**
	 * The size of what a failed write left under this name, null when nothing
	 * is there. A part of the copy is deleted when this call provably made it.
	 * Without a byte in it nothing proves that, an empty file may be one of the
	 * user.
	 *
	 * @param resource $temp
	 */
	private function clear(int $jobId, string $uid, Folder $folder, string $name, $temp, int $size): ?int {
		try {
			$file = $folder->nodeExists($name) ? $folder->get($name) : null;
			if (!$file instanceof File) {
				return null;
			}
			$left = (int)$file->getSize();
			if ($left < $size) {
				$gone = $left > 0 && $this->guard->began()
					&& $this->remove($uid, self::describe($file), static fn (File $part): bool => self::begins($temp, $part, $size) === true) === true;
				if ($gone) {
					$this->logger->info('PII Redaction: incomplete copy deleted', ['jobId' => $jobId]);
				} else {
					$this->logger->warning('PII Redaction: incomplete copy not deleted', ['jobId' => $jobId]);
				}
			}
			return $left;
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: incomplete copy not deleted', ['jobId' => $jobId, 'class' => $e::class]);
			return null;
		}
	}

	/** Whether the storage is known to have less room than that. */
	private static function isFull(Folder $folder, int $size): bool {
		$free = $folder->getFreeSpace();
		return is_numeric($free) && $free >= 0 && $free < $size;
	}

	/**
	 * The number stands behind the suffix. The rule of the server raises any
	 * number in the name, and the copy of "Akte (3).pdf" would be named like
	 * the copy of "Akte (4).pdf".
	 */
	private static function freeName(Folder $folder, string $name): string {
		$free = $name;
		for ($number = 2; $folder->nodeExists($free); $number++) {
			$free = Suffix::numbered($name, $number);
		}
		return $free;
	}

	/**
	 * The server closes the stream it writes from, and a failed write needs
	 * the bytes again.
	 *
	 * @param resource $temp
	 * @return resource|null
	 */
	private static function duplicate($temp, int $size) {
		$body = fopen(self::TEMP_IN_MEMORY, 'w+b');
		if ($body === false) {
			return null;
		}
		rewind($temp);
		if (stream_copy_to_stream($temp, $body) !== $size) {
			fclose($body);
			return null;
		}
		rewind($body);
		return $body;
	}

	/**
	 * The copy an earlier attempt wrote before its process died, or null.
	 * Nothing is written or deleted here.
	 */
	private function findAgain(Folder $folder, string $name, int $originalId, string $sha256, int $size): ?File {
		// The process may have died before the server knew of its file. Asking
		// for the free name lets the server look for every one before it.
		self::freeName($folder, $name);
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
			$gone = $this->readerContext->actAs($uid, fn (): ?bool => $this->remove(
				$uid,
				$copy,
				static fn (File $file): bool => self::holds($file, $sha256, $size),
			));
			if ($gone === true) {
				$this->logger->info('PII Redaction: copy of an ended job deleted', ['jobId' => $jobId]);
			} elseif ($gone === false) {
				$this->logger->warning('PII Redaction: copy of an ended job not deleted', ['jobId' => $jobId]);
			} else {
				// Changed, renamed, taken by another job or gone already.
				$this->logger->warning('PII Redaction: copy of an ended job not touched, it is not as this app left it', ['jobId' => $jobId]);
			}
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: copy of an ended job not deleted', ['jobId' => $jobId, 'class' => $e::class]);
		}
	}

	/**
	 * Deletes a file of this call, null when it is not that file any more or
	 * belongs to a job, false when it is still there afterwards.
	 *
	 * @param array{id: int, path: string, etag: string} $copy
	 * @param \Closure(File): bool $untouched whether it has the bytes of this call
	 */
	private function remove(string $uid, array $copy, \Closure $untouched): ?bool {
		// The bytes first, they take the longest; everything else is looked
		// up again right before the deletion.
		$file = $this->files->resolve($uid, $copy['id']);
		if ($file === null || !$untouched($file)) {
			return null;
		}
		$file = $this->files->resolve($uid, $copy['id']);
		if ($file === null || $file->getPath() !== $copy['path'] || $file->getEtag() !== $copy['etag']) {
			return null;
		}
		$folder = $file->getParent();
		$name = $file->getName();
		if ($this->jobs->isOutput($copy['id'])) {
			return null;
		}
		$file->delete();
		// A listener can stop the deletion, and the server does not say so.
		return !$folder->nodeExists($name);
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
	 * Whether the file has the first bytes of the copy and no others, null
	 * when nobody can tell now.
	 *
	 * @param resource $temp
	 */
	private static function begins($temp, File $part, int $size): ?bool {
		$stream = $part->fopen('rb');
		if (!is_resource($stream)) {
			return null;
		}
		try {
			[$found, $wanted] = [hash_init('sha256'), hash_init('sha256')];
			$length = hash_update_stream($found, $stream, $size);
			rewind($temp);
			if (hash_update_stream($wanted, $temp, $length) !== $length) {
				return null;
			}
			return $length < $size && hash_equals(hash_final($wanted), hash_final($found));
		} finally {
			fclose($stream);
		}
	}

	/**
	 * Copies a body (stream or string) into $temp, at most MAX_OUTPUT_BYTES,
	 * and returns [sha256, size] of what arrived, null when it is larger or no
	 * body at all, false when $temp did not take it. A body slower than
	 * COPY_MIN_BYTES_PER_SECOND ends like one whose connection broke off.
	 *
	 * @param resource $temp
	 * @return array{0: string, 1: int}|false|null
	 */
	private function copyHashed(mixed $body, $temp): array|false|null {
		$hash = hash_init('sha256');
		$size = 0;
		if (is_string($body)) {
			$size = strlen($body);
			if ($size > self::MAX_OUTPUT_BYTES) {
				return null;
			}
			if (fwrite($temp, $body) !== $size) {
				return false;
			}
			hash_update($hash, $body);
			return [hash_final($hash), $size];
		}
		if (!is_resource($body)) {
			return null;
		}
		$idle = 0;
		$started = $this->time->getTime();
		while (!feof($body)) {
			if ($this->time->getTime() - $started > self::COPY_GRACE_SECONDS + intdiv($size, self::COPY_MIN_BYTES_PER_SECOND)) {
				break;
			}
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
				return false;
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
