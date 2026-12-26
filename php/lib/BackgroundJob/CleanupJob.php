<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\BackgroundJob;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Db\RetriedTransaction;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCP\AppFramework\Db\TTransactional;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\IJobList;
use OCP\BackgroundJob\TimedJob;
use OCP\IDBConnection;
use Psr\Log\LoggerInterface;

/**
 * Ends every unfinished job the retention has run out for (JobMapper::due), so
 * that its working files are deleted even when nobody comes back and no file
 * event was sent: a share was withdrawn, the container gone.
 *
 * Before that it ends every open job whose original is gone from the file
 * cache, without waiting for the retention. The server tells nobody when the
 * files of a deleted user go or groupfolders deletes a whole team folder
 * (measured, OriginalGoneTest); FileLifecycleListener never hears of those. A
 * file id is not given out twice, so such a job could not go on anyway.
 *
 * Between the two it queues finished copies again whose background job is lost
 * or got no answer from the backend (owner decision 26.12.2026: after an hour,
 * at most three times, then the job fails). Before the retention, or a copy
 * that was lost while cron stood still would end instead of being placed.
 *
 * Registered in appinfo/info.xml. Every hour, and not only in the maintenance
 * window: files that contain personal data do not wait for the night.
 *
 * This only picks the jobs. Whether one really expires is decided by the UPDATE
 * of JobService::toExpired(), which asks for state and age again: a job that
 * was claimed or approved after the page was read stays. A copy is looked at
 * again while its row is held.
 */
final class CleanupJob extends TimedJob {
	use TTransactional;

	public const PAGE_SIZE = 100;
	private const INTERVAL_SECONDS = 3600;
	/** For a finished copy that only waits for cron (owner decision 26.12.2026). */
	private const EXTRA_SECONDS = 86400;
	/** How long a copy stands still before it is queued again, longer than any run of PublishJob. */
	private const IDLE_COPY_SECONDS = 3600;
	/** Before a missing file is asked for again. */
	private const SECOND_LOOK_SECONDS = 2;

	public function __construct(
		ITimeFactory $time,
		private JobMapper $jobs,
		private JobService $service,
		private FileAccess $files,
		private IDBConnection $db,
		private IJobList $jobList,
		private LoggerInterface $logger,
	) {
		parent::__construct($time);
		$this->setInterval(self::INTERVAL_SECONDS);
		$this->setAllowParallelRuns(false);
		$this->setTimeSensitivity(self::TIME_SENSITIVE);
	}

	/**
	 * @param mixed $argument
	 */
	protected function run($argument): void {
		$this->endWithoutOriginal();
		$this->queueLostCopies();
		$this->endDue();
	}

	/**
	 * No answer ends nothing: only a complete one says that a file is gone,
	 * and only twice. With a file cache spread over shards the row of a moved
	 * file is nowhere for a moment, and a replica may lag behind; inside a
	 * transaction the server asks the primary database.
	 */
	private function endWithoutOriginal(): void {
		try {
			$gone = $this->files->gone($this->jobs->openFileIds());
			if ($gone === []) {
				return;
			}
			sleep(self::SECOND_LOOK_SECONDS);
			$gone = $this->atomic(fn (): array => $this->files->gone($gone), $this->db);
		} catch (\Throwable $e) {
			$this->logger->error('PII Redaction: missing originals not looked up', ['class' => $e::class]);
			return;
		}
		foreach ($gone as $fileId) {
			try {
				$jobs = $this->jobs->findOpenByFile($fileId);
			} catch (\Throwable $e) {
				$this->logger->error('PII Redaction: jobs without original not read', ['fileId' => $fileId, 'class' => $e::class]);
				continue;
			}
			foreach ($jobs as $job) {
				try {
					$this->service->toCancelled($job, Reason::OriginalDeleted);
				} catch (\Throwable $e) {
					$this->logger->error('PII Redaction: job without original not ended', ['jobId' => $job->getId(), 'class' => $e::class]);
				}
			}
		}
	}

	private function queueLostCopies(): void {
		$last = 0;
		do {
			try {
				$page = $this->jobs->findIdleCopies($this->time->getTime() - self::IDLE_COPY_SECONDS, $last, self::PAGE_SIZE);
			} catch (\Throwable $e) {
				$this->logger->error('PII Redaction: lost copies not looked up', ['class' => $e::class]);
				return;
			}
			foreach ($page as $job) {
				$last = $job->getId();
				try {
					$this->queueAgain($job);
				} catch (\Throwable $e) {
					$this->logger->error('PII Redaction: copy not queued again', ['jobId' => $job->getId(), 'class' => $e::class]);
				}
			}
		} while (count($page) === self::PAGE_SIZE);
	}

	private function queueAgain(Job $read): void {
		if ($read->getAttempts() >= JobMapper::MAX_ATTEMPTS) {
			$this->service->toFailed($read, Reason::RepeatedlyStuck, fn (): bool => $this->holdLost($read->getId()) !== null);
			return;
		}
		$transaction = new RetriedTransaction($this->db, $this->logger);
		$transaction->run(function () use ($read): void {
			$job = $this->holdLost($read->getId());
			if ($job === null) {
				return;
			}
			$job->setAttempts($job->getAttempts() + 1);
			$job->setUpdatedAt($this->time->getTime());
			$job->setExpiresAt(0);
			$this->jobs->updateFrom($job, [Status::Verified->value]);
			$this->jobList->add(PublishJob::class, ['jobId' => $job->getId()]);
		});
	}

	/**
	 * The job, held until the transaction ends, when its copy is lost: still
	 * verified, nothing happened for an hour, and no background job waits. A
	 * running one is not on the list either, but its start is a change.
	 */
	private function holdLost(int $id): ?Job {
		$job = $this->jobs->hold($id);
		$lost = $job->getStatusEnum() === Status::Verified
			&& $job->getUpdatedAt() <= $this->time->getTime() - self::IDLE_COPY_SECONDS
			&& !$this->jobList->has(PublishJob::class, ['jobId' => $id]);
		return $lost ? $job : null;
	}

	private function endDue(): void {
		$last = 0;
		do {
			try {
				$page = $this->jobs->findDue($last, self::PAGE_SIZE);
			} catch (\Throwable $e) {
				$this->logger->error('PII Redaction: cleanup stopped', ['class' => $e::class]);
				return;
			}
			foreach ($page as $job) {
				// The next page starts behind the last one read, so a job that
				// fails is not read again and again in place of the others.
				$last = $job->getId();
				try {
					$this->end($job);
				} catch (\Throwable $e) {
					$this->logger->error('PII Redaction: job not expired', ['jobId' => $job->getId(), 'class' => $e::class]);
				}
			}
		} while (count($page) === self::PAGE_SIZE);
	}

	/**
	 * After a long pause of cron this may run before the PublishJob of a
	 * finished copy ever did. The copy gets one more day, once.
	 */
	private function end(Job $job): void {
		if ($job->getStatusEnum() === Status::Verified && $job->getExpiresAt() === 0
			&& $this->jobList->has(PublishJob::class, ['jobId' => $job->getId()])) {
			$this->jobs->postpone($job, $this->time->getTime() + self::EXTRA_SECONDS);
			return;
		}
		$this->service->toExpired($job);
	}
}
