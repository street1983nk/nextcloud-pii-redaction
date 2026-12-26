<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCA\PiiRedaction\Model\Recheck;
use OCP\AppFramework\Db\TTransactional;
use OCP\Files\Cache\ICacheEntry;
use OCP\Files\Cache\IFileAccess;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\IRootFolder;
use OCP\Files\Node;
use OCP\Files\NotFoundException;
use OCP\Files\Storage\ISharedStorage;
use OCP\IDBConnection;
use Psr\Log\LoggerInterface;

/**
 * The one place that asks whether a user may read a file (taken over from
 * Audio & Video Search, sharpened for PII Redaction).
 *
 * Start, status, review page, page image, placeholder, gateway and publishing
 * all ask recheck() here on every request; nothing remembers a permission.
 * backend/tests/test_php_gates.py holds the node lookup by id to this file
 * (rule 4) and the recheck call to every route (rule 12).
 *
 * There is no answer "reachable, but closed": the ACL wrapper of groupfolders
 * hides a node entirely, and then the lookup answers what it answers for a
 * file that does not exist. Both become Recheck::Missing.
 *
 * The download block fails closed (orchestrator decision 6): a share without
 * download permission, a share with hidden download and any exception while
 * asking count as blocked. There is no exception for the server setting that
 * allows viewing without download: this app hands the content to a program,
 * which is a download in all but name.
 *
 * End-to-end encryption is judged at the folders above a file (JOB-05,
 * RESEARCH Pitfall 5): the E2E app marks the folder, and the server only ever
 * holds cipher text below it. A file of its own with the encrypted flag is
 * server side encryption, which Nextcloud decrypts on the fly; such a file is
 * not refused. The walk stops at the user folder and fails closed.
 */
final class FileAccess {
	use TTransactional;

	/** Deeper than any real tree; a longer walk is treated as E2E (fail closed). */
	private const MAX_FOLDER_DEPTH = 256;
	/** Ids in one question: Oracle takes no longer list. */
	private const IDS_PER_QUERY = 1000;
	/** Before a missing file is asked for again. */
	private const SECOND_LOOK_SECONDS = 2;
	/** The user folder, /<uid>/files: the walk ends there. */
	private const USER_FOLDER = '#^/[^/]+/files$#D';

	public function __construct(
		private IRootFolder $rootFolder,
		private ReaderContext $readerContext,
		private LoggerInterface $logger,
		private IFileAccess $fileCache,
		private IDBConnection $db,
	) {
	}

	/**
	 * The file behind $fileId in the tree of $userFolder, or null when it does
	 * not exist there, is not a file, or is not readable for that user.
	 */
	public static function readableFile(Folder $userFolder, int $fileId): ?File {
		if ($fileId <= 0) {
			return null;
		}

		return self::readableNode($userFolder->getFirstNodeById($fileId));
	}

	/**
	 * The same question for a node the caller already holds.
	 */
	public static function readableNode(?Node $node): ?File {
		if (!$node instanceof File) {
			return null;
		}

		return $node->isReadable() ? $node : null;
	}

	/**
	 * Which of these files go away together with $folder, for all users: those
	 * the file cache has below it on the same storage. A share or an external
	 * storage mounted into the folder is only taken out of it, its files live
	 * on; they have another storage or another path there.
	 *
	 * @param list<int> $fileIds
	 * @return list<int>
	 */
	public function filesBelow(Folder $folder, array $fileIds): array {
		$folderId = $folder->getId();
		$entries = $this->cached([$folderId, ...$fileIds]);
		$top = $entries[$folderId] ?? null;
		if ($top === null) {
			throw new NotFoundException('the folder is not in the file cache');
		}
		$below = $top->getPath() . '/';
		return array_values(array_filter($fileIds, static function (int $id) use ($entries, $top, $below): bool {
			$entry = $entries[$id] ?? null;
			return $entry !== null && $entry->getStorageId() === $top->getStorageId() && str_starts_with($entry->getPath(), $below);
		}));
	}

	/**
	 * Which of these files the server no longer has, for any user. The trash
	 * bin still has a file. Throws when that cannot be said for all of them.
	 *
	 * Only what is missing twice is gone. With a file cache spread over shards
	 * the row of a moved file is nowhere for a moment, and a replica may lag
	 * behind; inside a transaction the server asks the primary database.
	 *
	 * @param list<int> $fileIds
	 * @return list<int>
	 */
	public function gone(array $fileIds): array {
		$missing = $this->missing($fileIds);
		if ($missing === []) {
			return [];
		}
		sleep(self::SECOND_LOOK_SECONDS);
		return $this->atomic(fn (): array => $this->missing($missing), $this->db);
	}

	/**
	 * @param list<int> $fileIds
	 * @return list<int>
	 */
	private function missing(array $fileIds): array {
		$entries = $this->cached($fileIds);
		return array_values(array_filter($fileIds, static fn (int $id): bool => !isset($entries[$id])));
	}

	/**
	 * @param list<int> $fileIds
	 * @return array<int, ICacheEntry> by file id, without those the file cache does not have
	 */
	private function cached(array $fileIds): array {
		$entries = [];
		foreach (array_chunk($fileIds, self::IDS_PER_QUERY) as $ids) {
			$entries += $this->fileCache->getByFileIds($ids);
		}
		return $entries;
	}

	/**
	 * True when the node lies in a share that forbids downloading, and true
	 * whenever that cannot be decided.
	 */
	public function downloadBlocked(Node $node): bool {
		try {
			$storage = $node->getStorage();
			if (!$storage->instanceOfStorage(ISharedStorage::class)) {
				return false;
			}
			/** @var ISharedStorage $storage */
			$share = $storage->getShare();
			if ($share->getHideDownload()) {
				return true;
			}
			return $share->getAttributes()?->getAttribute('permissions', 'download') === false;
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: download permission unclear, treated as blocked', ['class' => $e::class]);
			return true;
		}
	}

	/**
	 * True when a folder above $node carries the E2E flag, and true whenever
	 * that cannot be decided. Only folders count: the flag on the file itself
	 * is server side encryption (Pitfall 5). The end-to-end encryption app
	 * asks the same flag on folders.
	 */
	public function inE2eFolder(Node $node): bool {
		try {
			$current = $node;
			for ($depth = 0; $depth < self::MAX_FOLDER_DEPTH; $depth++) {
				$parent = $current->getParent();
				$path = $parent->getPath();
				if ($path === '' || $path === '/' || preg_match(self::USER_FOLDER, $path) === 1) {
					return false;
				}
				if ($parent instanceof Folder && $parent->isEncrypted()) {
					return true;
				}
				$current = $parent;
			}
			return true;
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: encryption of the folder unclear, treated as end-to-end', ['class' => $e::class]);
			return true;
		}
	}

	/**
	 * Readable, not blocked and still the version of the job, asked as $uid.
	 */
	public function recheck(string $uid, int $fileId, string $etag): Recheck {
		[$verdict, $file] = $this->recheckForStart($uid, $fileId);
		if ($verdict !== Recheck::Ok || $file === null) {
			return $verdict;
		}
		try {
			return $file->getEtag() === $etag ? Recheck::Ok : Recheck::Changed;
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: etag not readable, treated as missing', ['fileId' => $fileId, 'class' => $e::class]);
			return Recheck::Missing;
		}
	}

	/**
	 * The check before a job exists: readable and not blocked, no etag yet.
	 * Returns the file for etag and mime only when the answer is Ok.
	 *
	 * @return array{0: Recheck, 1: ?File}
	 */
	public function recheckForStart(string $uid, int $fileId): array {
		$file = $this->resolve($uid, $fileId);
		if ($file === null) {
			return [Recheck::Missing, null];
		}
		$blocked = $this->readerContext->actAs($uid, fn (): bool => $this->downloadBlocked($file));
		if ($blocked) {
			return [Recheck::DownloadBlocked, null];
		}
		return [Recheck::Ok, $file];
	}

	/**
	 * The readable file behind $fileId for $uid, or null. Every exception is
	 * "not there": nothing about the file leaks through an error.
	 */
	public function resolve(string $uid, int $fileId): ?File {
		try {
			return $this->readerContext->actAs(
				$uid,
				fn (): ?File => self::readableFile($this->rootFolder->getUserFolder($uid), $fileId),
			);
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: file lookup failed, treated as missing', ['fileId' => $fileId, 'class' => $e::class]);
			return null;
		}
	}
}
