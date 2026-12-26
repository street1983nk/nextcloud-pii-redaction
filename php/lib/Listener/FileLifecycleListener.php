<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Listener;

use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCP\EventDispatcher\Event;
use OCP\EventDispatcher\IEventListener;
use OCP\Files\Events\Node\BeforeNodeDeletedEvent;
use OCP\Files\Events\Node\NodeDeletedEvent;
use OCP\Files\Events\Node\NodeWrittenEvent;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\Node;
use Psr\Log\LoggerInterface;

/**
 * Ends the open jobs of a file when the file changes under them (JOB-04).
 *
 * A write turns every open job on the file stale(original_changed); the
 * review would otherwise show a version that no longer exists. A deletion
 * cancels them as original_deleted, without a notification (the user did it
 * themselves). The copy this app writes has its own file id and touches no
 * job.
 *
 * The server sends two events for a deletion (measured, OriginalGoneTest).
 * Before it, the file ids are still readable, but it may yet be refused:
 * somebody reads a file in the folder, the storage says no, another app
 * aborts. After it, and only when it worked, nothing tells any more what was
 * in a folder, or that it was one. So the files are remembered by path at the
 * first event and their jobs end at the second one; the server hands both to
 * the same instance. Without a second event nothing ends here.
 *
 * A deleted folder is announced once, for itself and not for the files in it,
 * so the files with an open job are looked up below it. A share that is left
 * or withdrawn, a deleted user and a whole team folder that is deleted are not
 * announced at all. CleanupJob ends what is missed: with its next run when the
 * file is gone, with the retention when it is only out of reach.
 *
 * A file operation of the user must never fail because of this app: every
 * exception is logged with its class and swallowed.
 *
 * @template-implements IEventListener<NodeWrittenEvent|BeforeNodeDeletedEvent|NodeDeletedEvent>
 */
final class FileLifecycleListener implements IEventListener {
	/** @var array<string, list<int>> the files of an announced deletion, by the path of its node */
	private array $announced = [];

	public function __construct(
		private JobMapper $jobs,
		private JobService $service,
		private FileAccess $files,
		private LoggerInterface $logger,
	) {
	}

	public function handle(Event $event): void {
		try {
			if ($event instanceof NodeWrittenEvent) {
				$node = $event->getNode();
				if ($node instanceof File) {
					$this->endJobs($node->getId(), false);
				}
			} elseif ($event instanceof BeforeNodeDeletedEvent) {
				$this->remember($event->getNode());
			} elseif ($event instanceof NodeDeletedEvent) {
				$this->endAnnounced($event->getNode()->getPath());
			}
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: file event not handled', ['class' => $e::class]);
		}
	}

	private function remember(Node $node): void {
		$path = $node->getPath();
		// Of an earlier attempt that was refused: what it found may be moved.
		unset($this->announced[$path]);
		$fileIds = $node instanceof Folder ? $this->openFilesBelow($node) : [$node->getId()];
		if ($fileIds !== []) {
			$this->announced[$path] = $fileIds;
		}
	}

	/**
	 * Every folder a user deletes comes by here, almost always for nothing:
	 * without an open job this is one query.
	 *
	 * @return list<int>
	 */
	private function openFilesBelow(Folder $folder): array {
		$fileIds = $this->jobs->openFileIds();
		return $fileIds === [] ? [] : $this->files->filesBelow($folder, $fileIds);
	}

	/** Every file for itself: one that fails keeps none of the others open. */
	private function endAnnounced(string $path): void {
		$fileIds = $this->announced[$path] ?? [];
		unset($this->announced[$path]);
		foreach ($fileIds as $fileId) {
			try {
				$this->endJobs($fileId, true);
			} catch (\Throwable $e) {
				$this->logger->warning('PII Redaction: file event not handled', ['fileId' => $fileId, 'class' => $e::class]);
			}
		}
	}

	private function endJobs(int $fileId, bool $deleted): void {
		if ($fileId <= 0) {
			return;
		}
		foreach ($this->jobs->findOpenByFile($fileId) as $job) {
			try {
				if ($deleted) {
					$this->service->toCancelled($job, Reason::OriginalDeleted);
				} else {
					$this->service->toStale($job);
				}
			} catch (\Throwable $e) {
				$this->logger->warning('PII Redaction: job not ended after a file event', ['jobId' => $job->getId(), 'class' => $e::class]);
			}
		}
	}
}
