<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\TestCase;

/**
 * One job has at most one notification, and it names the state the job is in
 * (deploy-harp run 51801034504: two entries of job 147, the newer one from the
 * older state). The race is replayed without chance: $rival of the factory
 * runs between the dismiss and the notify of the first sender.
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

		self::assertTrue($rivalRan);
		self::assertSame(Status::Stale, $this->mapper->find($job->getId())->getStatusEnum());
		self::assertSame(['job_stale'], $this->shownFor($job->getId()));
	}
}
