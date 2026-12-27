<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\BackgroundJob\CleanupJob;
use OCA\PiiRedaction\BackgroundJob\PublishJob;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\OverwriteGuard;
use OCA\PiiRedaction\Service\PublishService;
use OCA\PiiRedaction\Service\ReaderContext;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\IJobList;
use OCP\DB\QueryBuilder\IQueryBuilder;
use OCP\Http\Client\IResponse;
use OCP\IDBConnection;
use OCP\IUserManager;
use OCP\IUserSession;
use OCP\Server;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * The retention of unfinished jobs (owner decision 26.12.2026: 14 days
 * without a change, no message), with the real job table, the real job list
 * of the server and the real claims of the container. What happens between
 * the reading of a page and the end of a job on it runs in the look at the
 * job list, which the cleanup takes for a verified job.
 */
#[CoversClass(CleanupJob::class)]
#[CoversClass(JobMapper::class)]
final class CleanupJobTest extends TestCase {
	use JobServiceFactory;

	/** Written out: the test must not follow a changed constant. */
	private const FOURTEEN_DAYS = 1209600;
	private const ONE_DAY = 86400;
	private const ONE_HOUR = 3600;
	private const BYTES = '%PDF-1.7 placeholder without any original content';

	/** @var list<array{0: string, 1: array<string, mixed>}> */
	private array $logged = [];

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
		$this->logged = [];
		$this->cached = [42 => [1, 'files/Bescheid.pdf']];
	}

	protected function tearDown(): void {
		Server::get(IJobList::class)->remove(PublishJob::class);
		$this->cleanTables();
		parent::tearDown();
	}

	// -- the retention -------------------------------------------------------------

	/**
	 * Without verified: that copy is queued again long before (testACopy...).
	 *
	 * @return iterable<string, array{0: Status}>
	 */
	public static function unfinished(): iterable {
		foreach (['queued', 'analyzing', 'confirm', 'review', 'submitted', 'approved', 'applying'] as $status) {
			yield $status => [Status::from($status)];
		}
	}

	#[DataProvider('unfinished')]
	public function testAnUnfinishedJobEndsAfterFourteenDaysAndNotASecondEarlier(Status $status): void {
		$id = $this->job($status);
		$before = $this->row($id);

		$this->clock += self::FOURTEEN_DAYS - 1;
		$this->runCleanup();
		self::assertSame($before, $this->row($id));

		$this->clock++;
		$this->runCleanup();

		$job = $this->mapper->find($id);
		self::assertSame([Status::Expired, Task::Purge, null], [$job->getStatusEnum(), $job->getTaskEnum(), $job->getReasonEnum()]);
		self::assertSame([Status::Expired->value], $this->actions($id));
		self::assertSame([], $this->sent);
		self::assertSame(['job:' . $id], $this->dismissed, 'the old notification stays and opens an ended job');
		self::assertSame([], $this->logged);
		$claim = $this->mapper->claimNext();
		self::assertSame([$id, Task::Purge], [$claim['job']->getId(), $claim['job']->getTaskEnum()]);
	}

	/** Every state is either ended or falls under the retention, also one of a later phase. */
	public function testNoStateIsForgotten(): void {
		$covered = [Status::Verified, ...array_map(static fn (array $case): Status => $case[0], array_values(iterator_to_array(self::unfinished())))];
		foreach (Status::cases() as $status) {
			self::assertNotSame($status->isTerminal(), in_array($status, $covered, true), $status->value);
		}
	}

	/** @return iterable<string, array{0: Status}> */
	public static function ended(): iterable {
		foreach (['published', 'failed', 'stale', 'cancelled', 'expired'] as $status) {
			yield $status => [Status::from($status)];
		}
	}

	#[DataProvider('ended')]
	public function testAnEndedJobIsLeftAlone(Status $status): void {
		$id = $this->job($status, Task::Purge);
		$before = $this->row($id);

		$this->clock += 2 * self::FOURTEEN_DAYS;
		$this->runCleanup();

		self::assertSame($before, $this->row($id));
		self::assertSame([[], [], []], [$this->actions($id), $this->dismissed, $this->logged]);
	}

	// -- what happens between reading and ending ------------------------------------

	/**
	 * The lease of an analysis ran out, the job is due and was read, and now
	 * the container claims it again: same state, new token, new work.
	 */
	public function testAJobClaimedAgainMeanwhileGoesOn(): void {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$first = $this->mapper->claimNext();
		self::assertNotNull($first);
		$this->clock += self::FOURTEEN_DAYS;
		$read = $this->mapper->find($first['job']->getId());
		$again = $this->mapper->claimNext();
		self::assertNotNull($again);
		self::assertSame([$read->getId(), 'analyzing', 'analyzing'], [$again['job']->getId(), $read->getStatus(), $again['job']->getStatus()]);

		self::assertFalse($this->service->toExpired($read));

		$this->assertStillRunning($again);
		self::assertNotContains(Status::Expired->value, $this->actions($read->getId()));
		self::assertSame([], $this->dismissed);
	}

	/**
	 * The same through the whole run: the claim comes after the page was read,
	 * at the second look at the job list. At the first one the copy still waits.
	 */
	public function testAJobClaimedAgainDuringTheRunGoesOn(): void {
		$first = $this->job(Status::Verified);
		$second = $this->job(Status::Analyzing);
		$this->clock += self::FOURTEEN_DAYS;
		$again = null;

		$this->runCleanup($this->jobListThat($this->fromTheSecondLook(function () use (&$again): bool {
			$again = $this->mapper->claimNext();
			return false;
		})));

		self::assertNotNull($again, 'the container never got a turn');
		self::assertSame($second, $again['job']->getId());
		self::assertSame(Status::Expired, $this->mapper->find($first)->getStatusEnum());
		$this->assertStillRunning($again);
	}

	/** Claimed again and then left for good: the end takes the newer claim with it. */
	public function testAnAbandonedClaimIsGivenBackWithTheEnd(): void {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$first = $this->mapper->claimNext();
		self::assertNotNull($first);
		$read = $this->mapper->find($first['job']->getId());
		$this->clock += JobMapper::LEASE_ANALYZE;
		self::assertNotNull($this->mapper->claimNext());
		$this->clock += self::FOURTEEN_DAYS;

		self::assertTrue($this->service->toExpired($read));

		$job = $this->mapper->find($read->getId());
		self::assertSame([Status::Expired, null, 0], [$job->getStatusEnum(), $job->getClaimToken(), $job->getLeaseUntil()]);
		self::assertNull($this->slot()['claim_token']);
	}

	public function testTheApprovalOfTheUserWins(): void {
		$id = $this->job(Status::Review);
		$this->clock += self::FOURTEEN_DAYS;
		$read = $this->mapper->find($id);
		self::assertTrue($this->service->toApproved($this->mapper->find($id), 'alice'));

		self::assertFalse($this->service->toExpired($read));

		self::assertSame([Status::Approved, Task::Apply], [$this->mapper->find($id)->getStatusEnum(), $this->mapper->find($id)->getTaskEnum()]);
	}

	/** Not only the age protects a job: it has to be in the state that was read. */
	public function testAJobInAnotherStateIsNotTheOneThatWasRead(): void {
		$id = $this->job(Status::Review);
		$read = $this->mapper->find($id);
		$approved = $this->mapper->find($id);
		$approved->setStatus(Status::Approved->value);
		$approved->setTask(Task::Apply->value);
		$this->mapper->update($approved);
		$this->clock += self::FOURTEEN_DAYS;

		self::assertFalse($this->service->toExpired($read));
		self::assertSame(Status::Approved, $this->mapper->find($id)->getStatusEnum());

		$this->runCleanup();
		self::assertSame(Status::Expired, $this->mapper->find($id)->getStatusEnum());
	}

	/** Whatever expires_at says: a task that is running is never ended. */
	public function testARunningTaskIsNotEnded(): void {
		$job = $this->mapper->find($this->job(Status::Queued));
		$job->setExpiresAt($this->clock);
		$this->mapper->update($job);
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);

		$this->runCleanup();
		$this->assertStillRunning($claim);

		$this->clock += 2 * JobMapper::LEASE_ANALYZE;
		$this->runCleanup();
		self::assertSame(Status::Expired, $this->mapper->find($job->getId())->getStatusEnum());
	}

	public function testAnEndedJobCannotExpire(): void {
		$id = $this->job(Status::Cancelled, Task::Purge);
		$this->clock += self::FOURTEEN_DAYS;
		$this->expectException(\LogicException::class);
		$this->service->toExpired($this->mapper->find($id));
	}

	// -- a copy that waits for cron ---------------------------------------------------

	/** Cron stood still for 20 days, and the cleanup is the first job it runs. */
	public function testACopyThatWaitsForCronGetsOneMoreDay(): void {
		$id = $this->verified();
		$before = $this->row($id);
		$this->clock += 20 * self::ONE_DAY;

		$this->runCleanup();

		$after = $this->row($id);
		self::assertSame($this->clock + self::ONE_DAY, (int)$after['expires_at']);
		self::assertSame($before, [...$after, 'expires_at' => $before['expires_at']], 'only the end moved');
		self::assertSame([], $this->dismissed);
		$this->publishJob($id);
		self::assertSame(Status::Published, $this->mapper->find($id)->getStatusEnum());
		self::assertSame([self::BYTES], array_column($this->created, 'bytes'));
	}

	public function testACopyPlacedBeforeTheCleanupIsNoLongerDue(): void {
		$id = $this->verified();
		$this->clock += 20 * self::ONE_DAY;

		$this->publishJob($id);
		$before = $this->row($id);
		$this->runCleanup();

		self::assertSame(Status::Published->value, $before['status']);
		self::assertSame($before, $this->row($id));
	}

	/** One day, not one more with every run. */
	public function testACopyNobodyPlacesEndsAfterTheExtraDay(): void {
		$id = $this->verified();
		$this->clock += 20 * self::ONE_DAY;
		$this->runCleanup();

		$this->clock += self::ONE_DAY - 1;
		$this->runCleanup();
		self::assertSame(Status::Verified, $this->mapper->find($id)->getStatusEnum());

		$this->clock++;
		$this->runCleanup();
		self::assertSame([Status::Expired, Task::Purge], [$this->mapper->find($id)->getStatusEnum(), $this->mapper->find($id)->getTaskEnum()]);

		$this->publishJob($id);
		self::assertSame([], $this->created);
		self::assertSame(Status::Expired, $this->mapper->find($id)->getStatusEnum());
	}

	/** Two runs that both read the job before either moved the end. */
	public function testTheExtraDayIsGivenOnce(): void {
		$read = $this->mapper->find($this->verified());

		self::assertTrue($this->mapper->postpone($read, $this->clock + self::ONE_DAY));
		self::assertFalse($this->mapper->postpone($read, $this->clock + 2 * self::ONE_DAY));

		self::assertSame($this->clock + self::ONE_DAY, $this->mapper->find($read->getId())->getExpiresAt());
	}

	/** The copy was placed after the page was read: no extra day for an ended job. */
	public function testTheExtraDayIsOnlyForAVerifiedJob(): void {
		$id = $this->verified();
		$this->clock += 20 * self::ONE_DAY;

		$this->runCleanup($this->jobListThat($this->fromTheSecondLook(function () use ($id): bool {
			$this->publishJob($id);
			return true;
		})));

		$job = $this->mapper->find($id);
		self::assertSame([Status::Published, 0], [$job->getStatusEnum(), $job->getExpiresAt()]);
	}

	// -- a copy whose background job is lost (04-40, WR-02) ------------------------------

	/** What the two steps below stand on, measured at the job list of the server. */
	public function testTheServerListsAJobOnceAndTakesItOffBeforeItRuns(): void {
		$id = $this->verified();
		Server::get(IJobList::class)->add(PublishJob::class, ['jobId' => $id]);
		self::assertSame(1, $this->queued($id));
		$during = null;
		$this->fetching = function () use (&$during, $id): void {
			$during = $this->queued($id);
		};

		$this->publishJob($id);

		self::assertSame(0, $during);
	}

	/** The process died after the row was taken off the list: an hour later the copy is tried again, once. */
	public function testALostCopyIsQueuedAgainAfterAnHourAndNotASecondEarlier(): void {
		$id = $this->verified();
		Server::get(IJobList::class)->remove(PublishJob::class);
		$before = $this->row($id);

		$this->clock += self::ONE_HOUR - 1;
		$this->runCleanup();
		self::assertSame([$before, 0], [$this->row($id), $this->queued($id)]);

		$this->clock++;
		$this->runCleanup();
		$after = $this->row($id);
		self::assertSame(1, $this->queued($id));
		self::assertSame([1, $this->clock], [(int)$after['attempts'], (int)$after['updated_at']]);
		self::assertSame($before, [...$after, 'attempts' => $before['attempts'], 'updated_at' => $before['updated_at']]);

		$this->runCleanup();
		self::assertSame([$after, 1], [$this->row($id), $this->queued($id)]);
		self::assertSame([[], []], [$this->sent, $this->logged]);
		$this->publishJob($id);
		self::assertSame(Status::Published, $this->mapper->find($id)->getStatusEnum());
	}

	public function testACopyThatStillWaitsForCronIsNotQueuedAgain(): void {
		$id = $this->verified();
		$before = $this->row($id);

		$this->clock += self::ONE_HOUR;
		$this->runCleanup();

		self::assertSame([$before, 1], [$this->row($id), $this->queued($id)]);
	}

	/** Three more attempts, then the job ends and the user hears of it once. */
	public function testACopyThatIsLostEveryTimeEndsAfterThreeMoreAttempts(): void {
		$id = $this->lost();
		foreach ([1, 2, 3] as $attempt) {
			$this->clock += self::ONE_HOUR;
			$this->runCleanup();
			self::assertSame([$attempt, 1, Status::Verified], [$this->mapper->find($id)->getAttempts(), $this->queued($id), $this->mapper->find($id)->getStatusEnum()]);
			Server::get(IJobList::class)->remove(PublishJob::class);
		}

		$this->clock += self::ONE_HOUR - 1;
		$this->runCleanup();
		self::assertSame(Status::Verified, $this->mapper->find($id)->getStatusEnum());
		$this->clock++;
		$this->runCleanup();
		$this->runCleanup();

		$job = $this->mapper->find($id);
		self::assertSame([Status::Failed, Reason::RepeatedlyStuck, Task::Purge], [$job->getStatusEnum(), $job->getReasonEnum(), $job->getTaskEnum()]);
		self::assertSame(0, $this->queued($id));
		self::assertSame(['job_failed'], $this->subjects());
		// The first view would send it again without this event.
		self::assertSame([Status::Failed->value], $this->actions($id));
		self::assertNotContains(true, $this->flushedInTransaction, 'the push goes out before the end is stored');
		self::assertSame([], $this->logged);
	}

	/** After weeks without cron: a new attempt, not the end of the retention. */
	public function testALostCopyIsQueuedAgainBeforeTheRetentionEndsIt(): void {
		$id = $this->lost();
		$this->clock += 20 * self::ONE_DAY;

		$this->runCleanup();

		$job = $this->mapper->find($id);
		self::assertSame([Status::Verified, 1, 0, $this->clock], [$job->getStatusEnum(), $job->getAttempts(), $job->getExpiresAt(), $job->getUpdatedAt()]);
		self::assertSame([1, []], [$this->queued($id), $this->dismissed]);
	}

	/** The extra day of a copy that waited is over once it is queued anew. */
	public function testALostCopyLosesItsExtraDayWithANewAttempt(): void {
		$id = $this->lost();
		$this->change($id, ['expires_at' => $this->clock + self::ONE_HOUR]);
		$this->clock += self::ONE_HOUR;

		$this->runCleanup();

		self::assertSame([Status::Verified->value, 0, 1], [$this->row($id)['status'], (int)$this->row($id)['expires_at'], $this->queued($id)]);
	}

	/** @return iterable<string, array{0: string, 1: int}> */
	public static function faster(): iterable {
		foreach (['published', 'ended', 'queued by another run', 'started by cron'] as $other) {
			foreach ([0, JobMapper::MAX_ATTEMPTS] as $attempts) {
				yield "{$other}, {$attempts} attempts" => [$other, $attempts];
			}
		}
	}

	/**
	 * Read as lost, and before its turn somebody else moves the job on: what
	 * counts is what is stored when the job is held. The other one gets its
	 * turn while the job before it on the page is looked at.
	 */
	#[DataProvider('faster')]
	public function testALostCopySomebodyElseMovesOnIsLeftAlone(string $other, int $attempts): void {
		$this->lost();
		$id = $this->lost($attempts);
		$this->clock += self::ONE_HOUR;
		$moved = null;
		$real = Server::get(IJobList::class);
		$jobList = $this->createMock(IJobList::class);
		$jobList->method('add')->willReturnCallback($real->add(...));
		$jobList->method('has')->willReturnCallback(function (mixed $class, mixed $argument) use ($real, $other, $id, &$moved): bool {
			if ($moved === null) {
				match ($other) {
					'published' => $this->service->toPublished($this->mapper->find($id), 99),
					'ended' => $this->service->toCancelled($this->mapper->find($id), Reason::OriginalDeleted),
					'queued by another run' => $this->queuedByAnotherRun($id),
					// The backend does not answer, so the job is still verified.
					'started by cron' => $this->startPublishJob($id),
				};
				$moved = [$this->row($id), $this->queued($id), $this->sent];
			}
			return $real->has($class, $argument);
		});

		$this->runCleanup($jobList);

		self::assertNotNull($moved, 'nobody ever got a turn');
		self::assertSame($moved, [$this->row($id), $this->queued($id), $this->sent]);
	}

	/** One copy that cannot be queued keeps no other waiting; the log gets the class only. */
	public function testACopyThatCannotBeQueuedKeepsNoOtherWaiting(): void {
		[$first, $second] = [$this->lost(), $this->lost()];
		$before = $this->row($first);
		$this->clock += self::ONE_HOUR;
		$real = Server::get(IJobList::class);
		$jobList = $this->jobListThat(static fn (): bool => false);
		$jobList->method('add')->willReturnCallback(static function (mixed $class, mixed $argument) use ($real, $first): void {
			$real->add($class, $argument);
			if ($argument === ['jobId' => $first]) {
				throw new \RuntimeException('/alice/files/Bescheid.pdf');
			}
		});

		$this->runCleanup($jobList);

		self::assertSame([$before, 0], [$this->row($first), $this->queued($first)]);
		self::assertSame([1, 1], [$this->mapper->find($second)->getAttempts(), $this->queued($second)]);
		self::assertSame([['PII Redaction: copy not queued again', ['jobId' => $first, 'class' => \RuntimeException::class]]], $this->logged);
	}

	/** @return iterable<string, array{0: array<string, int>}> */
	public static function running(): iterable {
		yield 'the retention is over' => [[]];
		yield 'the extra day is over' => [['expires_at' => 1_800_000_000]];
		yield 'the last attempt' => [['attempts' => JobMapper::MAX_ATTEMPTS]];
	}

	/**
	 * Cron stood still, and now two of its processes run at once: the copy is
	 * being fetched, its row is off the list, and the cleanup read the job
	 * before that (04-43 review, WR-02).
	 *
	 * @param array<string, int> $stored
	 */
	#[DataProvider('running')]
	public function testACopyThatIsBeingPlacedIsNeitherEndedNorQueuedAgain(array $stored): void {
		$id = $this->verified();
		$this->change($id, $stored);
		$this->clock += 20 * self::ONE_DAY;
		$read = $this->mapper->find($id);
		$this->fetching = function () use ($id, $read): void {
			$job = $this->mapper->find($id);
			self::assertSame([$this->clock, 0], [$job->getUpdatedAt(), $job->getExpiresAt()], 'the start of the copy is not stored');
			$row = $this->row($id);
			self::assertFalse($this->service->toExpired($read));
			$this->runCleanup();
			self::assertSame([$row, 0], [$this->row($id), $this->queued($id)]);
		};

		$this->publishJob($id);

		self::assertNull($this->fetching, 'the copy was never fetched');
		self::assertSame(Status::Published, $this->mapper->find($id)->getStatusEnum());
		self::assertSame([self::BYTES], array_column($this->created, 'bytes'));
		self::assertSame([], $this->logged);
	}

	/** @return iterable<string, array{0: Status}> */
	public static function notVerified(): iterable {
		foreach (Status::cases() as $status) {
			if ($status !== Status::Verified) {
				yield $status->value => [$status];
			}
		}
	}

	/** The background job of a copy starts only a verified job: nothing is fetched, nothing changes. */
	#[DataProvider('notVerified')]
	public function testTheBackgroundJobTakesOnlyAVerifiedJob(Status $status): void {
		$id = $this->job($status);
		$before = $this->row($id);
		$this->clock += self::ONE_HOUR;
		$this->fetching = static fn () => null;

		$this->startPublishJob($id);

		self::assertNotNull($this->fetching, 'the copy was fetched');
		self::assertSame([$before, []], [$this->row($id), $this->created]);
	}

	/** A short failure of the backend costs an hour, not the review of the user. */
	public function testABackendThatIsAwayForAMomentGetsTheCopyPlacedLater(): void {
		$id = $this->verified();
		$this->startPublishJob($id);
		self::assertSame(Status::Verified, $this->mapper->find($id)->getStatusEnum());
		Server::get(IJobList::class)->remove(PublishJob::class);

		$this->clock += self::ONE_HOUR;
		$this->runCleanup();
		$this->publishJob($id);

		self::assertSame(Status::Published, $this->mapper->find($id)->getStatusEnum());
		self::assertCount(1, $this->created);
	}

	/** Every start of the copy counts as a change, so only every second run finds it idle. */
	public function testACopyThatNeverArrivesEndsAfterEightHours(): void {
		$id = $this->lost();
		$list = Server::get(IJobList::class);
		$list->add(PublishJob::class, ['jobId' => $id]);
		$queued = [];

		for ($hour = 0; $hour < 24 && $this->mapper->find($id)->getStatusEnum() === Status::Verified; $hour++) {
			$this->runCleanup();
			if ($this->queued($id) > 0) {
				// Cron takes it off the list five minutes later, and nothing comes of it.
				$queued[] = $hour;
				$list->remove(PublishJob::class, ['jobId' => $id]);
				$this->clock += 300;
				self::assertTrue($this->mapper->startCopy($id));
				$this->clock -= 300;
			}
			$this->clock += 3600;
		}

		self::assertSame([[0, 2, 4, 6], 8], [$queued, $hour - 1]);
		self::assertSame([Status::Failed, Reason::RepeatedlyStuck], [$this->mapper->find($id)->getStatusEnum(), $this->mapper->find($id)->getReasonEnum()]);
	}

	// -- originals that are gone without an event (second review of 04-43) ---------------

	/** @return iterable<string, array{0: Status}> */
	public static function open(): iterable {
		foreach (['queued', 'analyzing', 'confirm', 'review', 'approved', 'applying', 'verified'] as $status) {
			yield $status => [Status::from($status)];
		}
	}

	/** Without waiting for the retention, and only the job of the missing file. */
	#[DataProvider('open')]
	public function testAJobWhoseOriginalIsGoneEndsWithTheNextRun(Status $status): void {
		$id = $this->job($status);
		$other = $this->job($status);
		$before = $this->row($other);
		$this->lose($id);

		$this->runCleanup();

		$job = $this->mapper->find($id);
		self::assertSame([Status::Cancelled, Task::Purge, Reason::OriginalDeleted], [$job->getStatusEnum(), $job->getTaskEnum(), $job->getReasonEnum()]);
		self::assertSame([Status::Cancelled->value], $this->actions($id));
		self::assertSame([[], ['job:' . $id], []], [$this->sent, $this->dismissed, $this->logged]);
		self::assertSame($before, $this->row($other));
	}

	#[DataProvider('ended')]
	public function testAnEndedJobStaysWhenItsOriginalIsGone(Status $status): void {
		$id = $this->job($status, Task::Purge);
		$before = $this->row($id);
		$this->lose($id);

		$this->runCleanup();

		self::assertSame([$before, []], [$this->row($id), $this->actions($id)]);
	}

	/** No answer is not the answer "gone": nothing is cancelled, the retention still runs. */
	public function testAFileCacheThatFailsCancelsNothing(): void {
		$due = $this->job(Status::Review);
		$this->clock += self::FOURTEEN_DAYS;
		$fresh = $this->job(Status::Review);
		$this->lose($fresh);
		$this->cacheFails = new \RuntimeException('/alice/files/Bescheid.pdf');

		$this->runCleanup();

		self::assertSame([Status::Expired, Status::Review], [$this->mapper->find($due)->getStatusEnum(), $this->mapper->find($fresh)->getStatusEnum()]);
		self::assertSame([['PII Redaction: missing originals not looked up', ['class' => \RuntimeException::class]]], $this->logged);
	}

	/**
	 * A file on its way to another shard, or one a replica does not have yet,
	 * is missing for a moment. Only what is missing twice is gone.
	 */
	public function testAFileMissingForAMomentKeepsItsJob(): void {
		$id = $this->job(Status::Analyzing);
		$before = $this->row($id);
		$this->cacheMissesAt = 1;

		$this->runCleanup();

		self::assertSame(2, $this->cacheReads);
		self::assertSame([$before, []], [$this->row($id), $this->logged]);
	}

	/** Nothing missing, nothing asked again and no waiting. */
	public function testNothingMissingIsOneQuestion(): void {
		$this->job(Status::Review);
		$start = hrtime(true);

		$this->runCleanup();

		self::assertSame(1, $this->cacheReads);
		self::assertLessThan(2, (hrtime(true) - $start) / 1e9);
	}

	/** The second look fails: the first alone ends nothing. */
	public function testASecondLookThatFailsCancelsNothing(): void {
		$id = $this->job(Status::Review);
		$this->lose($id);
		$this->cacheFailsAt = 2;

		$this->runCleanup();

		self::assertSame(Status::Review, $this->mapper->find($id)->getStatusEnum());
		self::assertSame([['PII Redaction: missing originals not looked up', ['class' => \RuntimeException::class]]], $this->logged);
		self::assertFalse($this->db->inTransaction());
	}

	/** Inside a transaction the server asks its primary database, never a replica. */
	public function testTheSecondLookRunsInATransaction(): void {
		$this->lose($this->job(Status::Review));

		$this->runCleanup();

		self::assertSame([false, true], $this->cacheReadInTransaction);
	}

	/** The second part of a long question fails: the answer to the first ends nothing either. */
	public function testHalfAnAnswerCancelsNothing(): void {
		$ids = [];
		for ($i = 0; $i < 1001; $i++) {
			$ids[] = $this->job(Status::Queued);
		}
		$this->cached = [];
		$this->cacheFailsAt = 2;

		$this->runCleanup();

		self::assertSame(2, $this->cacheReads);
		self::assertCount(1001, $this->mapper->openFileIds());
	}

	/** Both apply: the reason is the missing file, not the age. */
	public function testADueJobWithoutOriginalIsCancelledNotExpired(): void {
		$id = $this->job(Status::Review);
		$this->lose($id);
		$this->clock += self::FOURTEEN_DAYS;

		$this->runCleanup();

		self::assertSame([[Status::Cancelled->value], Reason::OriginalDeleted], [$this->actions($id), $this->mapper->find($id)->getReasonEnum()]);
	}

	/** The jobs of the first missing file cannot be read; the other ends, and the retention runs. */
	public function testAFileWhoseJobsCannotBeReadKeepsNoOtherOpen(): void {
		$ids = [$this->job(Status::Review), $this->job(Status::Review)];
		array_map($this->lose(...), $ids);
		$asked = 0;
		$db = $this->createMock(IDBConnection::class);
		$db->method('getQueryBuilder')->willReturnCallback(function () use (&$asked): IQueryBuilder {
			// The open files, the jobs of each missing file, the lost copies, the due jobs.
			if (++$asked === 2) {
				throw new \RuntimeException('/alice/files/Bescheid.pdf');
			}
			return $this->db->getQueryBuilder();
		});

		$this->runCleanup(null, new JobMapper($db, $this->time()));

		self::assertSame(5, $asked);
		self::assertCount(1, $this->logged);
		self::assertSame(['PII Redaction: jobs without original not read', \RuntimeException::class], [$this->logged[0][0], $this->logged[0][1]['class']]);
		$left = array_values(array_filter($ids, fn (int $id): bool => $this->mapper->find($id)->getStatusEnum() === Status::Review));
		self::assertSame([$this->logged[0][1]['fileId']], array_map(fn (int $id): int => $this->mapper->find($id)->getFileId(), $left));
	}

	public function testAJobThatCannotBeCancelledKeepsNoOtherOpen(): void {
		[$first, $second] = [$this->job(Status::Review), $this->job(Status::Review)];
		$this->lose($first);
		$this->lose($second);
		$this->meanwhile = static fn () => throw new \RuntimeException('/alice/files/Bescheid.pdf');

		$this->runCleanup();

		self::assertSame([Status::Review, Status::Cancelled], [$this->mapper->find($first)->getStatusEnum(), $this->mapper->find($second)->getStatusEnum()]);
		self::assertSame([['PII Redaction: job without original not ended', ['jobId' => $first, 'class' => \RuntimeException::class]]], $this->logged);
	}

	// -- the run ------------------------------------------------------------------------

	/** More than two pages, and the first job of the first page fails. */
	public function testAFailingJobKeepsNoOtherJobOpen(): void {
		$broken = $this->job(Status::Verified);
		$others = [];
		for ($i = 0; $i < 2 * CleanupJob::PAGE_SIZE + 3; $i++) {
			$others[] = $this->job(Status::Review);
		}
		$this->clock += self::FOURTEEN_DAYS;

		$this->runCleanup($this->jobListThat(static fn (): bool => throw new \RuntimeException('/alice/files/Bescheid.pdf')));

		self::assertSame(Status::Verified, $this->mapper->find($broken)->getStatusEnum());
		$open = array_filter($others, fn (int $id): bool => $this->mapper->find($id)->getStatusEnum() !== Status::Expired);
		self::assertSame([], $open);
		self::assertSame([
			['PII Redaction: copy not queued again', ['jobId' => $broken, 'class' => \RuntimeException::class]],
			['PII Redaction: job not expired', ['jobId' => $broken, 'class' => \RuntimeException::class]],
		], $this->logged);
	}

	/** Nothing of a failure reaches the log of the server but its class. */
	public function testAFailingPageIsLoggedWithItsClassOnly(): void {
		$db = $this->createMock(IDBConnection::class);
		$db->method('getQueryBuilder')->willThrowException(new \RuntimeException('secret'));

		$this->runCleanup(null, new JobMapper($db, $this->time()));

		self::assertSame([
			['PII Redaction: missing originals not looked up', ['class' => \RuntimeException::class]],
			['PII Redaction: lost copies not looked up', ['class' => \RuntimeException::class]],
			['PII Redaction: cleanup stopped', ['class' => \RuntimeException::class]],
		], $this->logged);
	}

	/** Every hour, never twice at once, and not held back for the night. */
	public function testTheRunIsHourly(): void {
		$cleanup = $this->newCleanup(Server::get(IJobList::class));
		self::assertSame([3600, false, true], [$cleanup->getInterval(), $cleanup->getAllowParallelRuns(), $cleanup->isTimeSensitive()]);
	}

	/** Registered by appinfo/info.xml when the app is installed. */
	public function testTheServerKnowsTheJobOnce(): void {
		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('id'))
			->from('jobs')
			->where($qb->expr()->eq('class', $qb->createNamedParameter(CleanupJob::class)));
		$result = $qb->executeQuery();
		$count = (int)$result->fetchOne();
		$result->closeCursor();
		self::assertSame(1, $count);
	}

	// -- helpers ----------------------------------------------------------------------------

	private function time(): ITimeFactory {
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturnCallback(fn (): int => $this->clock);
		return $time;
	}

	private function logger(): LoggerInterface {
		$logger = $this->createMock(LoggerInterface::class);
		foreach (['warning', 'error'] as $level) {
			$logger->method($level)->willReturnCallback(function (string $message, array $context = []): void {
				$this->logged[] = [$message, $context];
			});
		}
		return $logger;
	}

	private function newCleanup(IJobList $jobList, ?JobMapper $mapper = null): CleanupJob {
		return new CleanupJob($this->time(), $mapper ?? $this->mapper, $this->service, $this->access, $this->db, $jobList, $this->logger());
	}

	/** One run as cron starts it. */
	private function runCleanup(?IJobList $jobList = null, ?JobMapper $mapper = null): void {
		$jobList ??= Server::get(IJobList::class);
		$this->newCleanup($jobList, $mapper)->start($jobList);
	}

	/** A job list that answers has() with $has. */
	private function jobListThat(\Closure $has): IJobList {
		$jobList = $this->createMock(IJobList::class);
		$jobList->method('has')->willReturnCallback($has);
		return $jobList;
	}

	/** @return \Closure(): bool true at the first look, then $answer */
	private function fromTheSecondLook(\Closure $answer): \Closure {
		$looks = 0;
		return static function () use (&$looks, $answer): bool {
			return ++$looks === 1 || $answer();
		};
	}

	/** Verified, and no background job anywhere that would place the copy. */
	private function lost(int $attempts = 0): int {
		$id = $this->job(Status::Verified);
		$this->change($id, ['attempts' => $attempts]);
		return $id;
	}

	private function queuedByAnotherRun(int $id): void {
		$this->change($id, ['attempts' => 1, 'updated_at' => $this->clock]);
		Server::get(IJobList::class)->add(PublishJob::class, ['jobId' => $id]);
	}

	/** @param array<string, int> $columns */
	private function change(int $id, array $columns): void {
		if ($columns === []) {
			return;
		}
		$qb = $this->db->getQueryBuilder();
		$qb->update('pii_jobs')->where($qb->expr()->eq('id', $qb->createNamedParameter($id, IQueryBuilder::PARAM_INT)));
		foreach ($columns as $column => $value) {
			$qb->set($column, $qb->createNamedParameter($value, IQueryBuilder::PARAM_INT));
		}
		self::assertSame(1, $qb->executeStatement());
	}

	/** How many background jobs wait for this copy in the job list of the server. */
	private function queued(int $id): int {
		$count = 0;
		// Read one by one: the list may hand out one object for every row.
		foreach (Server::get(IJobList::class)->getJobsIterator(PublishJob::class, null, 0) as $job) {
			$count += $job->getArgument() === ['jobId' => $id] ? 1 : 0;
		}
		return $count;
	}

	/** A job in this state, changed for the last time now; no two on one file. */
	private function job(Status $status, ?Task $task = null): int {
		static $file = 1000;
		$job = $this->mapper->enqueue(++$file, 'alice', 'etag-1', Mode::Redact, Lang::En);
		$this->cached[$file] = [1, "files/{$file}.pdf"];
		$job->setStatus($status->value);
		$job->setTask(($task ?? match ($status) {
			Status::Queued, Status::Analyzing => Task::Analyze,
			Status::Approved, Status::Applying => Task::Apply,
			default => null,
		})?->value);
		if ($status === Status::Failed) {
			$job->setReason(Reason::RenderFailed->value);
		}
		$this->mapper->update($job);
		return $job->getId();
	}

	/** The original of this job is no longer in the file cache; nobody said so. */
	private function lose(int $id): void {
		unset($this->cached[$this->mapper->find($id)->getFileId()]);
	}

	/** The way of ack(verified): the copy is ready and its background job waits. */
	private function verified(): int {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->toReview($claim['job'], 1, 992, 1403);
		$id = $claim['job']->getId();
		$this->service->toApproved($this->mapper->find($id), 'alice');
		$apply = $this->mapper->claimNext();
		self::assertNotNull($apply);
		$this->service->toVerified($apply['job'], hash('sha256', self::BYTES), strlen(self::BYTES));
		Server::get(IJobList::class)->add(PublishJob::class, ['jobId' => $id]);
		$this->sent = $this->shown = $this->dismissed = [];
		return $id;
	}

	/** The real background job, as cron runs it from the job list of the server. */
	private function publishJob(int $id): void {
		$response = $this->createMock(IResponse::class);
		$response->method('getStatusCode')->willReturn(200);
		$response->method('getBody')->willReturn(self::BYTES);
		$this->outputResponse = $response;
		$jobList = Server::get(IJobList::class);
		self::assertTrue($jobList->has(PublishJob::class, ['jobId' => $id]), 'no copy waits for cron');
		$waiting = [...$jobList->getJobsIterator(PublishJob::class, null, 0)];
		self::assertCount(1, $waiting);
		$this->startPublishJob($id, $waiting[0]->getId());
		self::assertFalse($jobList->has(PublishJob::class, ['jobId' => $id]));
	}

	private function startPublishJob(int $id, ?string $listed = null): void {
		$publisher = new PublishService(
			$this->service,
			$this->exApp,
			$this->access,
			new ReaderContext($this->createMock(IUserSession::class), $this->createMock(IUserManager::class)),
			new OverwriteGuard(),
			$this->time(),
			$this->logger(),
		);
		$publish = new PublishJob($this->time(), $publisher, $this->mapper, $this->service, $this->logger(), Server::get(IUserSession::class), Server::get(IUserManager::class));
		if ($listed !== null) {
			$publish->setId($listed);
		}
		$publish->setArgument(['jobId' => $id]);
		$publish->start(Server::get(IJobList::class));
	}

	/** @param array{job: Job, token: string, lease: int} $claim */
	private function assertStillRunning(array $claim): void {
		$job = $this->mapper->find($claim['job']->getId());
		self::assertSame([Status::Analyzing, Task::Analyze, $claim['token']], [$job->getStatusEnum(), $job->getTaskEnum(), $job->getClaimToken()]);
		$slot = $this->slot();
		self::assertSame([$job->getId(), $claim['token']], [(int)$slot['job_id'], $slot['claim_token']]);
		self::assertTrue($this->mapper->extendLease($job, $claim['token']), 'the claim lost its lease');
	}

	/** @return array<string, mixed> */
	private function slot(): array {
		return $this->only('pii_slot', JobMapper::SLOT_ID);
	}

	/** @return array<string, mixed> every column of the job as stored */
	private function row(int $id): array {
		return $this->only('pii_jobs', $id);
	}

	/** @return array<string, mixed> */
	private function only(string $table, int $id): array {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')->from($table)->where($qb->expr()->eq('id', $qb->createNamedParameter($id, IQueryBuilder::PARAM_INT)));
		$result = $qb->executeQuery();
		$row = $result->fetch();
		$result->closeCursor();
		self::assertIsArray($row);
		return $row;
	}
}
