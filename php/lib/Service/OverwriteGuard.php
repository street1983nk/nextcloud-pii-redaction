<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCP\Files\File;
use OCP\Files\ISetupManager;
use OCP\Files\NotPermittedException;
use OCP\Util;

/**
 * Keeps the write of a copy from replacing a file of the user.
 *
 * Between the choice of a free name and the write somebody else may create a
 * file of that name, and the server would write over it. The server looks
 * whether the file exists, tells the hooks of OC_Filesystem and writes under
 * one lock, and a hook may stop it. So this class listens: a write without a
 * create before it means that the file is already there, and is stopped. The
 * signal update would say the same, but newer servers drop it.
 *
 * The server sends the hooks only for paths below the user folder it set up
 * first in this process. Cron clears that after every job, other callers do
 * not. hears() asks before anything is written: opening the original sends the
 * signal read under the same condition, for the same folder. Without that
 * proof there is no write, looking a second time would only make the gap
 * smaller. startOver() lets the server set up the files anew, which it offers
 * since Nextcloud 34.
 *
 * Hooks are connected by class name, once in a process, so what they need to
 * know is static. It is only set during a call of this class, and once the
 * server has closed the stream of the copy a write is no longer ours: whoever
 * hears of the new file may change it.
 */
final class OverwriteGuard {
	private const USER_FOLDER = '#^/[^/]+/files(?=/)#';

	/** The file this process is at, as the hooks name it. */
	private static ?string $path = null;
	/** @var resource|null what is being written; null while only listening */
	private static $content = null;
	private static bool $heard = false;
	private static bool $created = false;
	private static bool $began = false;
	private static bool $stopped = false;

	public function __construct(
		private ?ISetupManager $setupManager = null,
	) {
	}

	/** Whether a write next to this file would be guarded. */
	public function hears(File $file): bool {
		$this->listen($file->getPath());
		try {
			$stream = $file->fopen('rb');
			if (is_resource($stream)) {
				fclose($stream);
			}
			return self::$heard;
		} finally {
			self::$path = null;
		}
	}

	/** Lets the server set up the files of the next user anew; false when it cannot. */
	public function startOver(): bool {
		if ($this->setupManager === null) {
			return false;
		}
		$this->setupManager->tearDown();
		return true;
	}

	/**
	 * Runs $write, which creates the file $path from the stream $content.
	 * Null when there is a file of that name already; it stays as it is, and
	 * the server has neither read nor closed the stream.
	 *
	 * @param resource $content
	 * @param \Closure(): File $write
	 * @return array{0: File, 1: bool}|null the file, and whether the guard was asked
	 */
	public function create(string $path, $content, \Closure $write): ?array {
		$this->listen($path);
		self::$content = $content;
		try {
			return [$write(), self::$heard];
		} catch (NotPermittedException $e) {
			return self::$stopped ? null : throw $e;
		} finally {
			// A listener may have written its own file of that name before.
			// Only our write takes something from the stream.
			self::$began = self::$began && (!is_resource($content) || ftell($content) > 0);
			self::$path = null;
			self::$content = null;
		}
	}

	/**
	 * Whether the server went on to write the file of the last create(), which
	 * did not exist until then. After a failure it may hold a part.
	 */
	public function began(): bool {
		return self::$began;
	}

	private function listen(string $path): void {
		foreach (['read' => 'onRead', 'create' => 'onCreate', 'write' => 'onWrite'] as $signal => $slot) {
			Util::connectHook('OC_Filesystem', $signal, self::class, $slot);
		}
		self::$path = preg_replace(self::USER_FOLDER, '', $path);
		self::$heard = self::$created = self::$began = self::$stopped = false;
	}

	/** @param array<string, mixed> $arguments */
	public static function onRead(array $arguments): void {
		if (self::$content === null && self::isPath($arguments)) {
			self::$heard = true;
		}
	}

	/** @param array<string, mixed> $arguments */
	public static function onCreate(array $arguments): void {
		if (is_resource(self::$content) && self::isPath($arguments)) {
			self::$created = true;
		}
	}

	/** @param array<string, mixed> $arguments run is a reference: false stops the server */
	public static function onWrite(array $arguments): void {
		if (!is_resource(self::$content) || !self::isPath($arguments)) {
			return;
		}
		self::$heard = true;
		if (self::$created) {
			// For one write only.
			self::$created = false;
			self::$began = true;
			return;
		}
		self::$stopped = true;
		$arguments['run'] = false;
	}

	/** @param array<string, mixed> $arguments */
	private static function isPath(array $arguments): bool {
		return self::$path !== null && ($arguments['path'] ?? null) === self::$path;
	}
}
