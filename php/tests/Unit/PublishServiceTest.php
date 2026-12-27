<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\ExAppService;
use OCA\PiiRedaction\Service\OverwriteGuard;
use OCA\PiiRedaction\Service\PublishService;
use OCA\PiiRedaction\Service\ReaderContext;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\Files\NotPermittedException;
use OCP\Http\Client\IResponse;
use OCP\IUserManager;
use OCP\IUserSession;
use OCP\Lock\LockedException;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * Placing the copy: checksum and size against the ack, the checks on the
 * original as its initiator, the name rule and the collision rule, with the
 * real JobService against the database of the test instance.
 */
#[CoversClass(PublishService::class)]
final class PublishServiceTest extends TestCase {
	use ExAppServiceFactory;
	use JobServiceFactory;

	private const BYTES = '%PDF-1.7 placeholder without any original content';

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
		PacedStream::$seconds = 0;
	}

	protected function tearDown(): void {
		$this->cleanTables();
		parent::tearDown();
	}

	private function publisher(?ExAppService $exApp = null, ?LoggerInterface $logger = null): PublishService {
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturnCallback(fn (): int => $this->clock + PacedStream::$seconds);
		return new PublishService(
			$this->service,
			$exApp ?? $this->exApp,
			$this->access,
			new ReaderContext($this->createMock(IUserSession::class), $this->createMock(IUserManager::class)),
			new OverwriteGuard(),
			$time,
			$logger ?? $this->createMock(LoggerInterface::class),
		);
	}

	/** A job that went the whole way to verified with the given ack values. */
	private function verified(?string $sha256 = null, ?int $size = null): Job {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->toReview($claim['job'], 1, 992, 1403);
		$this->service->toApproved($this->mapper->find($claim['job']->getId()), 'alice');
		$apply = $this->mapper->claimNext();
		self::assertNotNull($apply);
		$this->service->toVerified($apply['job'], $sha256 ?? hash('sha256', self::BYTES), $size ?? strlen(self::BYTES));
		return $this->mapper->find($apply['job']->getId());
	}

	/** The container answers with $bytes as a stream. */
	private function serving(string $bytes): void {
		$stream = fopen('php://temp', 'w+b');
		self::assertIsResource($stream);
		fwrite($stream, $bytes);
		rewind($stream);
		$response = $this->createMock(IResponse::class);
		$response->method('getStatusCode')->willReturn(200);
		$response->method('getBody')->willReturn($stream);
		$this->outputResponse = $response;
	}

	/** The container answers at this pace: $read bytes at most at a time, a second every $reads times. */
	private function servingAt(string $bytes, int $read, int $reads): void {
		stream_wrapper_register('paced', PacedStream::class);
		PacedStream::$bytes = $bytes;
		PacedStream::$at = 0;
		PacedStream::$read = $read;
		PacedStream::$reads = $reads;
		PacedStream::$count = 0;
		$stream = fopen('paced://copy', 'rb');
		stream_wrapper_unregister('paced');
		self::assertIsResource($stream);
		$response = $this->createMock(IResponse::class);
		$response->method('getStatusCode')->willReturn(200);
		$response->method('getBody')->willReturn($stream);
		$this->outputResponse = $response;
	}

	private function reloaded(Job $job): Job {
		return $this->mapper->find($job->getId());
	}

	public function testTheCopyIsPlacedNextToTheOriginalAndTheJobIsPublished(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);

		$this->publisher()->publish($job);

		self::assertSame([['name' => 'Bescheid_redacted.pdf', 'bytes' => self::BYTES]], $this->created);
		$after = $this->reloaded($job);
		self::assertSame(Status::Published, $after->getStatusEnum());
		self::assertSame(99, $after->getOutputFileId());
		self::assertContains('copy_created', $this->subjects());
	}

	/**
	 * The time limit of the request holds for each read alone. A copy that
	 * drips would keep the cron process for days, so it is given up like one
	 * whose connection broke off, and CleanupJob queues it again.
	 */
	public function testACopyThatDripsIsGivenUp(): void {
		$bytes = str_repeat('x', 20000);
		$job = $this->verified(hash('sha256', $bytes), strlen($bytes));
		$this->servingAt($bytes, 1, 1);

		$this->publisher()->publish($job);

		self::assertLessThan(10 * 60, PacedStream::$seconds);
		self::assertSame([], $this->created);
		self::assertSame(Status::Verified, $this->reloaded($job)->getStatusEnum());
	}

	/** Longer than any fixed limit for a drip, but it goes on: 80 KiB a second. */
	public function testASlowCopyThatGoesOnIsPlaced(): void {
		$bytes = str_repeat('0123456789abcdef', 1048576);
		$job = $this->verified(hash('sha256', $bytes), strlen($bytes));
		$this->servingAt($bytes, 8192, 10);

		$this->publisher()->publish($job);

		self::assertGreaterThan(200, PacedStream::$seconds);
		self::assertSame(Status::Published, $this->reloaded($job)->getStatusEnum());
	}

	public function testTheNameFollowsTheLanguageOfTheInitiator(): void {
		$this->languages['alice'] = 'de_DE';
		$job = $this->verified();
		$this->serving(self::BYTES);

		$this->publisher()->publish($job);

		self::assertSame("Bescheid_geschw\u{00E4}rzt.pdf", $this->created[0]['name'] ?? null);
	}

	public function testATakenNameGetsANumber(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);
		$this->takenNames = ['Bescheid_redacted.pdf'];

		$this->publisher()->publish($job);

		self::assertSame('Bescheid_redacted (2).pdf', $this->created[0]['name'] ?? null);
		self::assertSame(Status::Published, $this->reloaded($job)->getStatusEnum());
	}

	public function testAnotherChecksumFailsTheJobAndWritesNothing(): void {
		$job = $this->verified();
		$this->serving(self::BYTES . 'X');

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		$after = $this->reloaded($job);
		self::assertSame(Status::Failed, $after->getStatusEnum());
		self::assertSame('check_error', $after->getReason());
	}

	/** More than the container reported: not the file it checked. */
	public function testAnotherSizeFailsTheJob(): void {
		$job = $this->verified(null, strlen(self::BYTES) - 1);
		$this->serving(self::BYTES);

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertSame('check_error', $this->reloaded($job)->getReason());
	}

	public function testAStreamAboveTheCeilingFailsTheJob(): void {
		$job = $this->verified();
		$this->serving(str_repeat('a', PublishService::MAX_OUTPUT_BYTES + 1));

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertSame('check_error', $this->reloaded($job)->getReason());
	}

	public function testAChangedOriginalMakesTheJobStale(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);
		$this->etag = 'etag-2';

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertSame(Status::Stale, $this->reloaded($job)->getStatusEnum());
	}

	public function testADeletedOriginalCancelsTheJob(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);
		$this->readable = false;
		$this->cached = [];
		$this->cacheReadInTransaction = [];

		$this->publisher()->publish($job);

		$after = $this->reloaded($job);
		self::assertSame(Status::Cancelled, $after->getStatusEnum());
		self::assertSame('original_deleted', $after->getReason());
		self::assertNotContains('copy_created', $this->subjects());
		// Asked twice, and the second time the primary database.
		self::assertSame([false, true], $this->cacheReadInTransaction);
	}

	/** On its way to another shard, or not on the replica yet. */
	public function testAnOriginalMissingForAMomentKeepsTheJob(): void {
		$job = $this->verified();
		$before = $this->reloaded($job);
		$this->serving(self::BYTES);
		$this->readable = false;
		$this->cached = [42 => [1, 'files/Bescheid.pdf']];
		$this->cacheReads = 0;
		$this->cacheMissesAt = 1;

		$this->publisher()->publish($job);

		self::assertSame(2, $this->cacheReads);
		self::assertSame([], $this->created);
		self::assertEquals($before, $this->reloaded($job));
	}

	public function testAFolderThatIsNotWritableFailsTheJob(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);
		$this->folderWritable = false;

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertSame('target_not_writable', $this->reloaded($job)->getReason());
	}

	public function testARefusedWriteFailsTheJobAsNotWritable(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);
		$this->newFileFails = new NotPermittedException('/alice/files/Bescheid_redacted.pdf');

		$this->publisher()->publish($job);

		self::assertSame('target_not_writable', $this->reloaded($job)->getReason());
	}

	public function testADownloadBlockFailsTheJob(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);
		$this->downloadAllowed = false;

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertSame('download_blocked', $this->reloaded($job)->getReason());
	}

	/** @return iterable<string, array{0: mixed}> what comes back for the output, a number being a status */
	public static function noAnswer(): iterable {
		yield 'no connection' => [['error' => 'Connection refused']];
		yield 'AppAPI refuses to ask' => [null];
		yield 'the call fails' => ['throws'];
		foreach ([500, 502, 503, 504, 302, 204, 400, 403, 404, 410] as $status) {
			yield "status {$status}" => [$status];
		}
	}

	/** The container is away or in between somebody else answers: the reviewed copy is still there later. */
	#[DataProvider('noAnswer')]
	public function testAContainerThatIsAwayKeepsTheJob(mixed $answer): void {
		$job = $this->verified();
		$before = $this->reloaded($job);

		$this->publisher($this->answering($answer))->publish($job);

		self::assertSame([], $this->created);
		self::assertEquals($before, $this->reloaded($job));
	}


	/** The container stopped in the middle of the copy: that is no wrong copy. */
	public function testACopyThatBreaksOffKeepsTheJob(): void {
		$job = $this->verified();
		$before = $this->reloaded($job);
		$this->serving(substr(self::BYTES, 0, -1));

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertEquals($before, $this->reloaded($job));
	}

	/** The server tells its hooks nothing, so an existing file could not be protected. */
	public function testAWriteThatWouldNotBeGuardedWaitsForAnotherProcess(): void {
		$job = $this->verified();
		$before = $this->reloaded($job);
		$this->serving(self::BYTES);
		$this->readHeard = false;

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertEquals($before, $this->reloaded($job));
	}

	/** The proof was there and the write came silently: placed, said, and never deleted by the app. */
	public function testASilentWriteIsLoggedAndItsCopyNeverDeleted(): void {
		$job = $this->verified();
		$this->serving(self::BYTES);
		$this->writeHeard = false;
		$logger = $this->createMock(LoggerInterface::class);
		$logger->expects(self::once())->method('warning')->with('PII Redaction: copy written without protection', ['jobId' => $job->getId()]);
		$logger->expects(self::once())->method('info')->with('PII Redaction: copy stays, its job was not published', ['jobId' => $job->getId()]);
		$this->meanwhile = fn () => $this->service->toStale($this->reloaded($job));

		$this->publisher(null, $logger)->publish($job);

		self::assertCount(1, $this->created);
		self::assertSame(Status::Stale, $this->reloaded($job)->getStatusEnum());
	}

	/** Somebody works with a file of that folder right now: no reason to give the copy up. */
	public function testALockedFileKeepsTheJob(): void {
		$job = $this->verified();
		$before = $this->reloaded($job);
		$this->serving(self::BYTES);
		$this->newFileFails = new LockedException('Akten');

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertEquals($before, $this->reloaded($job));
	}

	private function answering(mixed $answer): ExAppService {
		return $this->service(null, fn (): mixed => match (true) {
			$answer === 'throws' => throw new \RuntimeException('no route'),
			is_int($answer) => $this->response($answer, 'not a copy'),
			default => $answer,
		});
	}

	public function testAJobThatIsNotVerifiedIsLeftAlone(): void {
		$job = $this->service->start('alice', 42)['job'];
		self::assertNotNull($job);
		$this->serving(self::BYTES);

		$this->publisher()->publish($job);

		self::assertSame([], $this->created);
		self::assertSame(Status::Queued, $this->reloaded($job)->getStatusEnum());
	}
}

/** A body that arrives at a pace of its own; $seconds is the time it has taken. */
final class PacedStream {
	public static int $seconds = 0;
	public static string $bytes = '';
	public static int $at = 0;
	public static int $read = 1;
	public static int $reads = 1;
	public static int $count = 0;
	/** @var resource|null */
	public $context;

	public function stream_open(string $path): bool {
		return true;
	}

	public function stream_read(int $count): string {
		if (++self::$count % self::$reads === 0) {
			self::$seconds++;
		}
		$chunk = substr(self::$bytes, self::$at, min($count, self::$read));
		self::$at += strlen($chunk);
		return $chunk;
	}

	public function stream_eof(): bool {
		return self::$at >= strlen(self::$bytes);
	}
}
