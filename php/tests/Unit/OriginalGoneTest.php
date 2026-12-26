<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OC\Files\Node\HookConnector;
use OC\Files\View;
use OCA\DAV\Connector\Sabre\Directory;
use OCA\DAV\Connector\Sabre\Exception\FileLocked;
use OCA\Files_Trashbin\Trash\ITrashManager;
use OCA\PiiRedaction\BackgroundJob\CleanupJob;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Db\JobHintMapper;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Listener\FileLifecycleListener;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Recheck;
use OCA\PiiRedaction\Model\Stage;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\ExAppService;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use OCP\App\IAppManager;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\IJobList;
use OCP\Constants;
use OCP\EventDispatcher\IEventDispatcher;
use OCP\Exceptions\AbortedEventException;
use OCP\Files\Events\Node\BeforeNodeDeletedEvent;
use OCP\Files\Events\Node\NodeDeletedEvent;
use OCP\Files\Events\Node\NodeWrittenEvent;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\IRootFolder;
use OCP\Files\ISetupManager;
use OCP\Files\Node;
use OCP\Files\NotPermittedException;
use OCP\IDBConnection;
use OCP\IUserManager;
use OCP\IUserSession;
use OCP\L10N\IFactory as IL10NFactory;
use OCP\Lock\LockedException;
use OCP\Notification\IManager as INotificationManager;
use OCP\Notification\INotification;
use OCP\Server;
use OCP\Share\IManager as IShareManager;
use OCP\Share\IShare;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * What the server sends when an original goes away, and what becomes of its
 * jobs (04-40, WR-03): real files, shares and trash bins of real users, and
 * the listener of this app registered as on a running server. Nothing here
 * skips: without the trash bin or the sharing app the test says nothing.
 */
#[CoversClass(FileLifecycleListener::class)]
#[CoversClass(FileAccess::class)]
final class OriginalGoneTest extends TestCase {
	private const FILES = ['Akten/Bescheid.pdf', 'Akten/2026/Antrag.pdf', 'Akten/2026/Klage.pdf'];

	private IDBConnection $db;
	private JobMapper $jobs;
	private string $alice;
	private string $bob;
	/** @var list<string> every deletion the server announced: kind and path below the files of the user */
	private array $announced = [];
	/** @var list<string> the path of every deletion the server reported as done */
	private array $done = [];
	/** @var list<array{0: string, 1: \Closure}> */
	private array $listeners = [];
	/** @var list<array{0: string, 1: array<string, mixed>}> */
	private array $logged = [];

	protected function setUp(): void {
		parent::setUp();
		$apps = Server::get(IAppManager::class);
		foreach (['files_trashbin', 'files_sharing', 'dav'] as $app) {
			self::assertTrue($apps->isEnabledForAnyone($app), "the app {$app} has to be enabled for this test");
		}
		$this->db = Server::get(IDBConnection::class);
		$this->cleanTables();
		$this->jobs = Server::get(JobMapper::class);
		// The bootstrap of the server cut the hooks that every file event of a
		// running server comes from.
		Server::get(HookConnector::class)->viewToNode();
		$this->alice = 'pii-gone-a-' . bin2hex(random_bytes(4));
		$this->bob = 'pii-gone-b-' . bin2hex(random_bytes(4));
		foreach ([$this->alice, $this->bob] as $uid) {
			self::assertNotFalse(Server::get(IUserManager::class)->createUser($uid, bin2hex(random_bytes(16))));
		}
		$this->listen(BeforeNodeDeletedEvent::class, function (BeforeNodeDeletedEvent $event): void {
			$node = $event->getNode();
			$this->announced[] = ($node instanceof Folder ? 'folder ' : 'file ') . self::below($node);
		});
		$this->listen(NodeDeletedEvent::class, function (NodeDeletedEvent $event): void {
			$this->done[] = self::below($event->getNode());
		});
	}

	protected function tearDown(): void {
		foreach ($this->listeners as [$event, $listener]) {
			Server::get(IEventDispatcher::class)->removeListener($event, $listener);
		}
		Server::get(IAppManager::class)->enableApp('files_trashbin');
		foreach ([$this->alice, $this->bob] as $uid) {
			Server::get(IUserManager::class)->get($uid)?->delete();
		}
		Server::get(IUserSession::class)->setUser(null);
		self::forgetTheFiles();
		$this->cleanTables();
		parent::tearDown();
	}

	// -- what the server sends -------------------------------------------------

	/** @return iterable<string, array{0: bool, 1: bool}> */
	public static function waysToDelete(): iterable {
		yield 'in the browser, with the trash bin' => [true, true];
		yield 'in the browser, without the trash bin' => [true, false];
		yield 'by an app, with the trash bin' => [false, true];
		yield 'by an app, without the trash bin' => [false, false];
	}

	/** One event for the folder, none for the files in it. */
	#[DataProvider('waysToDelete')]
	public function testADeletedFolderIsAnnouncedOnceAndEndsEveryJobBelowIt(bool $browser, bool $trash): void {
		$files = $this->akten();
		[$confirm, $queued, $review] = [
			$this->job($files[0], $this->alice, Status::Confirm),
			$this->job($files[1], $this->alice, Status::Queued),
			$this->job($files[2], $this->alice, Status::Review),
		];
		if (!$trash) {
			Server::get(IAppManager::class)->disableApp('files_trashbin');
		}

		if ($browser) {
			$this->deleteInTheBrowser('Akten');
		} else {
			$this->files($this->alice)->get('Akten')->delete();
		}

		self::assertSame([['folder Akten'], ['Akten']], [$this->announced, $this->done]);
		self::assertFalse($this->files($this->alice)->nodeExists('Akten'));
		self::assertSame($trash ? 1 : 0, $this->inTheTrash($this->alice));
		foreach ([$confirm, $queued, $review] as $id) {
			$this->assertEndedAsDeleted($id);
		}
	}

	/** @return iterable<string, array{0: bool}> */
	public static function trashBin(): iterable {
		yield 'with the trash bin' => [true];
		yield 'without the trash bin' => [false];
	}

	#[DataProvider('trashBin')]
	public function testADeletedFileIsAnnouncedOnceAndEndsItsJob(bool $trash): void {
		$files = $this->akten();
		if (!$trash) {
			Server::get(IAppManager::class)->disableApp('files_trashbin');
		}
		$job = $this->job($files[0], $this->alice, Status::Review);
		$other = $this->job($files[1], $this->alice, Status::Review);

		$this->files($this->alice)->get('Akten/Bescheid.pdf')->delete();

		self::assertSame([['file Akten/Bescheid.pdf'], ['Akten/Bescheid.pdf']], [$this->announced, $this->done]);
		$this->assertEndedAsDeleted($job);
		self::assertSame(Status::Review, $this->statusOf($other));
	}

	/** Only jobs that already ended are left by then. */
	public function testAnEmptiedTrashBinIsNotAnnounced(): void {
		$files = $this->akten();
		$job = $this->job($files[0], $this->alice, Status::Review);
		$this->files($this->alice)->get('Akten')->delete();
		$row = $this->row($job);
		$this->announced = $this->done = [];

		$user = Server::get(IUserManager::class)->get($this->alice);
		self::assertNotNull($user);
		$manager = Server::get(ITrashManager::class);
		foreach ($manager->listTrashRoot($user) as $item) {
			$manager->removeItem($item);
		}

		self::assertSame(0, $this->inTheTrash($this->alice));
		self::assertSame([[], []], [$this->announced, $this->done]);
		self::assertSame($row, $this->row($job));
	}

	/** @return iterable<string, array{0: string}> */
	public static function newPlaces(): iterable {
		yield 'renamed' => ['Fertig'];
		yield 'moved' => ['Ablage/Akten'];
	}

	/** The file is still the one the job was started on. */
	#[DataProvider('newPlaces')]
	public function testAFolderAtANewPlaceKeepsItsJobs(string $place): void {
		$files = $this->akten();
		$home = $this->files($this->alice);
		$home->newFolder('Ablage');
		$etag = $files[1]->getEtag();
		$job = $this->job($files[1], $this->alice, Status::Review);

		$home->get('Akten')->move($home->getPath() . '/' . $place);

		$moved = $this->files($this->alice)->get($place . '/2026/Antrag.pdf');
		self::assertSame([$files[1]->getId(), $etag], [$moved->getId(), $moved->getEtag()]);
		self::assertSame([[], []], [$this->announced, $this->done]);
		self::assertSame(Status::Review, $this->statusOf($job));
		self::assertSame(Recheck::Ok, Server::get(FileAccess::class)->recheck($this->alice, $files[1]->getId(), $etag));
	}

	/** The recipient takes the share out of their files; the files live on. */
	public function testALeftShareIsNotAnnounced(): void {
		[$file, $share] = $this->shared();
		$job = $this->job($file, $this->bob, Status::Review);

		$this->files($this->bob)->get('Akten')->delete();

		self::assertFalse($this->files($this->bob)->nodeExists('Akten'));
		self::assertSame([[], []], [$this->announced, $this->done]);
		self::assertSame(Status::Review, $this->statusOf($job));
		self::assertTrue($this->files($this->alice)->nodeExists('Akten/2026/Antrag.pdf'));
	}

	public function testAWithdrawnShareIsNotAnnounced(): void {
		[$file, $share] = $this->shared();
		$job = $this->job($file, $this->bob, Status::Review);

		$this->files($this->alice);
		Server::get(IShareManager::class)->deleteShare($share);

		self::assertFalse($this->files($this->bob)->nodeExists('Akten'));
		self::assertSame([[], []], [$this->announced, $this->done]);
		self::assertSame(Status::Review, $this->statusOf($job));
		self::assertSame(Recheck::Missing, Server::get(FileAccess::class)->recheck($this->bob, $file->getId(), $file->getEtag()));
	}

	public function testADeletedUserIsNotAnnounced(): void {
		$files = $this->akten();
		$job = $this->job($files[0], $this->alice, Status::Review);

		self::assertTrue(Server::get(IUserManager::class)->get($this->alice)?->delete());

		self::assertSame([[], []], [$this->announced, $this->done]);
		self::assertSame(Status::Review, $this->statusOf($job));

		$this->runCleanup();
		$this->assertEndedAsDeleted($job);
	}

	/** The file of somebody else lives on, so only the retention ends the job. */
	public function testTheJobOfADeletedUserOnAForeignFileWaitsForTheRetention(): void {
		[$file] = $this->shared();
		$job = $this->job($file, $this->bob, Status::Review);

		self::assertTrue(Server::get(IUserManager::class)->get($this->bob)?->delete());
		$this->runCleanup();

		self::assertSame(Status::Review, $this->statusOf($job));
	}

	/** The other way round: the owner is deleted, and the file of the job with them. */
	public function testADeletedOwnerEndsTheJobOfTheRecipient(): void {
		[$file] = $this->shared();
		$job = $this->job($file, $this->bob, Status::Review);

		self::assertTrue(Server::get(IUserManager::class)->get($this->alice)?->delete());
		$this->runCleanup();

		$this->assertEndedAsDeleted($job);
	}

	// -- what the cleanup finds later (second review of 04-43) ------------------------

	/**
	 * The way groupfolders deletes a whole team folder, by its command and in
	 * the admin settings: cache and storage directly, without a view, so
	 * without an event.
	 */
	public function testAFolderRemovedBelowTheFilesystemEndsItsJobsWithTheCleanup(): void {
		$files = $this->akten();
		$other = $this->files($this->alice)->newFile('bleibt.pdf', 'another original');
		[$first, $second, $stays] = [
			$this->job($files[0], $this->alice, Status::Review),
			$this->job($files[2], $this->alice, Status::Queued),
			$this->job($other, $this->alice, Status::Review),
		];
		$folder = $this->files($this->alice)->get('Akten');
		$storage = $folder->getStorage();
		$path = $folder->getInternalPath();

		$storage->getCache()->remove($path);
		self::assertTrue($storage->rmdir($path));

		self::assertSame([[], []], [$this->announced, $this->done]);
		self::assertSame([Status::Review, Status::Queued], [$this->statusOf($first), $this->statusOf($second)]);
		$this->runCleanup();
		$this->assertEndedAsDeleted($first);
		$this->assertEndedAsDeleted($second);
		self::assertSame(Status::Review, $this->statusOf($stays));
	}

	/** Renamed or moved: the file is still there. */
	#[DataProvider('newPlaces')]
	public function testTheCleanupLeavesAMovedFileAlone(string $place): void {
		$files = $this->akten();
		$job = $this->job($files[1], $this->alice, Status::Review);
		$home = $this->files($this->alice);
		$home->newFolder('Ablage');
		$home->get('Akten')->move($home->getPath() . '/' . $place);

		$this->runCleanup();

		self::assertSame(Status::Review, $this->statusOf($job));
	}

	// -- a deletion that fails (04-43-REVIEW, WR-01) --------------------------------

	/** @return iterable<string, array{0: bool, 1: string}> */
	public static function refused(): iterable {
		yield 'a folder in the browser' => [true, 'Akten'];
		yield 'a folder by an app' => [false, 'Akten'];
		yield 'the file itself' => [false, 'Akten/2026/Antrag.pdf'];
	}

	/** Somebody downloads a file of the folder, and the server refuses the deletion. */
	#[DataProvider('refused')]
	public function testARefusedDeletionEndsNoJob(bool $browser, string $path): void {
		$files = $this->akten();
		$jobs = [$this->job($files[1], $this->alice, Status::Review), $this->job($files[1], $this->bob, Status::Queued)];
		$rows = array_map($this->row(...), $jobs);
		$home = $this->files($this->alice);
		$download = $home->get('Akten/2026/Antrag.pdf')->fopen('r');
		self::assertIsResource($download);

		try {
			if ($browser) {
				$view = new View('/' . $this->alice . '/files');
				$info = $view->getFileInfo($path);
				self::assertNotFalse($info);
				(new Directory($view, $info))->delete();
			} else {
				$home->get($path)->delete();
			}
			self::fail('the server deleted a file somebody reads');
		} catch (LockedException|FileLocked) {
		} finally {
			fclose($download);
		}

		self::assertCount(1, $this->announced);
		self::assertSame([], $this->done);
		self::assertTrue($this->files($this->alice)->nodeExists('Akten/2026/Antrag.pdf'));
		self::assertSame($rows, array_map($this->row(...), $jobs));

		// Once the download is through, the deletion works and ends them.
		$this->files($this->alice)->get($path)->delete();
		array_map($this->assertEndedAsDeleted(...), $jobs);
	}

	public function testADeletionAnotherAppAbortsEndsNoJob(): void {
		$files = $this->akten();
		$job = $this->job($files[0], $this->alice, Status::Review);
		$this->listen(BeforeNodeDeletedEvent::class, static fn (BeforeNodeDeletedEvent $event) => throw new AbortedEventException('kept'));

		try {
			$this->files($this->alice)->get('Akten')->delete();
		} catch (NotPermittedException) {
		}

		self::assertSame([['folder Akten'], []], [$this->announced, $this->done]);
		self::assertTrue($this->files($this->alice)->nodeExists('Akten/Bescheid.pdf'));
		self::assertSame(Status::Review, $this->statusOf($job));
	}

	/** An app that deletes a folder inside while the outer one is announced. */
	public function testADeletionInsideADeletionIsReportedFirst(): void {
		$files = $this->akten();
		$jobs = array_map(fn (File $file): int => $this->job($file, $this->alice, Status::Review), $files);
		$inner = $this->files($this->alice)->get('Akten/2026');
		$this->listen(BeforeNodeDeletedEvent::class, static function (BeforeNodeDeletedEvent $event) use ($inner): void {
			if (self::below($event->getNode()) === 'Akten') {
				$inner->delete();
			}
		});

		$inner->getParent()->delete();

		self::assertSame([['folder Akten', 'folder Akten/2026'], ['Akten/2026', 'Akten']], [$this->announced, $this->done]);
		array_map($this->assertEndedAsDeleted(...), $jobs);
	}

	// -- whose jobs end ----------------------------------------------------------

	/** The recipient may delete: the file is gone for both. */
	public function testADeletionInAShareEndsTheJobsOfBothUsers(): void {
		[$file] = $this->shared();
		$owners = $this->job($file, $this->alice, Status::Review);
		$recipients = $this->job($file, $this->bob, Status::Queued);

		$this->files($this->bob)->get('Akten/2026')->delete();

		self::assertSame([['folder Akten/2026'], ['Akten/2026']], [$this->announced, $this->done]);
		self::assertFalse($this->files($this->alice)->nodeExists('Akten/2026'));
		$this->assertEndedAsDeleted($owners);
		$this->assertEndedAsDeleted($recipients);
	}

	/** The share leaves with the folder of the recipient, its files stay. */
	public function testAShareMountedIntoTheDeletedFolderKeepsItsJobs(): void {
		[$file] = $this->shared();
		$home = $this->files($this->bob);
		$home->newFolder('Eingang');
		$own = $home->newFile('Eingang/Notiz.pdf', 'a file of the recipient');
		$home->get('Akten')->move($home->getPath() . '/Eingang/Akten');
		self::assertTrue($this->files($this->bob)->nodeExists('Eingang/Akten/2026/Antrag.pdf'));
		$recipients = $this->job($file, $this->bob, Status::Review);
		$owners = $this->job($file, $this->alice, Status::Review);
		$gone = $this->job($own, $this->bob, Status::Review);

		$this->files($this->bob)->get('Eingang')->delete();

		self::assertSame([['folder Eingang'], ['Eingang']], [$this->announced, $this->done]);
		self::assertSame([Status::Review, Status::Review], [$this->statusOf($recipients), $this->statusOf($owners)]);
		self::assertTrue($this->files($this->alice)->nodeExists('Akten/2026/Antrag.pdf'));
		$this->assertEndedAsDeleted($gone);
	}

	/** "Akten" begins like "Akte", and it is another folder. */
	public function testANeighbourWithALongerNameKeepsItsJobs(): void {
		$files = $this->akten();
		$home = $this->files($this->alice);
		$home->newFolder('Akte');
		$job = $this->job($files[0], $this->alice, Status::Review);

		$home->get('Akte')->delete();

		self::assertSame(['folder Akte'], $this->announced);
		self::assertSame(Status::Review, $this->statusOf($job));
	}

	public function testAWrittenFolderChangesNothing(): void {
		$files = $this->akten();
		$job = $this->job($files[0], $this->alice, Status::Review);

		$this->listener()->handle(new NodeWrittenEvent($this->files($this->alice)->get('Akten')));

		self::assertSame(Status::Review, $this->statusOf($job));
	}

	// -- inside the transaction of somebody else (04-40, IN-03) -------------------

	public function testADeletionInsideAnotherTransactionIsStoredWithIt(): void {
		$files = $this->akten();
		$job = $this->job($files[1], $this->alice, Status::Review);
		$folder = $this->files($this->alice)->get('Akten');

		$this->db->beginTransaction();
		$folder->delete();
		self::assertTrue($this->db->inTransaction());
		$this->db->commit();

		self::assertFalse($this->db->inTransaction());
		$this->assertEndedAsDeleted($job);
	}

	/**
	 * The database refuses the entry of the notification while the write of
	 * the user runs in a transaction of its own: only the message is lost.
	 */
	public function testAFailedMessageLeavesTheOuterTransactionAlone(): void {
		$files = $this->akten();
		$job = $this->job($files[0], $this->alice, Status::Review);
		$this->jobs->ensureSlot();
		$this->files($this->alice);

		$this->db->beginTransaction();
		$marker = $this->job($files[1], $this->alice, Status::Queued);
		$this->listener(true)->handle(new NodeWrittenEvent($files[0]));
		$this->db->commit();

		self::assertFalse($this->db->inTransaction());
		self::assertSame(['PII Redaction: notification not sent'], array_column($this->logged, 0));
		self::assertSame([Status::Stale, Status::Queued], [$this->statusOf($job), $this->statusOf($marker)]);
		self::assertSame([Status::Stale->value], $this->actions($job));
	}

	// -- helpers -----------------------------------------------------------------

	/** @return list<File> the files of alice, two levels deep */
	private function akten(): array {
		$home = $this->files($this->alice);
		$home->newFolder('Akten');
		$home->newFolder('Akten/2026');
		return array_map(static fn (string $path): File => $home->newFile($path, "the original of {$path}"), self::FILES);
	}

	/** @return array{0: File, 1: IShare} a file two levels deep in the folder alice shares with bob */
	private function shared(): array {
		$files = $this->akten();
		$shares = Server::get(IShareManager::class);
		$share = $shares->newShare();
		$share->setNode($this->files($this->alice)->get('Akten'))
			->setShareType(IShare::TYPE_USER)
			->setSharedBy($this->alice)
			->setSharedWith($this->bob)
			->setPermissions(Constants::PERMISSION_ALL);
		$share = $shares->createShare($share);
		self::assertTrue($this->files($this->bob)->nodeExists('Akten/2026/Antrag.pdf'), 'bob does not see the share');
		return [$files[1], $share];
	}

	/**
	 * The server sets up the files of the next user anew, as in a new request.
	 * Its public way for that exists since Nextcloud 34.
	 */
	private static function forgetTheFiles(): void {
		if (interface_exists(ISetupManager::class)) {
			Server::get(ISetupManager::class)->tearDown();
		} else {
			\OC_Util::tearDownFS();
		}
	}

	/**
	 * The files of this user as in a request of theirs: the server sends file
	 * events only for the first user a process sets up.
	 */
	private function files(string $uid): Folder {
		$user = Server::get(IUserManager::class)->get($uid);
		self::assertNotNull($user);
		self::forgetTheFiles();
		Server::get(IUserSession::class)->setUser($user);
		return Server::get(IRootFolder::class)->getUserFolder($uid);
	}

	/** The way of a DELETE over WebDAV. */
	private function deleteInTheBrowser(string $path): void {
		$this->files($this->alice);
		$view = new View('/' . $this->alice . '/files');
		$info = $view->getFileInfo($path);
		self::assertNotFalse($info);
		(new Directory($view, $info))->delete();
	}

	private function job(File $file, string $uid, Status $status): int {
		$job = $this->jobs->enqueue($file->getId(), $uid, $file->getEtag(), Mode::Redact, Lang::En);
		if ($status !== Status::Queued) {
			$job->setStatus($status->value);
			$job->setTask(null);
			$job->setStage(Stage::Done->value);
			$this->jobs->update($job);
		}
		return $job->getId();
	}

	private function statusOf(int $id): Status {
		return $this->jobs->find($id)->getStatusEnum();
	}

	private function assertEndedAsDeleted(int $id): void {
		$job = $this->jobs->find($id);
		self::assertSame(
			[Status::Cancelled, Reason::OriginalDeleted, Task::Purge],
			[$job->getStatusEnum(), $job->getReasonEnum(), $job->getTaskEnum()],
		);
		self::assertSame([Status::Cancelled->value], $this->actions($id));
	}

	/** @return list<string> */
	private function actions(int $id): array {
		return array_map(static fn ($event): string => $event->getAction(), Server::get(JobEventMapper::class)->findForJob($id));
	}

	/** @return array<string, mixed> every column of the job as stored */
	private function row(int $id): array {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')->from('pii_jobs')->where($qb->expr()->eq('id', $qb->createNamedParameter($id)));
		$result = $qb->executeQuery();
		$row = $result->fetch();
		$result->closeCursor();
		self::assertIsArray($row);
		return $row;
	}

	private function inTheTrash(string $uid): int {
		$user = Server::get(IUserManager::class)->get($uid);
		self::assertNotNull($user);
		return count(Server::get(ITrashManager::class)->listTrashRoot($user));
	}

	/** One run as cron starts it, with everything real but the notifications. */
	private function runCleanup(): void {
		$logger = $this->createMock(LoggerInterface::class);
		$jobList = Server::get(IJobList::class);
		(new CleanupJob(Server::get(ITimeFactory::class), $this->jobs, $this->service($logger), Server::get(FileAccess::class), $this->db, $jobList, $logger))->start($jobList);
	}

	/** The listener with everything real but the notifications. */
	private function listener(bool $messageFails = false): FileLifecycleListener {
		$logger = $this->createMock(LoggerInterface::class);
		$logger->method('warning')->willReturnCallback(function (string $message, array $context = []): void {
			$this->logged[] = [$message, $context];
		});
		return new FileLifecycleListener($this->jobs, $this->service($logger, $messageFails), Server::get(FileAccess::class), $logger);
	}

	private function service(LoggerInterface $logger, bool $messageFails = false): JobService {
		$notification = $this->createMock(INotification::class);
		foreach (['setApp', 'setUser', 'setObject', 'setSubject', 'setDateTime'] as $setter) {
			$notification->method($setter)->willReturnSelf();
		}
		$manager = $this->createMock(INotificationManager::class);
		$manager->method('createNotification')->willReturn($notification);
		$manager->method('notify')->willReturnCallback(function () use ($messageFails): void {
			if ($messageFails) {
				// A second slot row: the database itself says no.
				$qb = $this->db->getQueryBuilder();
				$qb->insert(JobMapper::SLOT_TABLE)
					->values(['id' => $qb->createNamedParameter(JobMapper::SLOT_ID), 'lease_until' => $qb->createNamedParameter(0)])
					->executeStatement();
			}
		});
		$time = Server::get(ITimeFactory::class);
		return new JobService(
			$this->jobs,
			Server::get(JobEventMapper::class),
			Server::get(JobHintMapper::class),
			Server::get(FileAccess::class),
			$this->createMock(ExAppService::class),
			new NotificationSender($manager, $this->jobs, $this->db, $time, $logger),
			$this->db,
			$time,
			Server::get(IL10NFactory::class),
			Server::get(IUserManager::class),
			$logger,
		);
	}

	/** The path below the files of the user. */
	private static function below(Node $node): string {
		return implode('/', array_slice(explode('/', $node->getPath()), 3));
	}

	private function listen(string $event, \Closure $listener): void {
		$this->listeners[] = [$event, $listener];
		Server::get(IEventDispatcher::class)->addListener($event, $listener);
	}

	private function cleanTables(): void {
		foreach (['pii_jobs', 'pii_job_events', 'pii_job_hints', 'pii_slot'] as $table) {
			$this->db->getQueryBuilder()->delete($table)->executeStatement();
		}
	}
}
