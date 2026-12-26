<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCA\PiiRedaction\AppInfo\Application;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Db\RetriedTransaction;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Subject;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\IDBConnection;
use OCP\Notification\IManager;
use OCP\Notification\INotification;
use Psr\Log\LoggerInterface;

/**
 * Sends and removes the one notification a job has at a time.
 *
 * A notification carries the app, the initiator, the object ('job', id) and
 * a subject from the closed list, nothing else: no file name, no path, no
 * parameter (owner decision 07.11.2026). The notifier of plan 14 builds the
 * text and the link to the review page from these words alone.
 *
 * Several processes may announce the same job at once (the container, a file
 * write, cron, a reader). They take turns on the row of the job, and each one
 * announces only what the job still is by then; a late one is dropped (owner
 * decision 26.12.2026, run 51801034504).
 *
 * A notification is a courtesy. A failure to send one is logged with the
 * class only and never stops the state change that asked for it: the state is
 * stored before, outside the transaction used here.
 */
final class NotificationSender {
	public const OBJECT_TYPE = 'job';

	public function __construct(
		private IManager $manager,
		private JobMapper $jobs,
		private IDBConnection $db,
		private ITimeFactory $time,
		private LoggerInterface $logger,
	) {
	}

	/**
	 * Replaces the notification of this job by one with $subject, unless the
	 * stored job has moved on to a state with another one.
	 */
	public function notify(Job $job, Subject $subject): void {
		// The notifications app may call a push server. It collects these
		// calls until flush(), so none runs while the job is held.
		$deferred = $this->manager->defer();
		try {
			$this->replace($job, $subject, true);
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: notification not sent', ['jobId' => $job->getId(), 'class' => $e::class]);
			// The rollback brought the old one back, and it names a state the
			// job has left. None is better than a wrong one.
			$this->withdraw($job, $subject);
		} finally {
			if ($deferred) {
				$this->flush($job);
			}
		}
	}

	/**
	 * Removes every notification of this job for its initiator.
	 */
	public function dismiss(Job $job): void {
		try {
			$this->manager->markProcessed($this->base($job));
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: notification not removed', ['jobId' => $job->getId(), 'class' => $e::class]);
		}
	}

	private function withdraw(Job $job, Subject $subject): void {
		try {
			$this->replace($job, $subject, false);
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: notification not removed', ['jobId' => $job->getId(), 'class' => $e::class]);
		}
	}

	/**
	 * Removes the old notification and sends the new one while no other
	 * process can do the same for this job, both or neither.
	 */
	private function replace(Job $job, Subject $subject, bool $send): void {
		$transaction = new RetriedTransaction($this->db, $this->logger);
		$transaction->run(function () use ($job, $subject, $send): void {
			$stored = $this->jobs->hold($job->getId());
			if (self::subjectOf($stored) !== $subject) {
				$this->logger->debug('PII Redaction: late notification dropped', ['jobId' => $job->getId(), 'status' => $stored->getStatus()]);
				return;
			}
			$this->manager->markProcessed($this->base($stored));
			if ($send) {
				$this->manager->notify(
					$this->base($stored)
						->setDateTime($this->time->getDateTime())
						->setSubject($subject->value),
				);
			}
		});
	}

	private function flush(Job $job): void {
		try {
			$this->manager->flush();
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: push not sent', ['jobId' => $job->getId(), 'class' => $e::class]);
		}
	}

	/**
	 * The subject that announces the state of $job, or null for a state that
	 * is not announced (D-02-02: nor is a refusal of the pre-check).
	 */
	private static function subjectOf(Job $job): ?Subject {
		return match ($job->getStatusEnum()) {
			Status::Review => Subject::ReviewReady,
			Status::Failed => $job->getReasonEnum()?->isPrecheckRefusal() === true ? null : Subject::JobFailed,
			Status::Stale => Subject::JobStale,
			Status::Published => Subject::CopyCreated,
			default => null,
		};
	}

	private function base(Job $job): INotification {
		$notification = $this->manager->createNotification();
		$notification->setApp(Application::APP_ID)
			->setUser($job->getInitiatorUid())
			->setObject(self::OBJECT_TYPE, (string)$job->getId());
		return $notification;
	}
}
