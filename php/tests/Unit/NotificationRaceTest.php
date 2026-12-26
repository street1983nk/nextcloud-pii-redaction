<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use OCA\PiiRedaction\Tests\Race\EntryTableApp;
use OCA\PiiRedaction\Tests\Race\JobAction;
use OCP\IDBConnection;
use OCP\Notification\IManager;
use OCP\Server;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/**
 * Two real processes with one connection each on the same job: this one stops
 * between its dismiss and its entry, and tests/Race/rival.php acts there. The
 * services come from the container of the server, only the notifications app
 * is a table (EntryTableApp). The outcome does not hang on luck: without a
 * lock the rival finishes inside the gap, with one it has to wait as soon as
 * it has something to announce or to remove. A rival whose transition came too
 * late has neither. PostgreSQL lets it go at once, since its UPDATE matches no
 * row; MariaDB and SQLite let it wait first.
 */
#[CoversClass(NotificationSender::class)]
#[CoversClass(JobService::class)]
#[CoversClass(JobMapper::class)]
final class NotificationRaceTest extends TestCase {
	/** How long the gap stays open for a rival that does not finish. */
	private const GAP_SECONDS = 2.0;
	private const PROCESS_SECONDS = 60.0;

	private IDBConnection $db;
	private JobMapper $jobs;
	private string $dir;
	/** @var resource|null */
	private mixed $rival = null;

	public static function setUpBeforeClass(): void {
		parent::setUpBeforeClass();
		// Once: the manager would ask an app registered twice twice.
		Server::get(IManager::class)->registerApp(EntryTableApp::class);
	}

	protected function setUp(): void {
		parent::setUp();
		$this->db = Server::get(IDBConnection::class);
		$this->jobs = Server::get(JobMapper::class);
		$this->cleanTables();
		EntryTableApp::createTable($this->db);
		$this->dir = sys_get_temp_dir() . '/pii-race-' . bin2hex(random_bytes(6));
		self::assertTrue(mkdir($this->dir));
	}

	protected function tearDown(): void {
		EntryTableApp::$beforeEntry = null;
		if (is_resource($this->rival)) {
			proc_terminate($this->rival);
			proc_close($this->rival);
		}
		array_map('unlink', glob($this->dir . '/*') ?: []);
		rmdir($this->dir);
		EntryTableApp::dropTable($this->db);
		$this->cleanTables();
		parent::tearDown();
	}

	/**
	 * @return iterable<string, array{0: JobAction, 1: JobAction, 2: Status, 3: list<string>, 4: bool}>
	 */
	public static function races(): iterable {
		yield 'the file changes while the review is announced (run 51801034504)' => [JobAction::Review, JobAction::Stale, Status::Stale, ['job_stale'], true];
		yield 'the review arrives while the change is announced' => [JobAction::Stale, JobAction::Review, Status::Stale, ['job_stale'], false];
		yield 'two processes see the change' => [JobAction::Stale, JobAction::Stale, Status::Stale, ['job_stale'], false];
		yield 'the file is deleted while the review is announced' => [JobAction::Review, JobAction::Cancel, Status::Cancelled, [], true];
		yield 'two readers announce the same failure' => [JobAction::NotifyFailed, JobAction::NotifyFailed, Status::Failed, ['job_failed'], true];
	}

	/** @param list<string> $shown */
	#[DataProvider('races')]
	public function testTheUserSeesTheEndStateOnce(JobAction $first, JobAction $second, Status $end, array $shown, bool $waits): void {
		$job = $first === JobAction::NotifyFailed ? $this->givenUp() : $this->claimed();
		$id = $job->getId();
		$this->startRival($second, $id);

		$gapReached = false;
		$rivalStarted = false;
		$finishedInGap = false;
		// No assertion in here: the sender catches whatever its message throws.
		EntryTableApp::$beforeEntry = function () use (&$gapReached, &$rivalStarted, &$finishedInGap): void {
			$gapReached = true;
			touch($this->dir . '/go');
			$rivalStarted = $this->appears('started', self::PROCESS_SECONDS);
			$finishedInGap = $this->appears('done', self::GAP_SECONDS);
		};
		$first->on($job, Server::get(JobService::class), Server::get(NotificationSender::class));
		$this->finishRival();

		$stored = $this->jobs->find($id);
		self::assertTrue($gapReached, 'the first process never reached its entry');
		self::assertTrue($rivalStarted, 'the rival did not start');
		self::assertSame(
			['status' => $end, 'task' => Task::Purge, 'shown' => $shown],
			['status' => $stored->getStatusEnum(), 'task' => $stored->getTaskEnum(), 'shown' => EntryTableApp::subjects($this->db, $id)],
		);
		self::assertFalse($waits && $finishedInGap, 'the rival did not have to wait');
		$ends = array_filter(
			Server::get(JobEventMapper::class)->findForJob($id),
			static fn ($event): bool => $event->getAction() === $end->value,
		);
		self::assertCount($first === JobAction::NotifyFailed ? 0 : 1, $ends);
	}

	/**
	 * A held job makes another process wait. On MariaDB and PostgreSQL this
	 * hangs on the UPDATE of hold(). On SQLite it does not: the server opens
	 * the transaction with BEGIN IMMEDIATE, which locks everything before.
	 * The test after this one looks at the UPDATE there.
	 */
	public function testAHeldJobMakesAnotherProcessWait(): void {
		$id = $this->claimed()->getId();
		$this->startRival(JobAction::Stale, $id);

		$this->db->beginTransaction();
		try {
			$held = $this->jobs->hold($id);
			touch($this->dir . '/go');
			$rivalStarted = $this->appears('started', self::PROCESS_SECONDS);
			$finishedInGap = $this->appears('done', self::GAP_SECONDS);
		} finally {
			$this->db->commit();
		}
		$this->finishRival();

		self::assertSame(Status::Analyzing, $held->getStatusEnum());
		self::assertTrue($rivalStarted, 'the rival did not start');
		self::assertFalse($finishedInGap, 'the rival did not have to wait');
		self::assertSame(Status::Stale, $this->jobs->find($id)->getStatusEnum());
	}

	/**
	 * php.yml runs on SQLite only, where nobody can feel a hold() that merely
	 * reads. SQLite counts the rows a connection wrote, so the count shows it.
	 */
	public function testHoldingAJobWritesItsRow(): void {
		if ($this->db->getDatabaseProvider() !== IDBConnection::PLATFORM_SQLITE) {
			self::markTestSkipped('testAHeldJobMakesAnotherProcessWait covers it here');
		}
		$id = $this->claimed()->getId();
		$written = $this->rowsWritten();

		$this->jobs->hold($id);

		self::assertSame($written + 1, $this->rowsWritten());
	}

	private function rowsWritten(): int {
		return (int)$this->db->executeQuery('SELECT total_changes()')->fetchOne();
	}

	/**
	 * The database refuses the entry itself. PostgreSQL then refuses the rest
	 * of the transaction too; the state, the purge task and the removal of
	 * the outdated message must survive that on every database.
	 */
	public function testAnEntryTheDatabaseRefusesCostsOnlyTheMessage(): void {
		$job = $this->claimed();
		$service = Server::get(JobService::class);
		$service->toReview($job, 3, 992, 1403);
		self::assertSame(['review_ready'], EntryTableApp::subjects($this->db, $job->getId()));
		EntryTableApp::$beforeEntry = function (): void {
			$this->db->executeStatement('INSERT INTO `*PREFIX*pii_no_such_table` (`a`) VALUES (1)');
		};

		self::assertTrue($service->toStale($this->jobs->find($job->getId())));

		$stored = $this->jobs->find($job->getId());
		self::assertSame([Status::Stale, Task::Purge], [$stored->getStatusEnum(), $stored->getTaskEnum()]);
		self::assertSame([], EntryTableApp::subjects($this->db, $job->getId()));
		self::assertFalse($this->db->inTransaction());
	}

	private function claimed(): Job {
		$this->jobs->enqueue(42, 'alice', 'etag-1', Mode::Redact, Lang::En);
		$claim = $this->jobs->claimNext();
		self::assertNotNull($claim);
		return $claim['job'];
	}

	/** A job the mapper failed itself (repeatedly_stuck), not yet announced. */
	private function givenUp(): Job {
		$job = $this->claimed();
		$job->setStatus(Status::Failed->value);
		$job->setReason(Reason::RepeatedlyStuck->value);
		$job->setTask(Task::Purge->value);
		$this->jobs->update($job);
		return $this->jobs->find($job->getId());
	}

	private function startRival(JobAction $action, int $jobId): void {
		$log = $this->dir . '/output';
		$rival = proc_open(
			[PHP_BINARY, dirname(__DIR__) . '/Race/rival.php', $action->value, (string)$jobId, $this->dir],
			[1 => ['file', $log, 'a'], 2 => ['file', $log, 'a']],
			$pipes,
		);
		self::assertIsResource($rival);
		$this->rival = $rival;
		self::assertTrue($this->appears('loaded', self::PROCESS_SECONDS), 'the rival did not load: ' . file_get_contents($log));
	}

	private function finishRival(): void {
		self::assertTrue($this->appears('done', self::PROCESS_SECONDS), 'the rival did not finish: ' . file_get_contents($this->dir . '/output'));
		self::assertIsResource($this->rival);
		proc_close($this->rival);
		$this->rival = null;
	}

	/** Whether the rival says $word in time and before it ends. */
	private function appears(string $word, float $seconds): bool {
		$end = microtime(true) + $seconds;
		do {
			clearstatcache();
			if (is_file($this->dir . '/' . $word)) {
				return true;
			}
			usleep(2000);
		} while (microtime(true) < $end && is_resource($this->rival) && proc_get_status($this->rival)['running']);
		clearstatcache();
		return is_file($this->dir . '/' . $word);
	}

	private function cleanTables(): void {
		foreach (['pii_jobs', 'pii_job_events', 'pii_job_hints', 'pii_slot'] as $table) {
			$this->db->getQueryBuilder()->delete($table)->executeStatement();
		}
	}
}
