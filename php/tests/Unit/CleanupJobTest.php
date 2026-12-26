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

	/** @return iterable<string, array{0: Status}> */
	public static function unfinished(): iterable {
		foreach (['queued', 'analyzing', 'confirm', 'review', 'submitted', 'approved', 'applying', 'verified'] as $status) {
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
		$covered = array_map(static fn (array $case): Status => $case[0], array_values(iterator_to_array(self::unfinished())));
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

	/** The same through the whole run: the claim comes after the page was read. */
	public function testAJobClaimedAgainDuringTheRunGoesOn(): void {
		$first = $this->job(Status::Verified);
		$second = $this->job(Status::Analyzing);
		$this->clock += self::FOURTEEN_DAYS;
		$again = null;

		$this->runCleanup($this->jobListThat(function () use (&$again): bool {
			$again = $this->mapper->claimNext();
			return false;
		}));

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

		$this->runCleanup($this->jobListThat(function () use ($id): bool {
			$this->publishJob($id);
			return true;
		}));

		$job = $this->mapper->find($id);
		self::assertSame([Status::Published, 0], [$job->getStatusEnum(), $job->getExpiresAt()]);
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

	/** Nothing missing, nothing asked again. */
	public function testNothingMissingIsOneQuestion(): void {
		$this->job(Status::Review);

		$this->runCleanup();

		self::assertSame(1, $this->cacheReads);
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
			// The open files, the jobs of each missing file, the due jobs.
			if (++$asked === 2) {
				throw new \RuntimeException('/alice/files/Bescheid.pdf');
			}
			return $this->db->getQueryBuilder();
		});

		$this->runCleanup(null, new JobMapper($db, $this->time()));

		self::assertSame(4, $asked);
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
		self::assertSame([['PII Redaction: job not expired', ['jobId' => $broken, 'class' => \RuntimeException::class]]], $this->logged);
	}

	/** Nothing of a failure reaches the log of the server but its class. */
	public function testAFailingPageIsLoggedWithItsClassOnly(): void {
		$db = $this->createMock(IDBConnection::class);
		$db->method('getQueryBuilder')->willThrowException(new \RuntimeException('secret'));

		$this->runCleanup(null, new JobMapper($db, $this->time()));

		self::assertSame([
			['PII Redaction: missing originals not looked up', ['class' => \RuntimeException::class]],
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

	/** The real background job, as cron runs it. */
	private function publishJob(int $id): void {
		$response = $this->createMock(IResponse::class);
		$response->method('getStatusCode')->willReturn(200);
		$response->method('getBody')->willReturn(self::BYTES);
		$this->outputResponse = $response;
		$publisher = new PublishService(
			$this->service,
			$this->exApp,
			$this->access,
			new ReaderContext($this->createMock(IUserSession::class), $this->createMock(IUserManager::class)),
			$this->logger(),
		);
		$jobList = Server::get(IJobList::class);
		self::assertTrue($jobList->has(PublishJob::class, ['jobId' => $id]), 'no copy waits for cron');
		$waiting = [...$jobList->getJobsIterator(PublishJob::class, null, 0)];
		self::assertCount(1, $waiting);
		$publish = new PublishJob($this->time(), $publisher, $this->mapper, $this->service, $this->logger());
		$publish->setId($waiting[0]->getId());
		$publish->setArgument(['jobId' => $id]);
		$publish->start($jobList);
		self::assertFalse($jobList->has(PublishJob::class, ['jobId' => $id]));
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
