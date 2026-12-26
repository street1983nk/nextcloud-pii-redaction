<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\PublishService;
use OCP\Exceptions\AbortedEventException;
use OCP\Files\Events\Node\BeforeNodeDeletedEvent;
use OCP\Files\Events\Node\BeforeNodeReadEvent;
use OCP\Files\Events\Node\NodeCreatedEvent;
use OCP\Files\File;
use OCP\Files\Folder;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/**
 * The copy of a job that ended while it was being placed (04-40, WR-01), and
 * the copy of a process that died before it could store the published job
 * (04-40 security review, SR-01), with real files of a real user.
 */
#[CoversClass(PublishService::class)]
final class PublishWithdrawalTest extends TestCase {
	use RealFiles;

	private string $uid;
	private Folder $folder;
	private File $original;
	/** What happens while the copy is there and the job is not published yet. */
	private ?\Closure $meanwhile = null;

	protected function setUp(): void {
		parent::setUp();
		$this->setUpRealFiles();
		$this->folder = $this->newUser();
		$this->uid = $this->users[0];
		$original = $this->folder->get('Bescheid.pdf');
		self::assertInstanceOf(File::class, $original);
		$this->original = $original;
	}

	protected function tearDown(): void {
		$this->tearDownRealFiles();
		parent::tearDown();
	}

	public function testThePublishedCopyStays(): void {
		$job = $this->publish();

		self::assertSame(Status::Published, $job->getStatusEnum());
		$copy = $this->folder->get(self::COPY);
		self::assertInstanceOf(File::class, $copy);
		self::assertSame($copy->getId(), $job->getOutputFileId());
		self::assertSame(self::BYTES, $copy->getContent());
		self::assertSame([], $this->trashOf($this->uid));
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
		self::assertSame(['/Akten/' . self::COPY], $this->trashOf($this->uid));
		self::assertSame(['PII Redaction: copy of an ended job deleted'], $this->saidOfTheCopy());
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
		self::assertSame([], $this->trashOf($this->uid));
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

	/** @return iterable<string, array{0: Status}> */
	public static function states(): iterable {
		foreach (Status::cases() as $status) {
			yield $status->value => [$status];
		}
	}

	/** Another job found the copy meanwhile and took it for its own; its state does not matter. */
	#[DataProvider('states')]
	public function testACopyAnotherJobHasStays(Status $status): void {
		$other = $this->jobs->enqueue(4711, 'somebody else', 'etag', Mode::Redact, Lang::En);
		$this->store($other, $status, 0);

		$this->stale(fn () => $this->hasOutput($other, $this->copy()));

		self::assertContains(self::COPY, $this->names());
		self::assertSame(self::BYTES, $this->copy()->getContent());
		self::assertSame([], $this->trashOf($this->uid));
		self::assertSame([], $this->saidOfTheCopy(), 'nothing happened to it');
	}

	/** Another job takes the copy while this call still compares its bytes. */
	public function testACopyAnotherJobTakesDuringTheComparisonStays(): void {
		$other = $this->store($this->jobs->enqueue(4711, 'somebody else', 'etag', Mode::Redact, Lang::En), Status::Published, 0);
		$takes = fn () => $this->hasOutput($other, $this->copy());
		$this->listenTo(BeforeNodeReadEvent::class, function (BeforeNodeReadEvent $event) use (&$takes): void {
			if ($event->getNode()->getName() === self::COPY) {
				$this->turn($takes);
			}
		});

		$this->stale(null);

		self::assertNull($takes, 'the copy was never compared');
		self::assertSame(['Bescheid.pdf', self::COPY], $this->names());
		self::assertSame([], $this->trashOf($this->uid));
	}

	/** The log says only what the app knows: the copy is neither kept nor deleted by it. */
	public function testTheLogDoesNotGuessWhatBecameOfTheCopy(): void {
		$this->stale(fn () => $this->copy()->delete());

		self::assertSame(['Bescheid.pdf'], $this->names());
		self::assertSame(['PII Redaction: copy of an ended job not touched, it is not as this app left it'], $this->saidOfTheCopy());
	}

	// -- the process died after the copy was written, and the job is tried again ---------

	public function testTheCopyOfADeadProcessIsFoundAgain(): void {
		$job = $this->publish();
		$copy = $this->copy()->getId();

		foreach ([1, 2, 3] as $crash) {
			$job = $this->place($this->crashed($job));

			self::assertSame([Status::Published, $copy], [$job->getStatusEnum(), $job->getOutputFileId()], "crash {$crash}");
			self::assertSame(['Bescheid.pdf' => 'the original', self::COPY => self::BYTES], self::files($this->folder));
		}
		self::assertSame([], $this->trashOf($this->uid));
	}

	/** The user gave it another name meanwhile: still the copy of this job. */
	public function testARenamedCopyOfADeadProcessIsFoundAgain(): void {
		$job = $this->publish();
		$copy = $this->copy();
		$id = $copy->getId();
		$copy->move($this->folder->getPath() . '/Fertig.pdf');

		$job = $this->place($this->crashed($job));

		self::assertSame([Status::Published, $id], [$job->getStatusEnum(), $job->getOutputFileId()]);
		self::assertSame(['Bescheid.pdf', 'Fertig.pdf'], $this->names());
	}

	/** Written to the storage, and the process died before the server knew of the file. */
	#[DataProvider('unknownNames')]
	public function testACopyTheServerDoesNotKnowYetIsFoundAgain(string $name, ?string $before): void {
		if ($before !== null) {
			$this->folder->newFile(self::COPY, $before);
		}
		$path = $this->original->getStorage()->getLocalFile(dirname((string)$this->original->getInternalPath()) . '/' . $name);
		self::assertNotFalse(file_put_contents((string)$path, self::BYTES));

		$job = $this->place($this->crashed($this->verifiedJob($this->uid, $this->folder)));

		self::assertSame(Status::Published, $job->getStatusEnum());
		self::assertSame($this->folder->get($name)->getId(), $job->getOutputFileId());
		self::assertCount($before === null ? 2 : 3, $this->names());
	}

	/** @return iterable<string, array{0: string, 1: ?string}> */
	public static function unknownNames(): iterable {
		yield 'under its first name' => [self::COPY, null];
		yield 'under the next one' => ['Bescheid_redacted (2).pdf', 'notes of the user'];
	}

	/** @return iterable<string, array{0: string}> */
	public static function otherBytes(): iterable {
		yield 'the same size' => [strrev(self::BYTES)];
		yield 'the process died in the middle' => [substr(self::BYTES, 0, 20)];
	}

	#[DataProvider('otherBytes')]
	public function testAFileWithOtherBytesIsNotTheCopy(string $bytes): void {
		$other = $this->folder->newFile(self::COPY, $bytes)->getId();

		$job = $this->place($this->crashed($this->verifiedJob($this->uid, $this->folder)));

		self::assertSame(
			['Bescheid.pdf' => 'the original', 'Bescheid_redacted (2).pdf' => self::BYTES, self::COPY => $bytes],
			self::files($this->folder),
		);
		self::assertSame($other, $this->copy()->getId());
		self::assertSame([Status::Published, $this->folder->get('Bescheid_redacted (2).pdf')->getId()], [$job->getStatusEnum(), $job->getOutputFileId()]);
	}

	/** Nothing was redacted, so the original has the very bytes of the copy. */
	public function testTheOriginalIsNotItsOwnCopy(): void {
		$this->original->putContent(self::BYTES);

		$job = $this->place($this->crashed($this->verifiedJob($this->uid, $this->folder)));

		self::assertSame(['Bescheid.pdf', self::COPY], $this->names());
		self::assertSame([Status::Published, $this->copy()->getId()], [$job->getStatusEnum(), $job->getOutputFileId()]);
	}

	#[DataProvider('states')]
	public function testTheCopyOfAnotherJobIsNotTaken(Status $status): void {
		$other = $this->jobs->enqueue(4711, 'somebody else', 'etag', Mode::Redact, Lang::En);
		$this->hasOutput($this->store($other, $status, 0), $this->folder->newFile(self::COPY, self::BYTES));

		$job = $this->place($this->crashed($this->verifiedJob($this->uid, $this->folder)));

		self::assertSame(['Bescheid.pdf', 'Bescheid_redacted (2).pdf', self::COPY], $this->names());
		self::assertSame($this->folder->get('Bescheid_redacted (2).pdf')->getId(), $job->getOutputFileId());
	}

	/** At the first attempt the same bytes are a file of the user. */
	public function testAFirstAttemptLooksForNoCopy(): void {
		$this->folder->newFile(self::COPY, self::BYTES);

		$job = $this->place($this->verifiedJob($this->uid, $this->folder));

		self::assertSame(['Bescheid.pdf', 'Bescheid_redacted (2).pdf', self::COPY], $this->names());
		self::assertSame($this->folder->get('Bescheid_redacted (2).pdf')->getId(), $job->getOutputFileId());
	}

	/** @return iterable<string, array{0: bool}> */
	public static function endings(): iterable {
		yield 'the job ends' => [false];
		yield 'the job cannot be stored' => [true];
	}

	/** The same bytes do not prove that this app wrote the file: found again is not written. */
	#[DataProvider('endings')]
	public function testAFileFoundAgainStaysWhenItsJobEndsMeanwhile(bool $fails): void {
		$copy = $this->folder->newFile(self::COPY, self::BYTES);
		$before = [$copy->getId(), $copy->getPath(), $copy->getEtag()];
		$job = $this->crashed($this->verifiedJob($this->uid, $this->folder));
		$ends = $fails
			? function (): void { $this->clockFails = new \RuntimeException('no database'); }
			: fn () => $this->original->putContent('changed by the user');
		// The copy is read to compare its bytes: after the checks on the
		// original and before the job is stored.
		$this->listenTo(BeforeNodeReadEvent::class, function (BeforeNodeReadEvent $event) use (&$ends): void {
			if ($event->getNode()->getName() === self::COPY) {
				$this->turn($ends);
			}
		});

		$caught = null;
		$job = $this->place($job, $caught);

		self::assertNull($ends, 'the copy was never compared');
		self::assertSame($this->clockFails, $caught);
		self::assertSame($fails ? Status::Verified : Status::Stale, $job->getStatusEnum());
		self::assertNull($job->getOutputFileId());
		self::assertSame(['Bescheid.pdf', self::COPY], $this->names());
		self::assertSame($before, [$this->copy()->getId(), $this->copy()->getPath(), $this->copy()->getEtag()]);
		self::assertSame(self::BYTES, $this->copy()->getContent());
		self::assertSame([], $this->trashOf($this->uid));
		self::assertSame(['PII Redaction: copy stays, its job was not published'], $this->saidOfTheCopy());
	}

	public function testAFailedDeletionLeavesTheJobEnded(): void {
		$this->beforeDelete(static fn () => throw new AbortedEventException('/secret/path'));

		$job = $this->stale(null);

		self::assertSame([Status::Stale, Task::Purge], [$job->getStatusEnum(), $job->getTaskEnum()]);
		self::assertSame(self::BYTES, $this->copy()->getContent());
		// The server does not tell that a listener stopped the deletion.
		self::assertSame(['PII Redaction: copy of an ended job not deleted'], $this->saidOfTheCopy());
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

	/** Places the copy of a verified job; the new file and the log give the turns. */
	private function publish(?\Throwable &$caught = null): Job {
		$job = $this->verifiedJob($this->uid, $this->folder);
		// The next file that appears is the copy: the user acts right then,
		// after the original was checked and before the job is published.
		$this->listenTo(NodeCreatedEvent::class, function (): void {
			$this->turn($this->meanwhile);
		});
		$this->meanwhile ??= static fn () => null;
		$job = $this->place($job, $caught);
		self::assertNull($this->meanwhile, 'no copy was ever created');
		return $job;
	}

	private function place(Job $job, ?\Throwable &$caught = null): Job {
		try {
			$this->publisher()->publish($job);
		} catch (\RuntimeException $e) {
			$caught = $e;
		}
		return $this->jobs->find($job->getId());
	}

	/** $work runs before the copy of this app is deleted, not for other files. */
	private function beforeDelete(\Closure $work): void {
		$this->listenTo(BeforeNodeDeletedEvent::class, static function (BeforeNodeDeletedEvent $event) use ($work): void {
			if ($event->getNode()->getName() === self::COPY) {
				$work();
			}
		});
	}

	private function hasOutput(Job $job, File $file): void {
		$job->setOutputFileId($file->getId());
		$this->jobs->update($job);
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
}
