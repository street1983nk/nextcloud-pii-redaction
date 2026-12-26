<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCP\Files\File;
use OCP\Files\NotPermittedException;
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
 * from Suffix and from the collision rule of the server, so an existing file
 * is never overwritten.
 *
 * The job may end while the copy is being written, or refuse to be stored.
 * Then nobody would hear of the copy, so it is deleted again, but only as long
 * as it is provably the file of this call and untouched (withdraw()). In doubt
 * it stays: a copy too many is harmless, a deleted file of the user is not.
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
			rewind($temp);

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
	 * The checks on the original and the write, as the initiator.
	 *
	 * @param resource $temp
	 */
	private function place(Job $job, string $uid, $temp, string $sha256, int $size): void {
		$original = $this->files->resolve($uid, $job->getFileId());
		if ($original === null) {
			$this->jobs->toCancelled($job, Reason::OriginalDeleted);
			return;
		}

		/** @var array{0: Reason, 1: null}|array{0: null, 1: array{id: int, path: string, etag: string}} $outcome */
		$outcome = $this->readerContext->actAs($uid, function () use ($job, $original, $temp): array {
			if ($original->getEtag() !== $job->getFileEtag()) {
				return [Reason::OriginalChanged, null];
			}
			if ($this->files->downloadBlocked($original)) {
				return [Reason::DownloadBlocked, null];
			}
			$folder = $original->getParent();
			if (!$folder->isCreatable()) {
				return [Reason::TargetNotWritable, null];
			}
			$name = $folder->getNonExistingName(
				Suffix::outputName($original->getName(), $job->getModeEnum(), $job->getLangEnum()),
			);
			try {
				$created = $folder->newFile($name, $temp);
			} catch (NotPermittedException) {
				return [Reason::TargetNotWritable, null];
			}
			return [null, ['id' => $created->getId(), 'path' => $created->getPath(), 'etag' => $created->getEtag()]];
		});

		[$reason, $copy] = $outcome;
		if ($reason === Reason::OriginalChanged) {
			$this->jobs->toStale($job);
			return;
		}
		if ($reason !== null) {
			$this->fail($job, $reason);
			return;
		}

		try {
			$published = $this->jobs->toPublished($job, $copy['id']);
		} catch (\Throwable $e) {
			$this->withdraw($job->getId(), $uid, $copy, $sha256, $size);
			// PublishJob ends the job.
			throw $e;
		}
		if (!$published) {
			$this->withdraw($job->getId(), $uid, $copy, $sha256, $size);
		}
	}

	/**
	 * Deletes the copy of this call as its initiator, a normal deletion with
	 * the trash bin of the server. No transaction is open here, and a failure
	 * leaves the copy where it is and the job as it was.
	 *
	 * @param array{id: int, path: string, etag: string} $copy as it was right after the write
	 */
	private function withdraw(int $jobId, string $uid, array $copy, string $sha256, int $size): void {
		try {
			// toPublished() can fail after it stored the job, with the
			// notification: then the copy belongs to a published job.
			if ($this->jobs->hasPublished($jobId, $copy['id'])) {
				return;
			}
			$deleted = $this->readerContext->actAs($uid, function () use ($uid, $copy, $sha256, $size): bool {
				// The bytes first, they take the longest; id, path and etag
				// are looked up again right before the deletion.
				$file = $this->files->resolve($uid, $copy['id']);
				if ($file === null || !self::holds($file, $sha256, $size)) {
					return false;
				}
				$file = $this->files->resolve($uid, $copy['id']);
				if ($file === null || $file->getPath() !== $copy['path'] || $file->getEtag() !== $copy['etag']) {
					return false;
				}
				$file->delete();
				return true;
			});
			if ($deleted) {
				$this->logger->info('PII Redaction: copy of an ended job deleted', ['jobId' => $jobId]);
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
