<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\BackgroundJob;

use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\PublishService;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\QueuedJob;
use OCP\IUserManager;
use OCP\IUserSession;
use Psr\Log\LoggerInterface;

/**
 * Places the copy of one verified job, queued by QueueController on
 * ack(verified). It runs once in cron, not in the request of the container,
 * so a slow storage never holds the queue (T-01-14-06).
 *
 * The server takes the row off the job list before run(). Whatever stops the
 * run after that leaves the job verified with nothing waiting for it, and
 * CleanupJob queues the copy again.
 *
 * Argument: ['jobId' => int]. Anything else is dropped without a trace of
 * its content.
 */
final class PublishJob extends QueuedJob {
	public function __construct(
		ITimeFactory $time,
		private PublishService $publisher,
		private JobMapper $jobs,
		private JobService $service,
		private LoggerInterface $logger,
		private IUserSession $session,
		private IUserManager $users,
	) {
		parent::__construct($time);
	}

	/**
	 * @param mixed $argument
	 */
	protected function run($argument): void {
		$jobId = is_array($argument) ? ($argument['jobId'] ?? null) : null;
		if (!is_int($jobId) || $jobId <= 0) {
			$this->logger->warning('PII Redaction: publish job without a usable job id');
			return;
		}

		// First of all, so that the time without a trace of this run is short.
		if (!$this->jobs->startCopy($jobId)) {
			$this->logger->info('PII Redaction: publish job for a job that is not verified', ['jobId' => $jobId]);
			return;
		}

		try {
			$job = $this->jobs->find($jobId);
			// As in a request of the initiator. The session of cron has no
			// user, and then an external storage has no owner: the trash bin
			// throws in the middle of a deletion, and stays off for whatever
			// this process deletes afterwards.
			$this->session->setUser($this->users->get($job->getInitiatorUid()));
			$this->publisher->publish($job);
		} catch (\Throwable $e) {
			// Only the class, never the message: a storage message is where a
			// user path shows up, and getFile() can name a server path too.
			$this->logger->error('PII Redaction: publishing failed', ['jobId' => $jobId, 'class' => $e::class]);
			$this->endAfterTheLast($jobId);
		} finally {
			$this->session->setUser(null);
		}
	}

	/**
	 * A storage or a database may fail for a moment, so only the last attempt
	 * ends the job, as check_error. A second failure here is logged with its
	 * class and left alone.
	 */
	private function endAfterTheLast(int $jobId): void {
		try {
			$job = $this->jobs->find($jobId);
			if ($job->getStatusEnum()->isOpen() && $job->getAttempts() >= JobMapper::MAX_ATTEMPTS) {
				$this->service->toFailed($job, Reason::CheckError);
			}
		} catch (\Throwable $e) {
			$this->logger->error('PII Redaction: failed publish job could not be closed', ['jobId' => $jobId, 'class' => $e::class]);
		}
	}
}
