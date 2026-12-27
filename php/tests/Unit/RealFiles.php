<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OC\Files\Node\HookConnector;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Db\JobHintMapper;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\ExAppService;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use OCA\PiiRedaction\Service\OverwriteGuard;
use OCA\PiiRedaction\Service\PublishService;
use OCA\PiiRedaction\Service\ReaderContext;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\EventDispatcher\IEventDispatcher;
use OCP\Files\Config\IMountProviderCollection;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\IRootFolder;
use OCP\Http\Client\IResponse;
use OCP\IDBConnection;
use OCP\IUserManager;
use OCP\L10N\IFactory as IL10NFactory;
use OCP\Notification\IManager;
use OCP\Notification\INotification;
use OCP\Server;
use Psr\Log\LoggerInterface;

/**
 * Places copies next to real files of real users: the server decides about
 * ids, etags, names, hooks and the trash bin, and the listener of this app
 * hears every event. Only the container, the clock and the notifications are
 * doubled.
 */
trait RealFiles {
	private const BYTES = '%PDF-1.7 the copy without any original content';
	private const COPY = 'Bescheid_redacted.pdf';

	private IDBConnection $db;
	private JobMapper $jobs;
	/** What the user does after the job was found ended. */
	private ?\Closure $afterwards = null;
	private ?\Throwable $clockFails = null;
	private ?\Throwable $notifyFails = null;
	/** @var list<array{0: string, 1: array<string, mixed>}> */
	private array $logged = [];
	/** @var list<array{0: string, 1: \Closure}> */
	private array $listeners = [];
	/** @var list<string> */
	private array $users = [];
	private ShakyStorage $storage;
	/** @var string|resource what the container sends */
	private mixed $body = self::BYTES;
	/** @var list<string> the subjects of the notifications */
	private array $announced = [];

	private function setUpRealFiles(): void {
		$this->db = Server::get(IDBConnection::class);
		$this->cleanTables();
		$this->jobs = Server::get(JobMapper::class);
		// One user per process, as cron does it after every job: file events
		// and the trash bin know only the first user that was set up.
		\OC_Util::tearDownFS();
		// The bootstrap of the server cut the hooks that every file event of a
		// running server comes from.
		Server::get(HookConnector::class)->viewToNode();
	}

	private function tearDownRealFiles(): void {
		foreach ($this->listeners as [$event, $listener]) {
			Server::get(IEventDispatcher::class)->removeListener($event, $listener);
		}
		foreach ($this->users as $uid) {
			Server::get(IUserManager::class)->get($uid)?->delete();
		}
		$this->cleanTables();
	}

	/** The folder of a new user, with the original in it. */
	private function newUser(): Folder {
		$uid = 'pii-copy-' . bin2hex(random_bytes(4));
		self::assertNotFalse(Server::get(IUserManager::class)->createUser($uid, bin2hex(random_bytes(16))));
		$this->users[] = $uid;
		$folder = Server::get(IRootFolder::class)->getUserFolder($uid)->newFolder('Akten');
		$folder->newFile('Bescheid.pdf', 'the original');
		return $folder;
	}

	/** The external storage of a new user, with the original in it. */
	private function newExternalFolder(): Folder {
		$uid = 'pii-copy-' . bin2hex(random_bytes(4));
		$this->storage = new ShakyStorage(['uid' => $uid]);
		// The server finds a file by its id only below a mount whose root it knows.
		$this->storage->getScanner()->scan('');
		Server::get(IMountProviderCollection::class)->registerProvider($this->storage);
		self::assertNotFalse(Server::get(IUserManager::class)->createUser($uid, bin2hex(random_bytes(16))));
		$this->users[] = $uid;
		$folder = Server::get(IRootFolder::class)->getUserFolder($uid)->get('NAS');
		self::assertInstanceOf(Folder::class, $folder);
		$folder->newFile('Bescheid.pdf', 'the original');
		return $folder;
	}

	/** A verified job of the user on the original in this folder. */
	private function verifiedJob(string $uid, Folder $folder, Lang $lang = Lang::En, string $name = 'Bescheid.pdf'): Job {
		$original = $folder->get($name);
		return $this->store($this->jobs->enqueue($original->getId(), $uid, $original->getEtag(), Mode::Redact, $lang), Status::Verified, 0);
	}

	/** The process died before it could store the published job, and CleanupJob queued it again. */
	private function crashed(Job $job): Job {
		return $this->store($this->jobs->find($job->getId()), Status::Verified, $job->getAttempts() + 1);
	}

	private function store(Job $job, Status $status, int $attempts): Job {
		$job->setStatus($status->value);
		$job->setTask(null);
		$job->setAttempts($attempts);
		$job->setOutputFileId(null);
		$job->setOutputSha256(hash('sha256', self::BYTES));
		$job->setOutputSize(strlen(self::BYTES));
		$this->jobs->update($job);
		return $this->jobs->find($job->getId());
	}

	private function publisher(?OverwriteGuard $guard = null): PublishService {
		$response = $this->createMock(IResponse::class);
		$response->method('getBody')->willReturnCallback(fn (): mixed => $this->body);
		$exApp = $this->createMock(ExAppService::class);
		$exApp->method('output')->willReturn($response);
		return new PublishService(
			$this->jobService(),
			$exApp,
			Server::get(FileAccess::class),
			Server::get(ReaderContext::class),
			$guard ?? Server::get(OverwriteGuard::class),
			Server::get(ITimeFactory::class),
			$this->logger(),
		);
	}

	private function jobService(): JobService {
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturnCallback(fn (): int => $this->clockFails === null ? time() : throw $this->clockFails);
		$manager = $this->createMock(IManager::class);
		$manager->method('defer')->willReturnCallback(fn (): bool => $this->notifyFails === null ? true : throw $this->notifyFails);
		$notification = $this->createMock(INotification::class);
		foreach (['setApp', 'setUser', 'setObject', 'setDateTime'] as $setter) {
			$notification->method($setter)->willReturnSelf();
		}
		$subject = '';
		$notification->method('setSubject')->willReturnCallback(static function (string $set) use (&$subject, $notification): INotification {
			$subject = $set;
			return $notification;
		});
		$manager->method('createNotification')->willReturn($notification);
		$manager->method('notify')->willReturnCallback(function () use (&$subject): void {
			$this->announced[] = $subject;
		});
		return new JobService(
			$this->jobs,
			Server::get(JobEventMapper::class),
			Server::get(JobHintMapper::class),
			Server::get(FileAccess::class),
			$this->createMock(ExAppService::class),
			new NotificationSender($manager, $this->jobs, $this->db, Server::get(ITimeFactory::class), $this->logger()),
			$this->db,
			$time,
			Server::get(IL10NFactory::class),
			Server::get(IUserManager::class),
			$this->logger(),
		);
	}

	private function logger(): LoggerInterface {
		$logger = $this->createMock(LoggerInterface::class);
		foreach (['debug', 'info', 'warning', 'error'] as $level) {
			$logger->method($level)->willReturnCallback(function (string $message, array $context = []): void {
				$this->logged[] = [$message, $context];
				if (str_contains($message, 'transition came too late')) {
					$this->turn($this->afterwards);
				}
			});
		}
		return $logger;
	}

	/** @return list<string> what the log says of the copy, without the ended job */
	private function saidOfTheCopy(): array {
		return array_values(array_filter(array_column($this->logged, 0), static fn (string $line): bool => str_contains($line, 'copy')));
	}

	private function turn(?\Closure &$once): void {
		$work = $once;
		$once = null;
		if ($work !== null) {
			$work();
		}
	}

	private function listenTo(string $event, \Closure $listener): void {
		$this->listeners[] = [$event, $listener];
		Server::get(IEventDispatcher::class)->addListener($event, $listener);
	}

	/** @return array<string, string> the files of the folder and their bytes, by name */
	private static function files(Folder $folder): array {
		$files = [];
		foreach ($folder->getDirectoryListing() as $node) {
			self::assertInstanceOf(File::class, $node);
			$files[$node->getName()] = $node->getContent();
		}
		ksort($files);
		return $files;
	}

	/** @return list<string> what the trash bin of the user shows */
	private function trashOf(string $uid): array {
		$user = Server::get(IUserManager::class)->get($uid);
		self::assertNotNull($user);
		return array_map(
			static fn ($item): string => $item->getOriginalLocation(),
			array_values(Server::get(\OCA\Files_Trashbin\Trash\ITrashManager::class)->listTrashRoot($user)),
		);
	}

	private function cleanTables(): void {
		foreach (['pii_jobs', 'pii_job_events', 'pii_job_hints', 'pii_slot'] as $table) {
			$this->db->getQueryBuilder()->delete($table)->executeStatement();
		}
	}
}
