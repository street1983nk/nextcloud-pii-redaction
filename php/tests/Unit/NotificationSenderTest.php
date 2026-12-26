<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Subject;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\TestCase;

/**
 * One job has at most one notification, and it names the state the job is in
 * (deploy-harp run 51801034504: two entries of job 147, the newer one from the
 * older state). The race is replayed without chance: $rival of the factory
 * acts between the dismiss and the notify of the first sender, if it can.
 * NotificationRaceTest shows with two processes that the database makes it wait.
 */
#[CoversClass(NotificationSender::class)]
#[CoversClass(JobService::class)]
final class NotificationSenderTest extends TestCase {
	use JobServiceFactory;

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
	}

	protected function tearDown(): void {
		$this->cleanTables();
		parent::tearDown();
	}

	/** Claims a job like the container does: queued becomes analyzing. */
	private function claimed(): Job {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		return $claim['job'];
	}

	/** Control: without a rival there is one entry with the subject sent. */
	public function testASingleTransitionLeavesOneNotification(): void {
		$job = $this->claimed();
		$this->service->toReview($job, 3, 992, 1403);
		self::assertSame(['review_ready'], $this->shownFor($job->getId()));
	}

	/** Control: one after the other, the second replaces the first. */
	public function testALaterTransitionReplacesTheNotification(): void {
		$job = $this->claimed();
		$this->service->toReview($job, 3, 992, 1403);
		$this->service->toStale($this->mapper->find($job->getId()));
		self::assertSame(['job_stale'], $this->shownFor($job->getId()));
	}

	/**
	 * The double counts like the notifications app: every sent one is an
	 * entry, and removing a job takes all entries of that job and user only.
	 */
	public function testTheDoubleCountsLikeTheNotificationsApp(): void {
		$manager = $this->notificationManager();
		$of = fn (string $user, string $id, string $subject) => $this->notification()
			->setApp('pii_redaction')->setUser($user)->setObject('job', $id)->setSubject($subject);
		$manager->notify($of('alice', '1', 'review_ready'));
		$manager->notify($of('alice', '1', 'job_stale'));
		$manager->notify($of('alice', '2', 'job_failed'));
		$manager->notify($of('bob', '1', 'copy_created'));
		self::assertSame(['review_ready', 'job_stale', 'copy_created'], $this->shownFor(1));

		$manager->markProcessed($this->notification()->setApp('pii_redaction')->setUser('alice')->setObject('job', '1'));
		self::assertSame(['copy_created'], $this->shownFor(1));
		self::assertSame(['job_failed'], $this->shownFor(2));
	}

	/**
	 * Run 51801034504 step by step: the ack stored "review" and dismissed;
	 * before it notifies, the WebDAV write ends the job as stale and notifies
	 * completely. The job is stale in the database, so exactly that one entry
	 * may remain.
	 */
	public function testAWriteBetweenDismissAndNotifyLeavesOneNotificationOfTheEndState(): void {
		$job = $this->claimed();
		$rivalRan = false;
		$this->rival = function () use ($job, &$rivalRan): void {
			$current = $this->mapper->find($job->getId());
			self::assertSame(Status::Review, $current->getStatusEnum());
			$this->service->toStale($current);
			$rivalRan = true;
		};

		$this->service->toReview($job, 3, 992, 1403);
		$this->letTheRivalGoOn();

		self::assertTrue($rivalRan);
		self::assertSame(Status::Stale, $this->mapper->find($job->getId())->getStatusEnum());
		self::assertSame(['job_stale'], $this->shownFor($job->getId()));
	}

	/**
	 * The failure costs the message and nothing else: the job is stale and
	 * waits for the purge, the outdated "review ready" is gone, and the next
	 * message gets through.
	 */
	public function testAFailingMessageKeepsTheStateAndThePurgeTask(): void {
		$job = $this->claimed();
		$this->service->toReview($job, 3, 992, 1403);
		$this->notifyFails = new \RuntimeException('no entry');

		self::assertTrue($this->service->toStale($this->mapper->find($job->getId())));

		$stored = $this->mapper->find($job->getId());
		self::assertSame(Status::Stale, $stored->getStatusEnum());
		self::assertSame(Task::Purge, $stored->getTaskEnum());
		self::assertSame([], $this->shownFor($job->getId()));
		self::assertFalse($this->db->inTransaction());

		$this->notifyFails = null;
		$this->sender->notify($stored, Subject::JobStale);
		self::assertSame(['job_stale'], $this->shownFor($job->getId()));
	}

	/** A push goes over the network, so never while the job is held. */
	public function testThePushLeavesAfterTheJobIsFree(): void {
		$job = $this->claimed();
		$this->service->toReview($job, 3, 992, 1403);
		$this->notifyFails = new \RuntimeException('no entry');
		$this->service->toStale($this->mapper->find($job->getId()));
		self::assertSame([false, false], $this->flushedInTransaction);
	}

	/** Dropped means dropped: the notification of the state stays as it is. */
	public function testALateMessageTouchesNothing(): void {
		$job = $this->claimed();
		$this->service->toReview($job, 3, 992, 1403);
		$this->service->toStale($this->mapper->find($job->getId()));
		$dismissed = $this->dismissed;

		$this->sender->notify($job, Subject::ReviewReady);

		self::assertSame(['job_stale'], $this->shownFor($job->getId()));
		self::assertSame($dismissed, $this->dismissed);
	}
}
