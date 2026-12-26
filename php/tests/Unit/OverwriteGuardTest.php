<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\OverwriteGuard;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\GenericFileException;
use OCP\Files\IRootFolder;
use OCP\Files\ISetupManager;
use OCP\Files\Node;
use OCP\Lock\ILockingProvider;
use OCP\Lock\LockedException;
use OCP\Server;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/**
 * A file of the user that appears between the choice of the name and the write
 * of the copy (04-40 security review, SR-01). The server announces a new file
 * right in that gap, and there the listener of the test is the user.
 */
#[CoversClass(OverwriteGuard::class)]
final class OverwriteGuardTest extends TestCase {
	use RealFiles;

	private const NOTES = 'notes of the user';

	private ?\Closure $inTheGap = null;
	/** @var array<string, int> the files of the users that appeared in the gap, id by path */
	private array $appeared = [];

	protected function setUp(): void {
		parent::setUp();
		$this->setUpRealFiles();
	}

	protected function tearDown(): void {
		if ($this->inTheGap !== null) {
			Server::get(IRootFolder::class)->removeListener('\OC\Files', 'preWrite', $this->inTheGap);
		}
		$this->tearDownRealFiles();
		parent::tearDown();
	}

	public function testAFileThatAppearsInTheGapStays(): void {
		$folder = $this->newUser();
		$this->gaps(1);

		$job = $this->publish($folder);

		self::assertSame(
			['Bescheid.pdf' => 'the original', 'Bescheid_redacted (2).pdf' => self::BYTES, self::COPY => self::NOTES],
			self::files($folder),
		);
		$this->assertUserFilesUntouched(1);
		self::assertSame([Status::Published, $folder->get('Bescheid_redacted (2).pdf')->getId()], [$job->getStatusEnum(), $job->getOutputFileId()]);
	}

	public function testAGapAtEveryAttemptEndsTheJobAfterFive(): void {
		$folder = $this->newUser();
		$this->gaps(99);

		$job = $this->publish($folder);

		self::assertSame([Status::Failed, Reason::TargetNotWritable], [$job->getStatusEnum(), $job->getReasonEnum()]);
		$this->assertUserFilesUntouched(5);
		self::assertCount(6, self::files($folder));
		self::assertNotContains(self::BYTES, self::files($folder));
	}

	/** @return iterable<string, array{0: Lang, 1: string}> */
	public static function languages(): iterable {
		yield 'english' => [Lang::En, 'Bescheid_redacted'];
		yield 'german' => [Lang::De, "Bescheid_geschw\u{00E4}rzt"];
	}

	/** The server sends its hooks for the first user of a process only. */
	#[DataProvider('languages')]
	public function testTheSecondUserOfAProcessLosesNoFileEither(Lang $lang, string $name): void {
		[$first, $second] = [$this->newUser(), $this->newUser()];
		$this->gaps(1);
		self::assertSame(Status::Published, $this->publish($first, 0, null, $lang)->getStatusEnum());
		$this->assertUserFilesUntouched(1);
		$this->gaps(1);

		$job = $this->publish($second, 1, null, $lang);

		$placed = interface_exists(ISetupManager::class);
		self::assertSame($placed ? Status::Published : Status::Verified, $job->getStatusEnum());
		if ($placed) {
			$this->assertUserFilesUntouched(2);
			self::assertSame(['Bescheid.pdf' => 'the original', "{$name} (2).pdf" => self::BYTES, "{$name}.pdf" => self::NOTES], self::files($second));
		}
	}

	/** Without the proof nothing is written; a fresh process places the copy. */
	public function testWithoutAProofNothingIsWritten(): void {
		[, $second] = [$this->newUser(), $this->newUser()];
		$guard = new OverwriteGuard();

		$job = $this->publish($second, 1, $guard);

		self::assertSame([Status::Verified, null], [$job->getStatusEnum(), $job->getOutputFileId()]);
		self::assertSame(['Bescheid.pdf' => 'the original'], self::files($second));
		self::assertSame([['PII Redaction: copy not written now, trying again later', ['jobId' => $job->getId()]]], $this->logged);

		\OC_Util::tearDownFS();
		$this->publisher($guard)->publish($job);

		self::assertSame(Status::Published, $this->jobs->find($job->getId())->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($second));
	}

	/** What the guard rests on, in both directions. */
	public function testTheProofIsForTheFirstUserAndForThisFileOnly(): void {
		[$first, $second] = [$this->newUser(), $this->newUser()];
		$other = $first->newFile('Notiz.txt', 'x');
		$guard = new OverwriteGuard();

		self::assertTrue($guard->hears(self::original($first)));
		self::assertFalse($guard->hears(self::original($second)));
		$silent = $this->createMock(File::class);
		$silent->method('getPath')->willReturn(self::original($first)->getPath());
		$silent->method('fopen')->willReturnCallback(static fn (): mixed => $other->fopen('rb'));
		self::assertFalse($guard->hears($silent), 'another file was read');
	}

	/** Afterwards, in the same process, the user writes as before. */
	public function testTheGuardIsForItsOwnWriteOnly(): void {
		$folder = $this->newUser();
		$this->gaps(1);
		$this->publish($folder);
		self::assertSame(['Bescheid.pdf', 'Bescheid_redacted (2).pdf', self::COPY], array_keys(self::files($folder)));

		$folder->get(self::COPY)->putContent('changed by the user');
		$folder->get('Bescheid_redacted (2).pdf')->putContent('changed as well');
		self::original($folder)->putContent('and the original');

		self::assertSame(
			['Bescheid.pdf' => 'and the original', 'Bescheid_redacted (2).pdf' => 'changed as well', self::COPY => 'changed by the user'],
			self::files($folder),
		);
	}

	/** Others write too while the copy is written: their files, and the copy as soon as it is there. */
	/**
	 * The storage throws when it closes the file, and the server never closes
	 * our stream then. That it took bytes from it still shows the write.
	 */
	public function testAWriteThatBreaksWasOurs(): void {
		$folder = $this->newExternalFolder();
		$this->storage->breaks = new GenericFileException();
		$guard = Server::get(OverwriteGuard::class);
		foreach (['small' => self::BYTES, 'large' => str_repeat('x', 9 * 1024 * 1024)] as $name => $bytes) {
			$body = fopen('php://temp/maxmemory:8388608', 'w+b');
			self::assertIsResource($body);
			fwrite($body, $bytes);
			rewind($body);
			$thrown = null;
			try {
				$guard->create($folder->getPath() . '/' . $name, $body, static fn (): File => $folder->newFile($name, $body));
			} catch (GenericFileException $e) {
				$thrown = $e;
			}

			self::assertNotNull($thrown);
			self::assertIsResource($body);
			self::assertTrue($guard->began(), $name);
		}
		Server::get(ILockingProvider::class)->releaseAll();
	}

	public function testOthersMayWriteDuringTheWrite(): void {
		$folder = $this->newUser();
		$other = $folder->newFile('Notiz.txt', 'before');
		$root = Server::get(IRootFolder::class);
		$this->inTheGap = function (Node $node) use ($other, $root): void {
			if ($node->getName() === self::COPY) {
				$root->removeListener('\OC\Files', 'preWrite', $this->inTheGap);
				$other->putContent('written meanwhile');
			}
		};
		$root->listen('\OC\Files', 'preWrite', $this->inTheGap);
		// Told twice: under the lock of the write, where this fails, and by
		// newFile() before it returns.
		$stamp = static function (Node $node): void {
			if ($node->getName() === self::COPY && $node instanceof File) {
				$node->putContent('stamped');
			}
		};
		$root->listen('\OC\Files', 'postCreate', $stamp);
		try {
			$job = $this->publish($folder);
		} finally {
			$root->removeListener('\OC\Files', 'postCreate', $stamp);
		}

		self::assertSame(Status::Published, $job->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => 'stamped', 'Notiz.txt' => 'written meanwhile'], self::files($folder));
	}

	/**
	 * From the question whether the file exists to the write the server holds
	 * a lock: nobody else can put a file there any more.
	 */
	public function testNobodyWritesBetweenTheHookAndTheWrite(): void {
		$folder = $this->newUser();
		$caught = null;
		Rival::$work = static function () use ($folder, &$caught): void {
			try {
				$folder->newFile(self::COPY, self::NOTES);
			} catch (LockedException $caught) {
			}
		};
		\OCP\Util::connectHook('OC_Filesystem', 'create', Rival::class, 'onCreate');

		$job = $this->publish($folder);

		self::assertNull(Rival::$work, 'the other writer never got a turn');
		self::assertInstanceOf(LockedException::class, $caught);
		self::assertSame(Status::Published, $job->getStatusEnum());
		self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($folder));
	}

	private function publish(Folder $folder, int $user = 0, ?OverwriteGuard $guard = null, Lang $lang = Lang::En): Job {
		$job = $this->verifiedJob($this->users[$user], $folder, $lang);
		$this->logged = [];
		$this->publisher($guard)->publish($job);
		return $this->jobs->find($job->getId());
	}

	private static function original(Folder $folder): File {
		$original = $folder->get('Bescheid.pdf');
		self::assertInstanceOf(File::class, $original);
		return $original;
	}

	/** The next $times announced files get a file of the user under their name first. */
	private function gaps(int $times): void {
		$root = Server::get(IRootFolder::class);
		if ($this->inTheGap !== null) {
			$root->removeListener('\OC\Files', 'preWrite', $this->inTheGap);
		}
		$busy = false;
		$this->inTheGap = function (Node $node) use ($root, &$busy, &$times): void {
			if ($busy || $times === 0) {
				return;
			}
			$times--;
			$busy = true;
			$file = $root->get(dirname($node->getPath()));
			self::assertInstanceOf(Folder::class, $file);
			$this->appeared[$node->getPath()] = $file->newFile($node->getName(), self::NOTES)->getId();
			$busy = false;
		};
		$root->listen('\OC\Files', 'preWrite', $this->inTheGap);
	}

	private function assertUserFilesUntouched(int $expected): void {
		self::assertCount($expected, $this->appeared);
		foreach ($this->appeared as $path => $id) {
			$file = Server::get(IRootFolder::class)->get($path);
			self::assertInstanceOf(File::class, $file);
			self::assertSame([$id, self::NOTES], [$file->getId(), $file->getContent()]);
		}
	}
}

/** Another process that wants to write right after the server looked for the file. */
final class Rival {
	public static ?\Closure $work = null;

	public static function onCreate(): void {
		$work = self::$work;
		self::$work = null;
		if ($work !== null) {
			$work();
		}
	}
}
