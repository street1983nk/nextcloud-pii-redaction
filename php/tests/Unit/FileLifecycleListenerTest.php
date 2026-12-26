<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Listener\FileLifecycleListener;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\DB\QueryBuilder\IQueryBuilder;
use OCP\EventDispatcher\Event;
use OCP\Files\Events\Node\BeforeNodeDeletedEvent;
use OCP\Files\Events\Node\NodeDeletedEvent;
use OCP\Files\Events\Node\NodeWrittenEvent;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\Node;
use OCP\Files\NotFoundException;
use OCP\IDBConnection;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * Writes and deletions of the original end its open jobs, with the real
 * JobMapper and JobService against the database of the test instance. What the
 * server really sends, and what lies below a real folder, is in
 * OriginalGoneTest.
 */
#[CoversClass(FileLifecycleListener::class)]
final class FileLifecycleListenerTest extends TestCase {
	use JobServiceFactory;

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
	}

	protected function tearDown(): void {
		$this->cleanTables();
		parent::tearDown();
	}

	/** @var list<array{0: string, 1: array<string, mixed>}> */
	private array $logged = [];

	private function listener(?JobMapper $mapper = null): FileLifecycleListener {
		$logger = $this->createMock(LoggerInterface::class);
		$logger->method('warning')->willReturnCallback(function (string $message, array $context = []): void {
			$this->logged[] = [$message, $context];
		});
		return new FileLifecycleListener($mapper ?? $this->mapper, $this->service, $this->access, $logger);
	}

	/**
	 * A folder of the user, and the file cache behind it: by id the storage
	 * and the path in it.
	 *
	 * @param array<int, array{0: int, 1: string}> $files
	 */
	private function folder(string $path, array $files): Folder {
		$folder = $this->createMock(Folder::class);
		$folder->method('getId')->willReturn(7);
		$folder->method('getPath')->willReturn('/alice/' . $path);
		$this->cached = [7 => [1, $path]] + $files;
		return $folder;
	}

	/** What the server sends for a deletion that works: one event before, one after. */
	private function delete(Node $node, ?FileLifecycleListener $listener = null): void {
		$listener ??= $this->listener();
		$listener->handle(new BeforeNodeDeletedEvent($node));
		$listener->handle(new NodeDeletedEvent($this->gone($node)));
	}

	/** The second event names a missing file, for a folder too; only its path is taken from it. */
	private function gone(Node $node): Node {
		$gone = $this->createMock(File::class);
		$gone->method('getPath')->willReturn($node->getPath());
		$gone->method('getId')->willThrowException(new NotFoundException());
		return $gone;
	}

	private function waiting(int $fileId, string $uid = 'alice'): Job {
		return $this->mapper->enqueue($fileId, $uid, 'etag-1', Mode::Redact, Lang::En);
	}

	private function original(int $id = 42): File {
		$file = $this->createMock(File::class);
		$file->method('getId')->willReturn($id);
		$file->method('getPath')->willReturn('/alice/files/Bescheid.pdf');
		return $file;
	}

	/** @return list<int> two open jobs on file 42: one queued, one in review */
	private function twoOpenJobs(): array {
		$first = $this->service->start('alice', 42)['job'];
		self::assertNotNull($first);
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->toReview($claim['job'], 1, 10, 10);
		$this->etag = 'etag-2';
		$second = $this->service->start('alice', 42)['job'];
		self::assertNotNull($second);
		return [$first->getId(), $second->getId()];
	}

	private function statusOf(int $jobId): Status {
		return $this->mapper->find($jobId)->getStatusEnum();
	}

	public function testAWriteMakesEveryOpenJobStale(): void {
		[$review, $queued] = $this->twoOpenJobs();

		$this->listener()->handle(new NodeWrittenEvent($this->original()));

		self::assertSame(Status::Stale, $this->statusOf($review));
		self::assertSame(Status::Stale, $this->statusOf($queued));
		self::assertSame('original_changed', $this->mapper->find($queued)->getReason());
	}

	public function testJobsInAnEndStateStayAsTheyAre(): void {
		$job = $this->service->start('alice', 42)['job'];
		self::assertNotNull($job);
		$this->service->toFailed($job, Reason::RenderFailed);
		$before = count($this->sent);

		$this->listener()->handle(new NodeWrittenEvent($this->original()));

		self::assertSame(Status::Failed, $this->statusOf($job->getId()));
		self::assertSame('render_failed', $this->mapper->find($job->getId())->getReason());
		self::assertCount($before, $this->sent);
	}

	public function testADeletionCancelsWithoutANotification(): void {
		[$review, $queued] = $this->twoOpenJobs();
		$before = count($this->sent);

		$this->delete($this->original());

		foreach ([$review, $queued] as $jobId) {
			$job = $this->mapper->find($jobId);
			self::assertSame(Status::Cancelled, $job->getStatusEnum());
			self::assertSame('original_deleted', $job->getReason());
		}
		self::assertCount($before, $this->sent);
	}

	public function testAnotherFileTouchesNothing(): void {
		[$review, $queued] = $this->twoOpenJobs();

		$this->listener()->handle(new NodeWrittenEvent($this->original(99)));

		self::assertSame(Status::Review, $this->statusOf($review));
		self::assertSame(Status::Queued, $this->statusOf($queued));
	}

	public function testAWrittenFolderChangesNothing(): void {
		[$review, $queued] = $this->twoOpenJobs();

		$this->listener()->handle(new NodeWrittenEvent($this->folder('files/Akten', [42 => [1, 'files/Akten/Bescheid.pdf']])));

		self::assertSame([Status::Review, Status::Queued], [$this->statusOf($review), $this->statusOf($queued)]);
		self::assertSame(0, $this->cacheReads);
	}

	public function testADeletedFolderCancelsTheJobsBelowItWithoutANotification(): void {
		[$review, $queued] = $this->twoOpenJobs();
		$foreign = $this->waiting(42, 'bob')->getId();
		$deeper = $this->waiting(43)->getId();
		$outside = $this->waiting(44)->getId();
		$before = $this->sent;

		$this->delete($this->folder('files/Akten', [
			42 => [1, 'files/Akten/Bescheid.pdf'],
			43 => [1, 'files/Akten/2026/Antrag.pdf'],
			44 => [1, 'files/Antrag.pdf'],
		]));

		foreach ([$review, $queued, $foreign, $deeper] as $jobId) {
			$job = $this->mapper->find($jobId);
			self::assertSame([Status::Cancelled, 'original_deleted', Task::Purge], [$job->getStatusEnum(), $job->getReason(), $job->getTaskEnum()]);
			self::assertSame([], $this->shownFor($jobId));
		}
		self::assertSame(Status::Queued, $this->statusOf($outside));
		self::assertSame($before, $this->sent);
		self::assertSame([], $this->logged);
		self::assertSame(1, $this->cacheReads, 'one question for all files');
	}

	/** "Akten" begins like "Akte", and it is another folder. */
	public function testAFolderWithALongerNameIsAnotherFolder(): void {
		$job = $this->waiting(42)->getId();

		$this->delete($this->folder('files/Akte', [42 => [1, 'files/Akten/Bescheid.pdf']]));

		self::assertSame(Status::Queued, $this->statusOf($job));
	}

	/** The home of another user has a folder of the same name. */
	public function testAFileOfAnotherStorageStays(): void {
		$job = $this->waiting(42)->getId();

		$this->delete($this->folder('files/Akten', [42 => [2, 'files/Akten/Bescheid.pdf']]));

		self::assertSame(Status::Queued, $this->statusOf($job));
	}

	/** Every folder a user deletes comes by here, almost always for nothing. */
	public function testWithoutAnOpenJobADeletedFolderCostsOneQuery(): void {
		$ended = $this->waiting(42);
		$this->service->toFailed($ended, Reason::RenderFailed);
		$queries = 0;
		$db = $this->createMock(IDBConnection::class);
		$db->method('getQueryBuilder')->willReturnCallback(function () use (&$queries) {
			$queries++;
			return $this->db->getQueryBuilder();
		});
		$folder = $this->createMock(Folder::class);
		$folder->method('getPath')->willReturn('/alice/files/Akten');
		$folder->expects(self::never())->method('getId');

		$this->delete($folder, $this->listener(new JobMapper($db, $this->createMock(ITimeFactory::class))));

		self::assertSame([1, 0], [$queries, $this->cacheReads]);
		self::assertSame([], $this->logged);
	}

	/** The user deletes on; the jobs end with the retention. */
	public function testAFileCacheThatFailsStopsNoDeletion(): void {
		$job = $this->waiting(42)->getId();
		$folder = $this->folder('files/Akten', [42 => [1, 'files/Akten/Bescheid.pdf']]);
		$this->cacheFails = new \RuntimeException('/alice/files/Akten/Bescheid.pdf');

		$this->delete($folder);

		self::assertSame(Status::Queued, $this->statusOf($job));
		self::assertSame([['PII Redaction: file event not handled', ['class' => \RuntimeException::class]]], $this->logged);
	}

	/** The folder itself is unknown: its files stay open, and the log says so. */
	public function testAFolderTheFileCacheDoesNotKnowIsLogged(): void {
		$job = $this->waiting(42)->getId();
		$folder = $this->folder('files/Akten', [42 => [1, 'files/Akten/Bescheid.pdf']]);
		unset($this->cached[7]);

		$this->delete($folder);

		self::assertSame(Status::Queued, $this->statusOf($job));
		self::assertSame([['PII Redaction: file event not handled', ['class' => NotFoundException::class]]], $this->logged);
	}

	/** The jobs of the second of three files cannot be read; the others end. */
	public function testAFileWhoseJobsCannotBeReadKeepsNoOtherOpen(): void {
		$jobs = array_map(fn (int $file): int => $this->waiting($file)->getId(), [42, 43, 44]);
		$folder = $this->folder('files/Akten', [
			42 => [1, 'files/Akten/a.pdf'],
			43 => [1, 'files/Akten/b.pdf'],
			44 => [1, 'files/Akten/c.pdf'],
		]);
		$asked = 0;
		$db = $this->createMock(IDBConnection::class);
		$db->method('getQueryBuilder')->willReturnCallback(function () use (&$asked): IQueryBuilder {
			// The open files, then the jobs of each file.
			if (++$asked === 3) {
				throw new \RuntimeException('/alice/files/Akten/b.pdf');
			}
			return $this->db->getQueryBuilder();
		});

		$this->delete($folder, $this->listener(new JobMapper($db, $this->createMock(ITimeFactory::class))));

		self::assertSame(4, $asked);
		self::assertCount(1, $this->logged);
		self::assertSame(['PII Redaction: file event not handled', \RuntimeException::class], [$this->logged[0][0], $this->logged[0][1]['class']]);
		$left = array_filter($jobs, fn (int $id): bool => $this->statusOf($id) === Status::Queued);
		self::assertSame([$this->logged[0][1]['fileId']], array_values(array_map(fn (int $id): int => $this->mapper->find($id)->getFileId(), $left)));
	}

	/** More files than one question to the database takes. */
	public function testALongListIsAskedInParts(): void {
		$last = $this->waiting(3000)->getId();
		$folder = $this->folder('files/Akten', [3000 => [1, 'files/Akten/Bescheid.pdf']]);

		$gone = $this->access->filesBelow($folder, [...range(1000, 2500), 3000]);

		self::assertSame([[3000], 2], [$gone, $this->cacheReads]);
		$this->delete($folder);
		self::assertSame(Status::Cancelled, $this->statusOf($last));
	}

	// -- a deletion that fails (04-43-REVIEW, WR-01) ------------------------------

	/** @return iterable<string, array{0: bool}> */
	public static function kinds(): iterable {
		yield 'a file' => [false];
		yield 'a folder' => [true];
	}

	/** The server announces the deletion first and may then refuse it: a lock, the storage, another app. */
	#[DataProvider('kinds')]
	public function testAnAnnouncedDeletionAloneEndsNothing(bool $folder): void {
		[$review, $queued] = $this->twoOpenJobs();
		$node = $folder ? $this->folder('files/Akten', [42 => [1, 'files/Akten/Bescheid.pdf']]) : $this->original();
		$listener = $this->listener();

		$listener->handle(new BeforeNodeDeletedEvent($node));

		self::assertSame([Status::Review, Status::Queued], [$this->statusOf($review), $this->statusOf($queued)]);
		// Another node that is gone is not this one, and the second try counts.
		$this->delete($this->elsewhere('/alice/files/Andere'), $listener);
		self::assertSame([Status::Review, Status::Queued], [$this->statusOf($review), $this->statusOf($queued)]);
		$this->delete($node, $listener);
		self::assertSame([Status::Cancelled, Status::Cancelled], [$this->statusOf($review), $this->statusOf($queued)]);
	}

	/** What an earlier attempt found says nothing about the next one at the same path. */
	public function testALaterDeletionAtTheSamePathStartsAnew(): void {
		$job = $this->waiting(42)->getId();
		$listener = $this->listener();
		$folder = $this->folder('files/Akten', [42 => [1, 'files/Akten/Bescheid.pdf']]);
		$listener->handle(new BeforeNodeDeletedEvent($folder));

		// The file was moved away, then the empty folder goes; then the lookup fails.
		$this->cached[42] = [1, 'files/Bescheid.pdf'];
		$this->delete($folder, $listener);
		self::assertSame(Status::Queued, $this->statusOf($job));

		$this->cached[42] = [1, 'files/Akten/Bescheid.pdf'];
		$listener->handle(new BeforeNodeDeletedEvent($folder));
		$this->cacheFails = new \RuntimeException('gone');
		$this->delete($folder, $listener);
		self::assertSame(Status::Queued, $this->statusOf($job));
	}

	/** An app deletes something else while a deletion is announced. */
	public function testDeletionsInsideEachOtherKeepApart(): void {
		$inner = $this->waiting(42)->getId();
		$outer = $this->waiting(43)->getId();
		$folder = $this->folder('files/Akten', [43 => [1, 'files/Akten/Antrag.pdf']]);
		$listener = $this->listener();

		$listener->handle(new BeforeNodeDeletedEvent($folder));
		$this->delete($this->original(), $listener);
		self::assertSame([Status::Cancelled, Status::Queued], [$this->statusOf($inner), $this->statusOf($outer)]);
		$listener->handle(new NodeDeletedEvent($this->gone($folder)));
		self::assertSame(Status::Cancelled, $this->statusOf($outer));
	}

	/** The job of a second user that starts between the two events ends as well. */
	public function testAJobStartedDuringTheDeletionEnds(): void {
		$first = $this->waiting(42)->getId();
		$folder = $this->folder('files/Akten', [42 => [1, 'files/Akten/Bescheid.pdf']]);
		$listener = $this->listener();

		$listener->handle(new BeforeNodeDeletedEvent($folder));
		$second = $this->waiting(42, 'bob')->getId();
		$listener->handle(new NodeDeletedEvent($this->gone($folder)));

		self::assertSame([Status::Cancelled, Status::Cancelled], [$this->statusOf($first), $this->statusOf($second)]);
	}

	/** A long process may delete a lot: nothing of it stays in memory. */
	public function testNothingIsRememberedAfterTheDeletion(): void {
		$this->waiting(42);
		$listener = $this->listener();
		$this->delete($this->folder('files/Akten', [42 => [1, 'files/Akten/Bescheid.pdf']]), $listener);
		$listener->handle(new BeforeNodeDeletedEvent($this->folder('files/Leer', [])));

		self::assertSame([], (new \ReflectionProperty($listener, 'announced'))->getValue($listener));
	}

	private function elsewhere(string $path): File {
		$file = $this->createMock(File::class);
		$file->method('getId')->willReturn(99);
		$file->method('getPath')->willReturn($path);
		return $file;
	}

	public function testAnotherEventIsIgnored(): void {
		[$review] = $this->twoOpenJobs();
		$this->listener()->handle(new Event());
		self::assertSame(Status::Review, $this->statusOf($review));
	}

	public function testAnExceptionIsSwallowed(): void {
		[$review] = $this->twoOpenJobs();
		$file = $this->createMock(File::class);
		$file->method('getId')->willThrowException(new \RuntimeException('/alice/files/Bescheid.pdf'));

		// The file operation of the user goes on: nothing escapes.
		$this->listener()->handle(new NodeWrittenEvent($file));

		self::assertSame(Status::Review, $this->statusOf($review));
	}
}
