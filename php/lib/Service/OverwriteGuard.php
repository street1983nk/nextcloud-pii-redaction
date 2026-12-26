<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCP\Files\File;
use OCP\Files\ISetupManager;

/**
 * Keeps the write of a copy from replacing a file of the user. Empty so far:
 * the tests come first.
 */
final class OverwriteGuard {
	public function __construct(
		private ?ISetupManager $setupManager = null,
	) {
	}

	public function hears(File $file): bool {
		return false;
	}

	/** @param array<string, mixed> $arguments */
	public static function onRead(array $arguments): void {
	}

	/** @param array<string, mixed> $arguments */
	public static function onCreate(array $arguments): void {
	}

	/** @param array<string, mixed> $arguments */
	public static function onWrite(array $arguments): void {
	}
}
