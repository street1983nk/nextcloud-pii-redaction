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
use OCP\EventDispatcher\Event;
use OCP\Files\Events\Node\BeforeNodeDeletedEvent;
use OCP\Files\Events\Node\NodeWrittenEvent;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\Mount\IMountPoint;
use OCP\IDBConnection;
use PHPUnit\Framework\Attributes\CoversClass;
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
		return new FileLifecycleListener($mapper ?? $this->mapper, $this->service, $logger);
	}

	/**
	 * A folder that knows these files below it, by id: the path and the mount
	 * point of each, or what the lookup throws.
	 *
	 * @param array<int, array{0: string, 1: string}|\Throwable> $files
	 */
	private function folder(string $path, array $files, ?int &$lookups = 0): Folder {
		$folder = $this->createMock(Folder::class);
		$folder->method('getId')->willReturn(7);
		$folder->method('getPath')->willReturn($path);
		$folder->method('getMountPoint')->willReturn($this->mountedAt('/alice/'));
		$folder->method('getById')->willReturnCallback(function (int $id) use ($files, &$lookups): array {
			$lookups++;
			$found = $files[$id] ?? null;
			if ($found instanceof \Throwable) {
				throw $found;
			}
			if ($found === null) {
				return [];
			}
			$file = $this->createMock(File::class);
			$file->method('getId')->willReturn($id);
			$file->method('getPath')->willReturn($found[0]);
			$file->method('getMountPoint')->willReturn($this->mountedAt($found[1]));
			return [$file];
		});
		return $folder;
	}

	private function mountedAt(string $path): IMountPoint {
		$mount = $this->createMock(IMountPoint::class);
		$mount->method('getMountPoint')->willReturn($path);
		return $mount;
	}

	private function waiting(int $fileId, string $uid = 'alice'): Job {
		return $this->mapper->enqueue($fileId, $uid, 'etag-1', Mode::Redact, Lang::En);
	}

	private function original(int $id = 42): File {
		$file = $this->createMock(File::class);
		$file->method('getId')->willReturn($id);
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

		$this->listener()->handle(new BeforeNodeDeletedEvent($this->original()));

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
		$lookups = 0;

		$this->listener()->handle(new NodeWrittenEvent($this->folder('/alice/files/Akten', [42 => ['/alice/files/Akten/Bescheid.pdf', '/alice/']], $lookups)));

		self::assertSame([Status::Review, Status::Queued], [$this->statusOf($review), $this->statusOf($queued)]);
		self::assertSame(0, $lookups);
	}

	public function testADeletedFolderCancelsTheJobsBelowItWithoutANotification(): void {
		[$review, $queued] = $this->twoOpenJobs();
		$foreign = $this->waiting(42, 'bob')->getId();
		$deeper = $this->waiting(43)->getId();
		$outside = $this->waiting(44)->getId();
		$before = $this->sent;

		$this->listener()->handle(new BeforeNodeDeletedEvent($this->folder('/alice/files/Akten', [
			42 => ['/alice/files/Akten/Bescheid.pdf', '/alice/'],
			43 => ['/alice/files/Akten/2026/Antrag.pdf', '/alice/'],
		])));

		foreach ([$review, $queued, $foreign, $deeper] as $jobId) {
			$job = $this->mapper->find($jobId);
			self::assertSame([Status::Cancelled, 'original_deleted', Task::Purge], [$job->getStatusEnum(), $job->getReason(), $job->getTaskEnum()]);
			self::assertSame([], $this->shownFor($jobId));
		}
		self::assertSame(Status::Queued, $this->statusOf($outside));
		self::assertSame($before, $this->sent);
		self::assertSame([], $this->logged);
	}

	/** "Akten" begins like "Akte", and it is another folder. */
	public function testAFolderWithALongerNameIsAnotherFolder(): void {
		$job = $this->waiting(42)->getId();

		$this->listener()->handle(new BeforeNodeDeletedEvent($this->folder('/alice/files/Akte', [42 => ['/alice/files/Akten/Bescheid.pdf', '/alice/']])));

		self::assertSame(Status::Queued, $this->statusOf($job));
	}

	/** A share mounted into the folder is not deleted with it. */
	public function testAFileOfAMountBelowTheFolderStays(): void {
		$job = $this->waiting(42)->getId();

		$this->listener()->handle(new BeforeNodeDeletedEvent($this->folder('/alice/files/Akten', [42 => ['/alice/files/Akten/Team/Bescheid.pdf', '/alice/files/Akten/Team/']])));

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
		$folder->expects(self::never())->method('getById');
		$folder->expects(self::never())->method('getFirstNodeById');
		$folder->expects(self::never())->method('getMountPoint');

		$this->listener(new JobMapper($db, $this->createMock(ITimeFactory::class)))->handle(new BeforeNodeDeletedEvent($folder));

		self::assertSame(1, $queries);
		self::assertSame([], $this->logged);
	}

	public function testAFileThatCannotBeLookedUpKeepsNothingElseOpen(): void {
		$first = $this->waiting(41)->getId();
		$broken = $this->waiting(42)->getId();
		$last = $this->waiting(43)->getId();

		$this->listener()->handle(new BeforeNodeDeletedEvent($this->folder('/alice/files/Akten', [
			41 => ['/alice/files/Akten/A.pdf', '/alice/'],
			42 => new \RuntimeException('/alice/files/Akten/Bescheid.pdf'),
			43 => ['/alice/files/Akten/B.pdf', '/alice/'],
		])));

		self::assertSame(
			[Status::Cancelled, Status::Queued, Status::Cancelled],
			[$this->statusOf($first), $this->statusOf($broken), $this->statusOf($last)],
		);
		self::assertSame([['PII Redaction: file event not handled', ['fileId' => 42, 'class' => \RuntimeException::class]]], $this->logged);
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
