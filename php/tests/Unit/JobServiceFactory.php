<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Db\JobHintMapper;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\ExAppService;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use OCA\PiiRedaction\Service\OverwriteGuard;
use OCA\PiiRedaction\Service\ReaderContext;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\Files\Cache\ICacheEntry;
use OCP\Files\Cache\IFileAccess;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\IRootFolder;
use OCP\Files\Storage\IStorage;
use OCP\Http\Client\IResponse;
use OCP\IDBConnection;
use OCP\IUser;
use OCP\IUserManager;
use OCP\IUserSession;
use OCP\L10N\IFactory as IL10NFactory;
use OCP\Notification\IManager;
use OCP\Notification\INotification;
use OCP\Server;
use Psr\Log\LoggerInterface;

/**
 * Builds a JobService against the real database of the test instance (like
 * QueueMapperTest) with the edges doubled: the file tree, the state of the
 * backend, the user language and the notification manager.
 *
 * The file tree knows one file, id 42, owned by alice. Its etag, mime type,
 * readability and the share download switch are fields the tests change.
 * Every notification that is sent or removed lands in $sent and $dismissed;
 * $shown is what the user still sees afterwards: like the notifications app,
 * a sent one adds an entry, and removing a job takes all its entries of that
 * user. $rival is a second process that wants the job after the sender
 * dismissed and before its entry is stored. It gets in there only while no
 * transaction holds the job; otherwise it waits for letTheRivalGoOn().
 */
trait JobServiceFactory {
	private IDBConnection $db;
	private int $clock = 1_800_000_000;
	/** Runs once at the next look at the clock: another process is faster. */
	private ?\Closure $meanwhile = null;
	private JobMapper $mapper;
	private JobEventMapper $events;
	private JobHintMapper $hints;
	private JobService $service;
	private NotificationSender $sender;
	private FileAccess $access;

	/** @var array<int, array{0: int, 1: string}> the file cache: storage and path of an id */
	private array $cached = [];
	private ?\Throwable $cacheFails = null;
	/** How often the file cache was asked. */
	private int $cacheReads = 0;
	/** @var list<bool> whether a transaction was open at each question */
	private array $cacheReadInTransaction = [];
	/** The question to the file cache that fails, counted from 1; 0 is none. */
	private int $cacheFailsAt = 0;
	/** The question that finds none of its files, counted the same way. */
	private int $cacheMissesAt = 0;

	private bool $backendReady = true;
	private string $etag = 'etag-1';
	private string $mime = 'application/pdf';
	private bool $readable = true;
	private bool $downloadAllowed = true;
	/** The E2E flag of the folder of file 42 (JOB-05). */
	private bool $parentEncrypted = false;
	/** The encrypted flag of file 42 itself: server side encryption. */
	private bool $fileEncrypted = false;
	/** @var array<string, string> */
	private array $languages = ['alice' => 'en'];
	/** What fopen() of file 42 returns: a stream the test made, or false. */
	private mixed $content = false;
	/** @var list<string> the modes fopen() of file 42 was called with */
	private array $openedAs = [];
	/** What ExAppService::page() returns: PNG bytes or null. */
	private ?string $pagePng = null;
	/** @var list<array{0: int, 1: int, 2: string}> the page calls (job, page, uid) */
	private array $pageCalls = [];
	private ExAppService $exApp;
	/** What ExAppService::output() returns. */
	private ?IResponse $outputResponse = null;
	/** Runs once while the copy is fetched: its background job is at work. */
	private ?\Closure $fetching = null;
	/** The folder of file 42: writable, names already taken, files created. */
	private bool $folderWritable = true;
	/** @var list<string> */
	private array $takenNames = [];
	/** @var list<array{name: string, bytes: string}> */
	private array $created = [];
	private ?\Throwable $newFileFails = null;
	/** Whether the server tells its hooks of a read, and of a write. */
	private bool $readHeard = true;
	private bool $writeHeard = true;

	/** @var list<array{user: string, object: string, subject: string}> */
	private array $sent = [];
	/** @var list<string> */
	private array $dismissed = [];
	/** @var list<array{user: string, object: string, subject: string}> */
	private array $shown = [];
	private ?\Closure $rival = null;
	private ?\Throwable $notifyFails = null;
	/** @var list<bool> whether a transaction was open at each push flush */
	private array $flushedInTransaction = [];

	private function setUpJobService(): void {
		$this->db = Server::get(IDBConnection::class);
		$this->cleanTables();

		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturnCallback(function (): int {
			$meanwhile = $this->meanwhile;
			$this->meanwhile = null;
			if ($meanwhile !== null) {
				$meanwhile();
			}
			return $this->clock;
		});
		$time->method('getDateTime')->willReturnCallback(fn (): \DateTime => new \DateTime('@' . $this->clock));
		$this->mapper = new JobMapper($this->db, $time);
		$this->events = new JobEventMapper($this->db, $time);
		$this->hints = new JobHintMapper($this->db, $this->createMock(LoggerInterface::class));

		$this->access = new FileAccess(
			$this->rootFolder(),
			new ReaderContext($this->createMock(IUserSession::class), $this->createMock(IUserManager::class)),
			$this->createMock(LoggerInterface::class),
			$this->fileCache(),
			$this->db,
		);

		$exApp = $this->createMock(ExAppService::class);
		$exApp->method('startAllowed')->willReturnCallback(fn (): bool => $this->backendReady);
		$exApp->method('page')->willReturnCallback(function (int $jobId, int $n, string $uid): ?string {
			$this->pageCalls[] = [$jobId, $n, $uid];
			return $this->pagePng;
		});
		$exApp->method('output')->willReturnCallback(function (int $jobId, string $uid): ?IResponse {
			$fetching = $this->fetching;
			$this->fetching = null;
			if ($fetching !== null) {
				$fetching();
			}
			return $this->outputResponse;
		});
		$this->exApp = $exApp;

		$users = $this->createMock(IUserManager::class);
		$users->method('get')->willReturnCallback(function (string $uid): IUser {
			$user = $this->createMock(IUser::class);
			$user->method('getUID')->willReturn($uid);
			return $user;
		});
		$l10n = $this->createMock(IL10NFactory::class);
		$l10n->method('getUserLanguage')->willReturnCallback(
			fn (?IUser $user = null): string => $this->languages[$user?->getUID() ?? ''] ?? 'en',
		);

		$this->sender = new NotificationSender($this->notificationManager(), $this->mapper, $this->db, $time, $this->createMock(LoggerInterface::class));

		$this->service = new JobService(
			$this->mapper,
			$this->events,
			$this->hints,
			$this->access,
			$exApp,
			$this->sender,
			$this->db,
			$time,
			$l10n,
			$users,
			$this->createMock(LoggerInterface::class),
		);
	}

	private function cleanTables(): void {
		foreach (['pii_jobs', 'pii_job_events', 'pii_job_hints', 'pii_slot'] as $table) {
			self::assertTrue(
				$this->db->tableExists($table),
				"table {$table} is missing: php.yml has to enable the app before the suite",
			);
			$this->db->getQueryBuilder()->delete($table)->executeStatement();
		}
	}

	private function fileCache(): IFileAccess {
		$cache = $this->createMock(IFileAccess::class);
		$cache->method('getByFileIds')->willReturnCallback(function (array $ids): array {
			$this->cacheReads++;
			$this->cacheReadInTransaction[] = $this->db->inTransaction();
			if ($this->cacheFails !== null) {
				throw $this->cacheFails;
			}
			if ($this->cacheReads === $this->cacheMissesAt) {
				return [];
			}
			if ($this->cacheReads === $this->cacheFailsAt) {
				throw new \RuntimeException('the file cache is gone');
			}
			self::assertLessThanOrEqual(1000, count($ids), 'Oracle and SQLite take no longer list');
			return array_map(function (array $known): ICacheEntry {
				$entry = $this->createMock(ICacheEntry::class);
				$entry->method('getStorageId')->willReturn($known[0]);
				$entry->method('getPath')->willReturn($known[1]);
				return $entry;
			}, array_intersect_key($this->cached, array_flip($ids)));
		});
		return $cache;
	}

	private function rootFolder(): IRootFolder {
		$root = $this->createMock(IRootFolder::class);
		$root->method('getUserFolder')->willReturnCallback(function (string $uid): Folder {
			$folder = $this->createMock(Folder::class);
			$folder->method('getFirstNodeById')->willReturnCallback(
				fn (int $id): ?File => ($uid === 'alice' && $id === 42) ? $this->file() : null,
			);
			return $folder;
		});
		return $root;
	}

	private function file(): File {
		$file = $this->createMock(File::class);
		$file->method('isReadable')->willReturnCallback(fn (): bool => $this->readable);
		$file->method('getEtag')->willReturnCallback(fn (): string => $this->etag);
		$file->method('getMimetype')->willReturnCallback(fn (): string => $this->mime);
		$file->method('getName')->willReturn('Bescheid.pdf');
		$file->method('isEncrypted')->willReturnCallback(fn (): bool => $this->fileEncrypted);
		$file->method('getId')->willReturn(42);
		$file->method('getParent')->willReturnCallback(fn (): Folder => $this->parentFolder());
		$file->method('getPath')->willReturn('/alice/files/Akten/Bescheid.pdf');
		$file->method('fopen')->willReturnCallback(function (string $mode): mixed {
			$this->openedAs[] = $mode;
			if ($this->readHeard) {
				OverwriteGuard::onRead(['path' => '/Akten/Bescheid.pdf']);
			}
			return $this->content;
		});

		if ($this->downloadAllowed) {
			$storage = $this->createMock(IStorage::class);
			$storage->method('instanceOfStorage')->willReturn(false);
		} else {
			$share = $this->createMock(\OCP\Share\IShare::class);
			$share->method('getHideDownload')->willReturn(true);
			$storage = $this->createMock(\OCP\Files\Storage\ISharedStorage::class);
			$storage->method('instanceOfStorage')->willReturn(true);
			$storage->method('getShare')->willReturn($share);
		}
		$file->method('getStorage')->willReturn($storage);
		return $file;
	}

	/**
	 * The folder of file 42. getNonExistingName answers like the server: a
	 * taken name gets " (2)" before the extension.
	 */
	private function parentFolder(): Folder {
		$folder = $this->createMock(Folder::class);
		$folder->method('getPath')->willReturn('/alice/files/Akten');
		$folder->method('isEncrypted')->willReturnCallback(fn (): bool => $this->parentEncrypted);
		$home = $this->createMock(Folder::class);
		$home->method('getPath')->willReturn('/alice/files');
		$folder->method('getParent')->willReturn($home);
		$folder->method('isCreatable')->willReturnCallback(fn (): bool => $this->folderWritable);
		$folder->method('getNonExistingName')->willReturnCallback(function (string $name): string {
			if (!in_array($name, $this->takenNames, true)) {
				return $name;
			}
			$dot = strrpos($name, '.');
			return $dot === false ? $name . ' (2)' : substr($name, 0, $dot) . ' (2)' . substr($name, $dot);
		});
		$folder->method('nodeExists')->willReturnCallback(fn (string $name): bool => in_array($name, $this->takenNames, true));
		$folder->method('get')->willThrowException(new \OCP\Files\NotFoundException());
		// Said here because the interface of Nextcloud 33 names no return type:
		// the double would answer null, which no folder of the server does.
		$folder->method('getDirectoryListing')->willReturn([]);
		$folder->method('newFile')->willReturnCallback(function (string $name, mixed $content = null): File {
			if ($this->newFileFails !== null) {
				throw $this->newFileFails;
			}
			$run = true;
			if ($this->writeHeard) {
				OverwriteGuard::onCreate(['path' => '/Akten/' . $name, 'run' => &$run]);
				OverwriteGuard::onWrite(['path' => '/Akten/' . $name, 'run' => &$run]);
			}
			self::assertTrue($run, 'a new file was stopped');
			$this->created[] = ['name' => $name, 'bytes' => is_resource($content) ? (string)stream_get_contents($content) : (string)$content];
			if (is_resource($content)) {
				// The real server closes the stream it was handed
				// (View::file_put_contents), so the fake does too.
				fclose($content);
			}
			$copy = $this->createMock(File::class);
			$copy->method('getId')->willReturn(99);
			$copy->method('getSize')->willReturn(strlen($this->created[array_key_last($this->created)]['bytes']));
			return $copy;
		});
		return $folder;
	}

	private function notificationManager(): IManager {
		$manager = $this->createMock(IManager::class);
		$manager->method('createNotification')->willReturnCallback(fn (): INotification => $this->notification());
		$manager->method('notify')->willReturnCallback(function (INotification $notification): void {
			if (!$this->db->inTransaction()) {
				$this->letTheRivalGoOn();
			}
			if ($this->notifyFails !== null) {
				throw $this->notifyFails;
			}
			$entry = [
				'user' => $notification->getUser(),
				'object' => $notification->getObjectType() . ':' . $notification->getObjectId(),
				'subject' => $notification->getSubject(),
			];
			$this->sent[] = $entry;
			$this->shown[] = $entry;
		});
		$manager->method('defer')->willReturn(true);
		$manager->method('flush')->willReturnCallback(function (): void {
			$this->flushedInTransaction[] = $this->db->inTransaction();
		});
		$manager->method('markProcessed')->willReturnCallback(function (INotification $notification): void {
			$user = $notification->getUser();
			$object = $notification->getObjectType() . ':' . $notification->getObjectId();
			$this->dismissed[] = $object;
			$this->shown = array_values(array_filter(
				$this->shown,
				static fn (array $entry): bool => $entry['user'] !== $user || $entry['object'] !== $object,
			));
		});
		return $manager;
	}

	private function letTheRivalGoOn(): void {
		$rival = $this->rival;
		$this->rival = null;
		if ($rival !== null) {
			$rival();
		}
	}

	/**
	 * A notification double that remembers what the sender set on it.
	 */
	private function notification(): INotification {
		$fields = new \ArrayObject(['app' => '', 'user' => '', 'type' => '', 'id' => '', 'subject' => '', 'params' => []]);
		$notification = $this->createMock(INotification::class);
		$notification->method('setApp')->willReturnCallback(function (string $app) use ($fields, &$notification): INotification {
			$fields['app'] = $app;
			return $notification;
		});
		$notification->method('setUser')->willReturnCallback(function (string $user) use ($fields, &$notification): INotification {
			$fields['user'] = $user;
			return $notification;
		});
		$notification->method('setObject')->willReturnCallback(function (string $type, string $id) use ($fields, &$notification): INotification {
			$fields['type'] = $type;
			$fields['id'] = $id;
			return $notification;
		});
		$notification->method('setSubject')->willReturnCallback(function (string $subject, array $params = []) use ($fields, &$notification): INotification {
			$fields['subject'] = $subject;
			$fields['params'] = $params;
			return $notification;
		});
		$notification->method('setDateTime')->willReturnCallback(fn (\DateTime $at): INotification => $notification);
		$notification->method('getApp')->willReturnCallback(fn (): string => $fields['app']);
		$notification->method('getUser')->willReturnCallback(fn (): string => $fields['user']);
		$notification->method('getObjectType')->willReturnCallback(fn (): string => $fields['type']);
		$notification->method('getObjectId')->willReturnCallback(fn (): string => $fields['id']);
		$notification->method('getSubject')->willReturnCallback(function () use ($fields): string {
			// The subject never carries parameters: a name could hide there.
			self::assertSame([], $fields['params']);
			return $fields['subject'];
		});
		return $notification;
	}

	/** Alice cannot read the file any more, and her job ended with that. */
	private function outOfReach(Job $job): Job {
		$this->readable = false;
		return $this->put($job, Status::Failed, Reason::NotReadable);
	}

	private function put(Job $job, Status $status, ?Reason $reason): Job {
		$job->setStatus($status->value);
		$job->setReason($reason?->value);
		$this->mapper->update($job);
		return $this->mapper->find($job->getId());
	}

	/** @return iterable<array{0: Status, 1: ?Reason}> every end and every state but the one of outOfReach() */
	private static function statesOutOfReach(): iterable {
		foreach (Status::cases() as $status) {
			foreach ([null, ...Reason::cases()] as $reason) {
				if ([$status, $reason] !== [Status::Failed, Reason::NotReadable]) {
					yield [$status, $reason];
				}
			}
		}
	}

	/** @return list<string> */
	private function subjects(): array {
		return array_map(static fn (array $sent): string => $sent['subject'], $this->sent);
	}

	/** @return list<string> the subjects the user still sees for this job */
	private function shownFor(int $jobId): array {
		$own = array_filter($this->shown, static fn (array $entry): bool => $entry['object'] === 'job:' . $jobId);
		return array_values(array_map(static fn (array $entry): string => $entry['subject'], $own));
	}

	/** @return list<string> */
	private function actions(int $jobId): array {
		return array_map(static fn ($event): string => $event->getAction(), $this->events->findForJob($jobId));
	}
}
