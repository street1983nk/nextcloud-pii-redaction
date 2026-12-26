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
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\ExAppService;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use OCA\PiiRedaction\Service\PublishService;
use OCA\PiiRedaction\Service\ReaderContext;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\EventDispatcher\IEventDispatcher;
use OCP\Exceptions\AbortedEventException;
use OCP\Files\Events\Node\BeforeNodeDeletedEvent;
use OCP\Files\Events\Node\NodeCreatedEvent;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\IRootFolder;
use OCP\Files\ISetupManager;
use OCP\Http\Client\IResponse;
use OCP\IDBConnection;
use OCP\IUserManager;
use OCP\L10N\IFactory as IL10NFactory;
use OCP\Notification\IManager;
use OCP\Server;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * The copy of a job that ended while it was being placed (04-40, WR-01), with
 * real files of a real user: the server decides about ids, etags, names and
 * the trash bin, and the listener of this app hears every event. Only the
 * container, the clock and the notifications are doubled.
 */
#[CoversClass(PublishService::class)]
final class PublishWithdrawalTest extends TestCase {
	private const BYTES = '%PDF-1.7 the copy without any original content';
	private const COPY = 'Bescheid_redacted.pdf';

	private IDBConnection $db;
	private JobMapper $jobs;
	private string $uid;
	private Folder $folder;
	private File $original;
	/** What happens while the copy is there and the job is not published yet. */
	private ?\Closure $meanwhile = null;
	/** What the user does after the job was found ended. */
	private ?\Closure $afterwards = null;
	private ?\Throwable $clockFails = null;
	private ?\Throwable $notifyFails = null;
	/** @var list<array{0: string, 1: array<string, mixed>}> */
	private array $logged = [];
	/** @var list<array{0: string, 1: \Closure}> */
	private array $listeners = [];

	protected function setUp(): void {
		parent::setUp();
		$this->db = Server::get(IDBConnection::class);
		$this->cleanTables();
		$this->jobs = Server::get(JobMapper::class);
		// One user per process, as cron does it after every job: file events
		// and the trash bin know only the first user that was set up.
		Server::get(ISetupManager::class)->tearDown();
		// The bootstrap of the server cut the hooks that every file event of a
		// running server comes from.
		Server::get(HookConnector::class)->viewToNode();
		$this->uid = 'pii-copy-' . bin2hex(random_bytes(4));
		self::assertNotFalse(Server::get(IUserManager::class)->createUser($this->uid, bin2hex(random_bytes(16))));
		$this->folder = Server::get(IRootFolder::class)->getUserFolder($this->uid)->newFolder('Akten');
		$this->original = $this->folder->newFile('Bescheid.pdf', 'the original');
	}

	protected function tearDown(): void {
		foreach ($this->listeners as [$event, $listener]) {
			Server::get(IEventDispatcher::class)->removeListener($event, $listener);
		}
		Server::get(IUserManager::class)->get($this->uid)?->delete();
		$this->cleanTables();
		parent::tearDown();
	}

	public function testThePublishedCopyStays(): void {
		$job = $this->publish();

		self::assertSame(Status::Published, $job->getStatusEnum());
		$copy = $this->folder->get(self::COPY);
		self::assertInstanceOf(File::class, $copy);
		self::assertSame($copy->getId(), $job->getOutputFileId());
		self::assertSame(self::BYTES, $copy->getContent());
		self::assertSame([], $this->trash());
	}

	public function testTheCopyGoesWhenTheOriginalChangedMeanwhile(): void {
		$inTransaction = null;
		$this->beforeDelete(function () use (&$inTransaction): void {
			$inTransaction = $this->db->inTransaction();
		});
		$this->meanwhile = fn () => $this->original->putContent('changed by the user');

		$job = $this->publish();

		self::assertSame([Status::Stale, Task::Purge, null], [$job->getStatusEnum(), $job->getTaskEnum(), $job->getOutputFileId()]);
		self::assertSame(['Bescheid.pdf'], $this->names());
		self::assertSame('changed by the user', $this->original->getContent());
		self::assertFalse($inTransaction, 'the copy was deleted while the job was held');
		// A normal deletion: the user finds it in the trash bin, with the
		// folder it goes back to.
		self::assertSame(['/Akten/' . self::COPY], $this->trash());
	}

	public function testTheCopyGoesWhenTheJobWasCancelledMeanwhile(): void {
		$this->meanwhile = fn () => $this->original->delete();

		$job = $this->publish();

		self::assertSame(Status::Cancelled, $job->getStatusEnum());
		self::assertSame([], $this->names());
	}

	public function testTheCopyGoesWhenTheJobCannotBeStored(): void {
		$this->clockFails = new \RuntimeException('no database');

		$caught = null;
		$job = $this->publish($caught);

		self::assertSame($this->clockFails, $caught, 'PublishJob has to see the failure to end the job');
		self::assertSame(Status::Verified, $job->getStatusEnum());
		self::assertSame(['Bescheid.pdf'], $this->names());
	}

	/** Stored and only then failed: the copy belongs to a published job. */
	public function testTheCopyOfAStoredJobStaysWhateverFailsAfterwards(): void {
		$this->notifyFails = new \RuntimeException('no push');

		$caught = null;
		$job = $this->publish($caught);

		self::assertSame($this->notifyFails, $caught);
		self::assertSame(Status::Published, $job->getStatusEnum());
		self::assertSame($this->folder->get(self::COPY)->getId(), $job->getOutputFileId());
	}

	public function testACopyTheUserChangedStays(): void {
		$this->stale(fn () => $this->copy()->putContent('notes of the user'));

		self::assertSame('notes of the user', $this->copy()->getContent());
		self::assertSame([], $this->trash());
	}

	/** Same length: only the bytes and the etag tell. */
	public function testACopyTheUserChangedToTheSameSizeStays(): void {
		$changed = strrev(self::BYTES);
		$this->stale(fn () => $this->copy()->putContent($changed));

		self::assertSame($changed, $this->copy()->getContent());
	}

	/**
	 * Saved again with the same bytes: someone worked with it, so it stays.
	 * The etag of the server follows the modification time in seconds, so
	 * the test saves a second later.
	 */
	public function testACopyTheUserSavedAgainStays(): void {
		$this->stale(function (): void {
			$this->copy()->putContent(self::BYTES);
			$this->copy()->touch(time() + 1);
		});

		self::assertSame(self::BYTES, $this->copy()->getContent());
	}

	/** Changed past Nextcloud, so neither the etag nor the size moved. */
	public function testACopyChangedOnTheStorageStays(): void {
		$changed = strrev(self::BYTES);
		$this->stale(function () use ($changed): void {
			$copy = $this->copy();
			self::assertNotFalse(file_put_contents((string)$copy->getStorage()->getLocalFile($copy->getInternalPath()), $changed));
		});

		self::assertSame($changed, $this->copy()->getContent());
	}

	public function testARenamedCopyStays(): void {
		$this->stale(fn () => $this->copy()->move($this->folder->getPath() . '/Fertig.pdf'));

		self::assertSame(['Bescheid.pdf', 'Fertig.pdf'], $this->names());
	}

	public function testAMovedCopyStays(): void {
		$other = $this->folder->newFolder('Ablage');
		$this->stale(fn () => $this->copy()->move($other->getPath() . '/' . self::COPY));

		self::assertSame(self::BYTES, $other->get(self::COPY)->getContent());
	}

	/** Same name, same bytes, another file: it is not from this call. */
	public function testAnotherFileUnderTheNameOfTheCopyStays(): void {
		$this->stale(function (): void {
			$this->copy()->move($this->folder->getPath() . '/Fertig.pdf');
			$this->folder->newFile(self::COPY, self::BYTES);
		});

		self::assertSame(['Bescheid.pdf', self::COPY, 'Fertig.pdf'], $this->names());
	}

	/** An older copy has the first name, so this call wrote "(2)". */
	public function testAnOlderCopyStays(): void {
		$older = $this->folder->newFile(self::COPY, self::BYTES);
		$this->stale(null);

		self::assertSame(['Bescheid.pdf', self::COPY], $this->names());
		self::assertSame($older->getId(), $this->copy()->getId());
	}

	public function testAFailedDeletionLeavesTheJobEnded(): void {
		$this->beforeDelete(static fn () => throw new AbortedEventException('/secret/path'));

		$job = $this->stale(null);

		self::assertSame([Status::Stale, Task::Purge], [$job->getStatusEnum(), $job->getTaskEnum()]);
		self::assertSame(self::BYTES, $this->copy()->getContent());
		foreach ($this->logged as [$message, $context]) {
			self::assertStringNotContainsString('Bescheid', $message . json_encode($context));
			self::assertStringNotContainsString('secret', $message . json_encode($context));
		}
	}

	/** The original changes while the copy is placed, then $afterwards. */
	private function stale(?\Closure $afterwards): Job {
		$this->meanwhile = fn () => $this->original->putContent('changed by the user');
		$this->afterwards = $afterwards;
		$job = $this->publish();
		self::assertSame(Status::Stale, $job->getStatusEnum());
		self::assertNull($this->afterwards, 'the user never got a turn');
		return $job;
	}

	/** Runs the real way of a verified job; the new file and the log give the turns. */
	private function publish(?\Throwable &$caught = null): Job {
		$this->jobs->enqueue($this->original->getId(), $this->uid, $this->original->getEtag(), Mode::Redact, Lang::En);
		$claim = $this->jobs->claimNext();
		self::assertNotNull($claim);
		$job = $claim['job'];
		$this->jobs->release($job, $claim['token']);
		$job->setStatus(Status::Verified->value);
		$job->setTask(null);
		$job->setOutputSha256(hash('sha256', self::BYTES));
		$job->setOutputSize(strlen(self::BYTES));
		$this->jobs->update($job);

		$response = $this->createMock(IResponse::class);
		$response->method('getBody')->willReturn(self::BYTES);
		$exApp = $this->createMock(ExAppService::class);
		$exApp->method('output')->willReturn($response);
		// The next file that appears is the copy: the user acts right then,
		// after the original was checked and before the job is published.
		$this->listen(NodeCreatedEvent::class, function (): void {
			$this->turn($this->meanwhile);
		});
		$this->meanwhile ??= static fn () => null;
		$publisher = new PublishService($this->jobService(), $exApp, Server::get(FileAccess::class), Server::get(ReaderContext::class), $this->logger());
		try {
			$publisher->publish($this->jobs->find($job->getId()));
		} catch (\RuntimeException $e) {
			$caught = $e;
		}
		self::assertNull($this->meanwhile, 'no copy was ever created');
		return $this->jobs->find($job->getId());
	}

	private function jobService(): JobService {
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturnCallback(fn (): int => $this->clockFails === null ? time() : throw $this->clockFails);
		$manager = $this->createMock(IManager::class);
		$manager->method('defer')->willReturnCallback(fn (): bool => $this->notifyFails === null ? true : throw $this->notifyFails);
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

	private function turn(?\Closure &$once): void {
		$work = $once;
		$once = null;
		if ($work !== null) {
			$work();
		}
	}

	/** $work runs before the copy of this app is deleted, not for other files. */
	private function beforeDelete(\Closure $work): void {
		$this->listen(BeforeNodeDeletedEvent::class, static function (BeforeNodeDeletedEvent $event) use ($work): void {
			if ($event->getNode()->getName() === self::COPY) {
				$work();
			}
		});
	}

	private function listen(string $event, \Closure $listener): void {
		$this->listeners[] = [$event, $listener];
		Server::get(IEventDispatcher::class)->addListener($event, $listener);
	}

	private function copy(): File {
		$copy = $this->folder->get(self::COPY);
		self::assertInstanceOf(File::class, $copy);
		return $copy;
	}

	/** @return list<string> */
	private function names(): array {
		$names = array_map(static fn ($node): string => $node->getName(), $this->folder->getDirectoryListing());
		sort($names);
		return $names;
	}

	/** @return list<string> what the trash bin of the user shows */
	private function trash(): array {
		$user = Server::get(IUserManager::class)->get($this->uid);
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
