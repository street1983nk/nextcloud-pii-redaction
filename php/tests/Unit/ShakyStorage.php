<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use Icewind\Streams\CallbackWrapper;
use OC\Files\Mount\MountPoint;
use OC\Files\Storage\FailedStorage;
use OC\Files\Storage\Temporary;
use OC\Files\Stream\Quota;
use OCP\Files\Config\IMountProvider;
use OCP\Files\FileInfo;
use OCP\Files\Storage\IStorageFactory;
use OCP\Files\StorageNotAvailableException;
use OCP\IUser;

/**
 * An external storage of one user, mounted by RealFiles::newExternalFolder(),
 * with the troubles of a real one: away, full, or failing in the middle.
 */
final class ShakyStorage extends Temporary implements IMountProvider {
	/** The server puts FailedStorage in the place of a storage it cannot reach. */
	public bool $away = false;
	/** How many bytes the next writes still take, as a full disk or a quota does. */
	public ?int $room = null;
	/** The same, but the storage says that it took everything. */
	public ?int $silently = null;
	/** Thrown when a file is opened for writing. */
	public ?\Throwable $fails = null;
	/** Thrown when a written file is closed, with its bytes in it. */
	public ?\Throwable $breaks = null;
	/** The name of a file that nobody can open for reading. */
	public ?string $unreadable = null;
	/** @var int|float|\Closure(): (int|float) what it says about the free space */
	public int|float|\Closure $free = FileInfo::SPACE_UNKNOWN;

	private string $uid;

	/** @param array{uid: string} $parameters */
	public function __construct(array $parameters = []) {
		$this->uid = $parameters['uid'];
		parent::__construct();
	}

	public function getMountsForUser(IUser $user, IStorageFactory $loader): array {
		if ($user->getUID() !== $this->uid) {
			return [];
		}
		// A real one is built anew for every mount and asks for its owner then.
		$this->owner = null;
		$storage = $this->away ? new FailedStorage(['exception' => new StorageNotAvailableException('/secret/share')]) : $this;
		return [new MountPoint($storage, "/{$this->uid}/files/NAS", null, $loader)];
	}

	public function free_space(string $path): int|float|false {
		return $this->free instanceof \Closure ? ($this->free)() : $this->free;
	}

	public function fopen(string $path, string $mode) {
		if (str_starts_with($mode, 'r')) {
			return basename($path) === $this->unreadable ? false : parent::fopen($path, $mode);
		}
		if ($this->fails !== null) {
			throw $this->fails;
		}
		$stream = parent::fopen($path, $mode);
		if (is_resource($stream) && $this->silently !== null) {
			stream_filter_register('pii.cut', CuttingFilter::class);
			stream_filter_append($stream, 'pii.cut', STREAM_FILTER_WRITE, $this->silently);
		}
		if (is_resource($stream) && $this->breaks !== null) {
			$stream = CallbackWrapper::wrap($stream, null, null, fn () => throw $this->breaks);
		}
		return is_resource($stream) && $this->room !== null ? Quota::wrap($stream, $this->room) : $stream;
	}
}

/** Lets the first bytes through and swallows the rest. */
final class CuttingFilter extends \php_user_filter {
	private int $passed = 0;

	public function filter($in, $out, &$consumed, bool $closing): int {
		while ($bucket = stream_bucket_make_writeable($in)) {
			$consumed += $bucket->datalen;
			$bucket->data = substr($bucket->data, 0, max(0, (int)$this->params - $this->passed));
			$this->passed += strlen($bucket->data);
			stream_bucket_append($out, $bucket);
		}
		return PSFS_PASS_ON;
	}
}
