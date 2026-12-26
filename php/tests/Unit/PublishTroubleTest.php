<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\BackgroundJob\PublishJob;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Recheck;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\PublishService;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\IJobList;
use OCP\Constants;
use OCP\Files\Cache\CacheEntryInsertedEvent;
use OCP\Files\Events\Node\NodeCreatedEvent;
use OCP\Files\File;
use OCP\Files\FileInfo;
use OCP\Files\Folder;
use OCP\Files\GenericFileException;
use OCP\Files\IRootFolder;
use OCP\Files\Node;
use OCP\Files\NotPermittedException;
use OCP\Files\StorageNotAvailableException;
use OCP\IUserManager;
use OCP\IUserSession;
use OCP\Lock\ILockingProvider;
use OCP\Lock\LockedException;
use OCP\Server;
use OCP\Share\IManager as IShareManager;
use OCP\Share\IShare;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\Attributes\WithoutErrorHandler;
use PHPUnit\Framework\TestCase;

/**
 * Placing a copy when the storage, the space or the share fails (review of
 * 04-44), through the background job as cron runs it: a trouble that passes
 * costs time and not the review of the user, and what stays ends visibly.
 */
#[CoversClass(PublishJob::class)]
#[CoversClass(PublishService::class)]
final class PublishTroubleTest extends TestCase {
	use RealFiles;

	private const NOTES = 'notes of the user';
	private const SECOND = 'Bescheid_redacted (2).pdf';

	/** @var list<array{0: string, 1: \Closure}> */
	private array $rootListeners = [];

	protected function setUp(): void {
		parent::setUp();
		$this->setUpRealFiles();
	}

	protected function tearDown(): void {
		foreach ($this->rootListeners as [$signal, $listener]) {
			Server::get(IRootFolder::class)->removeListener('\OC\Files', $signal, $listener);
		}
		$this->tearDownRealFiles();
		parent::tearDown();
	}

	// -- the original is out of reach (WR-01) -------------------------------------

	/**
	 * Away is not deleted: the copy lands when the storage is back. The server
	 * itself warns about a storage without a root ("Undefined array key -1").
	 */
	#[WithoutErrorHandler]
	public function testAnOriginalOutOfReachForAMomentKeepsTheJob(): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->away(true);

		$after = $this->place($job);

		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		$this->away(false);
		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($folder));

		$after = $this->place($this->crashed($job));
		self::assertSame(Status::Published, $after->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($folder));
	}

	/** Nobody may read it any more: no copy, and the last attempt says why. */
	public function testAWithdrawnShareLeavesNoCopyAndEndsVisibly(): void {
		[$owner, $folder, $share] = $this->received(Constants::PERMISSION_ALL);
		$job = $this->verifiedJob($this->users[1], $folder);
		Server::get(IShareManager::class)->deleteShare($share);
		\OC_Util::tearDownFS();

		self::assertSame(Status::Verified, $this->place($job)->getStatusEnum());
		$after = $this->place($this->store($job, Status::Verified, JobMapper::MAX_ATTEMPTS));

		self::assertSame([Status::Failed, 'not_readable', Task::Purge], [$after->getStatusEnum(), $after->getReason(), $after->getTaskEnum()]);
		self::assertSame(['job_failed'], $this->announced);
		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($owner));
		// What the page behind the notification asks.
		$service = $this->jobService();
		self::assertSame(Recheck::Missing, $service->recheckMember($after->getId(), $this->users[1]));
		self::assertSame($after->getId(), $service->outOfReach($after->getId(), $this->users[1])?->getId());
		self::assertNull($service->outOfReach($after->getId(), $this->users[0]));
	}

	public function testADeletedOriginalStillCancelsTheJob(): void {
		$folder = $this->newUser();
		$job = $this->verifiedJob($this->users[0], $folder);
		$qb = $this->db->getQueryBuilder();
		$qb->delete('filecache')->where($qb->expr()->eq('fileid', $qb->createNamedParameter($job->getFileId())))->executeStatement();
		\OC_Util::tearDownFS();

		$after = $this->place($job);

		self::assertSame([Status::Cancelled, 'original_deleted'], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame([], $this->announced);
	}

	// -- the storage fails for a moment (WR-02) -----------------------------------

	/** @return iterable<string, array{0: \Throwable}> */
	public static function failures(): iterable {
		yield 'the storage is gone' => [new StorageNotAvailableException('/secret/share')];
		yield 'the upload fails' => [new GenericFileException('/secret/share')];
		yield 'an error of this app' => [new \TypeError('/secret/share')];
	}

	#[DataProvider('failures')]
	public function testAFailingStorageEndsTheJobOnlyAtTheLastAttempt(\Throwable $failure): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->storage->fails = $failure;

		foreach ([0, JobMapper::MAX_ATTEMPTS - 1] as $attempts) {
			$this->logged = [];
			$after = $this->place($this->store($job, Status::Verified, $attempts));
			self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()], "attempt {$attempts}");
			self::assertSame([['PII Redaction: publishing failed', ['jobId' => $job->getId(), 'class' => $failure::class]]], $this->logged);
		}
		$after = $this->place($this->store($job, Status::Verified, JobMapper::MAX_ATTEMPTS));

		self::assertSame([Status::Failed, 'check_error'], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['job_failed'], $this->announced);
		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($folder));
	}

	/** @return iterable<string, array{0: bool}> */
	public static function bodies(): iterable {
		yield 'the copy comes as a string' => [false];
		yield 'the copy comes as a stream' => [true];
	}

	/** The temporary folder of the web server is full: it is no wrong copy. */
	#[DataProvider('bodies')]
	public function testAFullTemporaryStreamKeepsTheJob(bool $stream): void {
		$folder = $this->newUser();
		$job = $this->verifiedJob($this->users[0], $folder);
		if ($stream) {
			$this->body = tmpfile();
			self::assertIsResource($this->body);
			fwrite($this->body, self::BYTES);
			rewind($this->body);
		}
		FullTemporaryStream::$opened = 0;
		stream_wrapper_unregister('php');
		stream_wrapper_register('php', FullTemporaryStream::class);
		try {
			$after = $this->place($job);
		} finally {
			stream_wrapper_restore('php');
		}

		self::assertGreaterThan(0, FullTemporaryStream::$opened);
		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($folder));
	}

	/** Moved on the storage between the look at the original and the write. */
	public function testAFolderThatMovesMeanwhileGetsTheCopyLater(): void {
		$nas = $this->newExternalFolder();
		$folder = $nas->newFolder('Akten');
		$folder->newFile('Bescheid.pdf', 'the original');
		$job = $this->verifiedJob($this->users[0], $folder);
		$moved = false;
		$this->onRoot('preWrite', function (Node $node) use (&$moved): void {
			if ($node->getName() === self::COPY && !$moved) {
				$moved = true;
				self::assertTrue($this->storage->rename('Akten', 'Ablage'));
				$this->storage->getUpdater()->renameFromStorage($this->storage, 'Akten', 'Ablage');
			}
		});

		$after = $this->place($job);

		self::assertTrue($moved, 'the folder was never moved');
		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		$after = $this->place($this->crashed($job));
		self::assertSame(Status::Published, $after->getStatusEnum());
		$now = $nas->get('Ablage');
		self::assertInstanceOf(Folder::class, $now);
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($now));
	}

	// -- a lock after the write (WR-04) ---------------------------------------------

	/** @return iterable<string, array{0: \Throwable}> */
	public static function afterTheWrite(): iterable {
		yield 'locked' => [new LockedException('/secret/path')];
		yield 'not permitted' => [new NotPermittedException('/secret/path')];
	}

	/**
	 * The copy lies there, whole, and the server throws: the next attempt takes
	 * it. It took the last space, which is not why the write failed.
	 */
	#[DataProvider('afterTheWrite')]
	public function testAFailureAfterTheWriteKeepsTheJobAndItsCopy(\Throwable $failure): void {
		$folder = $this->newUser();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->quota($folder, strlen(self::BYTES));
		$throws = true;
		$this->onRoot('postCreate', static function (Node $node) use (&$throws, $failure): void {
			if ($throws && $node->getName() === self::COPY) {
				throw $failure;
			}
		});

		$after = $this->place($job);

		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($folder));
		$copy = $folder->get(self::COPY)->getId();
		$throws = false;

		$after = $this->place($this->crashed($job));

		self::assertSame([Status::Published, $copy], [$after->getStatusEnum(), $after->getOutputFileId()]);
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($folder));
	}

	// -- not enough space (WR-03) -----------------------------------------------------

	public function testAQuotaThatIsTooSmallEndsTheJobWithItsReason(): void {
		$folder = $this->newUser();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->quota($folder, strlen(self::BYTES) - 1);

		$after = $this->place($job);

		self::assertSame([Status::Failed, 'storage_full'], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['job_failed'], $this->announced);
		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($folder));
		self::assertSame([], $this->trashOf($this->users[0]), 'it was written although the space was known');
	}

	public function testAQuotaThatFitsExactlyTakesTheCopy(): void {
		$folder = $this->newUser();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->quota($folder, strlen(self::BYTES));


		self::assertSame(Status::Published, $this->place($job)->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($folder));
	}

	/** A file of the user takes the name and the space at the last moment. */
	public function testAFileInTheGapStaysWhenItTakesTheLastSpace(): void {
		$folder = $this->newUser();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->quota($folder, strlen(self::BYTES));
		$beginning = substr(self::BYTES, 0, 20);
		$notes = $this->inTheGap($folder, $beginning);

		$after = $this->place($job);

		self::assertSame([Status::Failed, 'storage_full'], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => $beginning], self::files($folder));
		self::assertSame($notes->id, $folder->get(self::COPY)->getId());
	}

	/** @return iterable<string, array{0: int, 1: bool}> */
	public static function cuts(): iterable {
		foreach ([1, 20, strlen(self::BYTES) - 1] as $bytes) {
			yield "{$bytes} bytes, and it fails" => [$bytes, false];
			yield "{$bytes} bytes, and it says nothing" => [$bytes, true];
		}
	}

	/** The disk is full and does not say so before: the torn file goes, the job says why. */
	#[DataProvider('cuts')]
	public function testATornFileOfThisCallGoes(int $bytes, bool $silently): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$silently ? $this->storage->silently = $bytes : $this->storage->room = $bytes;
		$asked = 0;
		$this->storage->free = static function () use (&$asked): int {
			return ++$asked === 1 ? 1_000_000 : 0;
		};

		$after = $this->place($job);

		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($folder));
		self::assertSame(['NAS/' . self::COPY], $this->trashOf($this->users[0]));
		self::assertSame([Status::Failed, 'storage_full'], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['job_failed'], $this->announced);
	}

	/** @return iterable<string, array{0: bool, 1: bool}> */
	public static function empties(): iterable {
		yield 'it fails, and the disk is full' => [false, true];
		yield 'it fails, and nobody knows why' => [false, false];
		yield 'it says nothing, and the disk is full' => [true, true];
		yield 'it says nothing, and nobody knows why' => [true, false];
	}

	/** Nothing in a file without bytes shows whose it is, so it may be one of the user: it stays. */
	#[DataProvider('empties')]
	public function testAnEmptyFileIsNeverDeleted(bool $silently, bool $full): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$silently ? $this->storage->silently = 0 : $this->storage->room = 0;
		$asked = 0;
		$this->storage->free = static function () use (&$asked, $full): int {
			return ++$asked === 1 || !$full ? 1_000_000 : 0;
		};

		$after = $this->place($job);

		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => ''], self::files($folder));
		self::assertSame([], $this->trashOf($this->users[0]));
		self::assertSame('PII Redaction: incomplete copy not deleted', $this->saidOfTheCopy()[0] ?? null);
		self::assertSame($full ? [Status::Failed, 'storage_full'] : [Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		$this->storage->silently = $this->storage->room = null;
		$this->storage->free = FileInfo::SPACE_UNKNOWN;
		$after = $this->place($this->crashed($job));
		self::assertSame(Status::Published, $after->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original', self::SECOND => self::BYTES, self::COPY => ''], self::files($folder));
	}

	/** Nobody knows whether the space was the cause: another attempt. */
	#[DataProvider('cuts')]
	public function testATornFileWithoutAKnownCauseIsTriedAgain(int $bytes, bool $silently): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$silently ? $this->storage->silently = $bytes : $this->storage->room = $bytes;

		$after = $this->place($job);

		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($folder));
		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		$this->storage->silently = $this->storage->room = null;
		self::assertSame(Status::Published, $this->place($this->crashed($job))->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($folder));
	}

	/** Too short, and nobody can look into it: that is no copy the user may rely on. */
	public function testATornFileThatCannotBeReadIsNeverPublished(): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->storage->silently = 20;
		$this->storage->unreadable = self::COPY;

		$after = $this->place($job);

		self::assertSame([Status::Verified, null, null], [$after->getStatusEnum(), $after->getReason(), $after->getOutputFileId()]);
		self::assertSame(
			['PII Redaction: incomplete copy not deleted', 'PII Redaction: copy not written now, trying again later'],
			$this->saidOfTheCopy(),
		);
		$this->storage->silently = $this->storage->unreadable = null;
		$after = $this->place($this->crashed($job));
		self::assertSame([Status::Published, $folder->get(self::SECOND)->getId()], [$after->getStatusEnum(), $after->getOutputFileId()]);
		self::assertSame([self::SECOND => self::BYTES, self::COPY => substr(self::BYTES, 0, 20)], array_slice(self::files($folder), 1));
	}

	/** The bytes to compare with are cut off themselves: then nobody can tell either. */
	public function testAPartIsNoOthersFileWhenTheTemporaryBytesAreGone(): void {
		$part = $this->newUser()->newFile('part', substr(self::BYTES, 0, 20));
		$begins = new \ReflectionMethod(PublishService::class, 'begins');
		foreach ([self::BYTES => true, substr(self::BYTES, 0, 10) => null, str_repeat('x', 30) => false] as $bytes => $expected) {
			$temp = tmpfile();
			self::assertIsResource($temp);
			fwrite($temp, $bytes);

			self::assertSame($expected, $begins->invoke(null, $temp, $part, strlen(self::BYTES)));
		}
	}

	/** @return iterable<string, array{0: bool}> */
	public static function throwsDuringTheWrite(): iterable {
		yield 'before the server knows of the file' => [false];
		yield 'after it' => [true];
	}

	/**
	 * The server keeps the lock of a write that threw until the process ends:
	 * the app cannot look into the part and leaves it, and the next attempt
	 * does not know any more whose it is.
	 */
	#[DataProvider('throwsDuringTheWrite')]
	public function testAPartStaysWhenTheServerThrewDuringTheWrite(bool $known): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->storage->silently = 20;
		$failure = $throws = new GenericFileException('/secret/share');
		if ($known) {
			$this->listenTo(CacheEntryInsertedEvent::class, static function (CacheEntryInsertedEvent $event) use (&$throws): void {
				if ($throws !== null && $event->getPath() === self::COPY) {
					throw $throws;
				}
			});
		} else {
			$this->storage->breaks = $failure;
		}

		$after = $this->place($job);

		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['PII Redaction: publishing failed', ['jobId' => $job->getId(), 'class' => $failure::class]], end($this->logged));
		self::assertSame($known ? ['PII Redaction: incomplete copy not deleted'] : [], $this->saidOfTheCopy());
		$this->storage->silently = $this->storage->breaks = $throws = null;
		$after = $this->place($this->crashed($job));
		self::assertSame([Status::Published, $folder->get(self::SECOND)->getId()], [$after->getStatusEnum(), $after->getOutputFileId()]);
		self::assertSame([self::SECOND => self::BYTES, self::COPY => substr(self::BYTES, 0, 20)], array_slice(self::files($folder), 1));
	}

	/** @return iterable<string, array{0: string}> */
	public static function takers(): iterable {
		yield 'when it is written' => ['postWrite'];
		yield 'when it is created' => ['postCreate'];
	}

	/**
	 * Another app takes the copy away at once: one copy, and the job knows it.
	 * The server looks at a new file before it tells the apps (WatcherConnector).
	 */
	#[DataProvider('takers')]
	public function testACopyThatIsTakenAwayAtOnceIsWrittenOnlyOnce(string $signal): void {
		$folder = $this->newUser();
		$inbox = $folder->newFolder('Ablage');
		$job = $this->verifiedJob($this->users[0], $folder);
		$taken = 0;
		$this->onRoot($signal, static function (Node $node) use ($folder, $inbox, &$taken): void {
			if ($node->getName() === self::COPY) {
				$folder->get(self::COPY)->move($inbox->getPath() . "/{$taken}.pdf");
				$taken++;
			}
		});

		$after = $this->place($job);

		self::assertSame(1, $taken);
		self::assertSame(['0.pdf' => self::BYTES], self::files($inbox));
		self::assertSame([Status::Published, $inbox->get('0.pdf')->getId()], [$after->getStatusEnum(), $after->getOutputFileId()]);
		self::assertSame(['copy_created'], $this->announced);
	}

	/**
	 * From 8 MiB on php://temp is a file, and PHP may copy it without reading.
	 * The guard sees its own write all the same.
	 */
	#[DataProvider('largeCuts')]
	public function testALargeCopyIsNoticedAsTheSmallOne(int $bytes): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->body = str_pad(self::BYTES, 9 * 1024 * 1024, "synthetic\n");
		$job->setOutputSha256(hash('sha256', $this->body));
		$job->setOutputSize(strlen($this->body));
		$this->jobs->update($job);
		$this->storage->room = $bytes;

		$after = $this->place($job);

		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame($bytes === 0 ? ['Bescheid.pdf', self::COPY] : ['Bescheid.pdf'], self::names($folder));
	}

	/** @return iterable<string, array{0: int}> */
	public static function largeCuts(): iterable {
		yield 'nothing fits' => [0];
		yield 'the first bytes fit' => [20];
		yield 'most of it fits' => [8 * 1024 * 1024 + 1];
	}

	/** While the server tells of the new file it is still locked: nobody can take it away then. */
	public function testACopyCannotBeTakenAwayInTheEventOfItsCreation(): void {
		$folder = $this->newUser();
		$inbox = $folder->newFolder('Ablage');
		$job = $this->verifiedJob($this->users[0], $folder);
		$refused = null;
		$this->listenTo(NodeCreatedEvent::class, static function (NodeCreatedEvent $event) use ($inbox, &$refused): void {
			try {
				$event->getNode()->move($inbox->getPath() . '/0.pdf');
			} catch (LockedException $e) {
				$refused = $e;
			}
		});

		$after = $this->place($job);

		self::assertNotNull($refused);
		self::assertSame([Status::Published, $folder->get(self::COPY)->getId()], [$after->getStatusEnum(), $after->getOutputFileId()]);
		self::assertSame([], self::files($inbox));
	}

	/** The file of the user has the first bytes of the copy too: it is not from this call. */
	public function testAFileInTheGapStaysNextToATornOne(): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$beginning = substr(self::BYTES, 0, 20);
		$notes = $this->inTheGap($folder, $beginning, fn () => $this->storage->room = 10);

		$this->place($job);

		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => $beginning], self::files($folder));
		self::assertSame($notes->id, $folder->get(self::COPY)->getId());
	}

	/** The server said nothing to the guard during the write: the file may have been there before. */
	public function testATornFileWithoutTheWordOfTheGuardStays(): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->storage->silently = 20;
		$this->onRoot('preWrite', static function (Node $node): void {
			if ($node->getName() === self::COPY) {
				\OC_Hook::clear('OC_Filesystem');
			}
		});

		$after = $this->place($job);

		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => substr(self::BYTES, 0, 20)], self::files($folder));
		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(
			['PII Redaction: copy written without protection', 'PII Redaction: incomplete copy not deleted', 'PII Redaction: copy not written now, trying again later'],
			$this->saidOfTheCopy(),
		);
	}

	/** An upload of the user holds the name and has the first bytes there: not a file of this app. */
	public function testAnUploadUnderTheNameOfTheCopyIsNotTouched(): void {
		$folder = $this->newUser();
		$this->place($this->verifiedJob($this->users[0], $folder));
		$folder->get(self::COPY)->delete();
		$this->logged = [];
		$job = $this->verifiedJob($this->users[0], $folder);
		$beginning = substr(self::BYTES, 0, 20);
		$this->inTheGap($folder, $beginning, static fn () => $folder->get(self::COPY)->lock(ILockingProvider::LOCK_EXCLUSIVE));

		$after = $this->place($job);

		self::assertSame([Status::Verified, null], [$after->getStatusEnum(), $after->getReason()]);
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => $beginning], self::files($folder));
		self::assertSame(['PII Redaction: copy not written now, trying again later'], $this->saidOfTheCopy());
	}

	/** Somebody wrote into the torn file before the app came back to it. */
	public function testATornFileWithOtherBytesStays(): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->storage->room = 20;
		$this->listenTo(CacheEntryInsertedEvent::class, function (CacheEntryInsertedEvent $event): void {
			if ($event->getPath() === self::COPY) {
				self::assertNotFalse(file_put_contents((string)$this->storage->getLocalFile(self::COPY), self::NOTES));
			}
		});

		$after = $this->place($job);

		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::NOTES], self::files($folder));
		self::assertNotSame(Status::Published, $after->getStatusEnum());
		self::assertContains('PII Redaction: incomplete copy not deleted', $this->saidOfTheCopy());
	}

	/**
	 * Cron has no user in its session. An external storage then has no owner,
	 * and the trash bin throws and stays off until the process ends.
	 */
	public function testACopyOnAnExternalStorageGoesToTheTrashBin(): void {
		$folder = $this->newExternalFolder();
		$job = $this->verifiedJob($this->users[0], $folder);
		$this->listenTo(NodeCreatedEvent::class, function () use ($job): void {
			$this->jobService()->toStale($this->jobs->find($job->getId()));
		});

		$after = $this->place($job);

		self::assertSame(Status::Stale, $after->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($folder));
		self::assertSame(['NAS/' . self::COPY], $this->trashOf($this->users[0]));
		self::assertSame(['PII Redaction: copy of an ended job deleted'], $this->saidOfTheCopy());
	}

	// -- shares (IN-06) -------------------------------------------------------------------

	/** The copy lands next to the original of somebody else, and nobody loses a file. */
	public function testAReceivedShareGetsTheCopyAndLosesNothing(): void {
		[$owner, $folder] = $this->received(Constants::PERMISSION_ALL);
		$job = $this->verifiedJob($this->users[1], $folder);
		$notes = $this->inTheGap($folder, self::NOTES);

		$after = $this->place($job);

		self::assertSame(Status::Published, $after->getStatusEnum());
		\OC_Util::tearDownFS();
		self::assertSame(['Bescheid.pdf' => 'the original', 'Bescheid_redacted (2).pdf' => self::BYTES, self::COPY => self::NOTES], self::files($owner));
		self::assertSame($notes->id, $owner->get(self::COPY)->getId());
		self::assertSame($after->getOutputFileId(), $owner->get('Bescheid_redacted (2).pdf')->getId());
	}

	/** The app may write there and not delete: the copy stays and the log says so. */
	public function testAShareWithoutTheRightToDeleteKeepsTheCopyOfAnEndedJob(): void {
		[$owner, $folder] = $this->received(Constants::PERMISSION_ALL & ~Constants::PERMISSION_DELETE);
		$job = $this->verifiedJob($this->users[1], $folder);
		$this->listenTo(NodeCreatedEvent::class, function () use ($job): void {
			$this->jobService()->toStale($this->jobs->find($job->getId()));
		});

		$after = $this->place($job);

		self::assertSame(Status::Stale, $after->getStatusEnum());
		self::assertSame(['PII Redaction: copy of an ended job not deleted'], $this->saidOfTheCopy());
		\OC_Util::tearDownFS();
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($owner));
	}

	// -- the name of the copy (WR-06) ------------------------------------------------------

	/** "Akte (4)_redacted.pdf" would be the name of a copy of another document. */
	public function testTheNumberStandsBehindTheSuffix(): void {
		$folder = $this->newUser();
		$folder->newFile('Akte (3).pdf', 'the original');
		$folder->newFile('Akte (3)_redacted.pdf', self::NOTES);
		$folder->newFolder('Akte (3)_redacted (2).pdf');

		$after = $this->place($this->verifiedJob($this->users[0], $folder, name: 'Akte (3).pdf'));

		self::assertSame(['Akte (3).pdf', 'Akte (3)_redacted (2).pdf', 'Akte (3)_redacted (3).pdf', 'Akte (3)_redacted.pdf', 'Bescheid.pdf'], self::names($folder));
		self::assertSame([Status::Published, $folder->get('Akte (3)_redacted (3).pdf')->getId()], [$after->getStatusEnum(), $after->getOutputFileId()]);
	}

	/** Also when the name is taken at the last moment. */
	public function testTheNumberStandsBehindTheSuffixWhenTheWriteWasStopped(): void {
		$folder = $this->newUser();
		$folder->newFile('Akte (3).pdf', 'the original');
		$this->inTheGap($folder, self::NOTES, name: 'Akte (3)_redacted.pdf');

		$after = $this->place($this->verifiedJob($this->users[0], $folder, name: 'Akte (3).pdf'));

		self::assertSame(['Akte (3).pdf', 'Akte (3)_redacted (2).pdf', 'Akte (3)_redacted.pdf', 'Bescheid.pdf'], self::names($folder));
		self::assertSame($folder->get('Akte (3)_redacted (2).pdf')->getId(), $after->getOutputFileId());
		self::assertSame(self::NOTES, self::contentOf($folder, 'Akte (3)_redacted.pdf'));
	}

	/** Written to the storage, and the process died before the server knew of the file. */
	public function testACopyTheServerDoesNotKnowYetIsFoundUnderItsNumber(): void {
		$folder = $this->newUser();
		$original = $folder->newFile('Akte (3).pdf', 'the original');
		$folder->newFile('Akte (3)_redacted.pdf', self::NOTES);
		$path = $original->getStorage()->getLocalFile(dirname((string)$original->getInternalPath()) . '/Akte (3)_redacted (2).pdf');
		self::assertNotFalse(file_put_contents((string)$path, self::BYTES));

		$after = $this->place($this->crashed($this->verifiedJob($this->users[0], $folder, name: 'Akte (3).pdf')));

		self::assertSame(['Akte (3).pdf', 'Akte (3)_redacted (2).pdf', 'Akte (3)_redacted.pdf', 'Bescheid.pdf'], self::names($folder));
		self::assertSame([Status::Published, $folder->get('Akte (3)_redacted (2).pdf')->getId()], [$after->getStatusEnum(), $after->getOutputFileId()]);
	}

	/** The background job as cron starts it, after the server took it off the list. */
	private function place(Job $job): Job {
		\OC_Util::tearDownFS();
		$publish = new PublishJob(Server::get(ITimeFactory::class), $this->publisher(), $this->jobs, $this->jobService(), $this->logger(), Server::get(IUserSession::class), Server::get(IUserManager::class));
		$publish->setArgument(['jobId' => $job->getId()]);
		$publish->start(Server::get(IJobList::class));
		self::assertNull(Server::get(IUserSession::class)->getUser());
		// The server does so at the end of every process: a write that threw
		// leaves its file locked until then.
		Server::get(ILockingProvider::class)->releaseAll();
		foreach ($this->logged as [$message, $context]) {
			self::assertStringNotContainsString('secret', $message . json_encode($context));
			self::assertStringNotContainsString('Bescheid', $message . json_encode($context));
		}
		return $this->jobs->find($job->getId());
	}

	private function away(bool $away): void {
		$this->storage->away = $away;
		\OC_Util::tearDownFS();
	}

	/** The user may store $bytes more. */
	private function quota(Folder $folder, int $bytes): void {
		\OC_Util::tearDownFS();
		$used = Server::get(IRootFolder::class)->getUserFolder($this->users[0])->getSize();
		Server::get(IUserManager::class)->get($this->users[0])?->setQuota(($used + $bytes) . ' B');
		\OC_Util::tearDownFS();
		self::assertSame($bytes, Server::get(IRootFolder::class)->getUserFolder($this->users[0])->getFreeSpace());
	}

	/**
	 * A folder of the first user, received by the second.
	 *
	 * @return array{0: Folder, 1: Folder, 2: IShare} as the owner and the receiver see it
	 */
	private function received(int $permissions): array {
		$owner = $this->newUser();
		$receiver = 'pii-copy-' . bin2hex(random_bytes(4));
		self::assertNotFalse(Server::get(IUserManager::class)->createUser($receiver, bin2hex(random_bytes(16))));
		$this->users[] = $receiver;
		$shares = Server::get(IShareManager::class);
		$share = $shares->createShare($shares->newShare()
			->setNode($owner)
			->setShareType(IShare::TYPE_USER)
			->setSharedBy($this->users[0])
			->setSharedWith($receiver)
			->setPermissions($permissions));
		\OC_Util::tearDownFS();
		$folder = Server::get(IRootFolder::class)->getUserFolder($receiver)->get('Akten');
		self::assertInstanceOf(Folder::class, $folder);
		return [$owner, $folder, $share];
	}

	/** @return list<string> */
	private static function names(Folder $folder): array {
		$names = array_map(static fn (Node $node): string => $node->getName(), $folder->getDirectoryListing());
		sort($names);
		return $names;
	}

	private static function contentOf(Folder $folder, string $name): string {
		$file = $folder->get($name);
		self::assertInstanceOf(File::class, $file);
		return $file->getContent();
	}

	/** Once, right before the copy is written, a file of the user gets its name. */
	private function inTheGap(Folder $folder, string $bytes, ?\Closure $then = null, string $name = self::COPY): \stdClass {
		$id = new \stdClass();
		$busy = false;
		$this->onRoot('preWrite', static function (Node $node) use ($folder, $bytes, $then, $name, &$busy, $id): void {
			if ($busy || $node->getName() !== $name) {
				return;
			}
			$busy = true;
			$id->id = $folder->newFile($name, $bytes)->getId();
			if ($then !== null) {
				$then();
			}
		});
		return $id;
	}

	private function onRoot(string $signal, \Closure $listener): void {
		$this->rootListeners[] = [$signal, $listener];
		Server::get(IRootFolder::class)->listen('\OC\Files', $signal, $listener);
	}
}

/** php://temp on a full disk. */
final class FullTemporaryStream {
	public static int $opened = 0;
	/** @var resource|null */
	public $context;

	public function stream_open(string $path): bool {
		self::$opened++;
		return true;
	}

	public function stream_write(string $data): int {
		return 0;
	}

	public function stream_read(int $count): string {
		return '';
	}

	public function stream_eof(): bool {
		return true;
	}

	/** @return array<string, int> */
	public function stream_stat(): array {
		return [];
	}
}
