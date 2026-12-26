<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\BackgroundJob;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\IJobList;
use OCP\BackgroundJob\TimedJob;
use Psr\Log\LoggerInterface;

/**
 * Ends every unfinished job the retention has run out for (JobMapper::due), so
 * that its working files are deleted even when nobody comes back and no file
 * event was sent: a share was withdrawn, a user deleted, the container gone.
 *
 * Registered in appinfo/info.xml. Every hour, and not only in the maintenance
 * window: files that contain personal data do not wait for the night.
 *
 * This only picks the jobs. Whether one really ends is decided by the UPDATE
 * of JobService::toExpired(), which asks for state and age again: a job that
 * was claimed or approved after the page was read stays.
 */
final class CleanupJob extends TimedJob {
	public const PAGE_SIZE = 100;
	private const INTERVAL_SECONDS = 3600;
	/** For a finished copy that only waits for cron (owner decision 26.12.2026). */
	private const EXTRA_SECONDS = 86400;

	public function __construct(
		ITimeFactory $time,
		private JobMapper $jobs,
		private JobService $service,
		private FileAccess $files,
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
