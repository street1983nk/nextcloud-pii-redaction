<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Model;

/**
 * The closed list of reasons for failed, stale and cancelled jobs, stored in
 * pii_jobs.reason (32 characters). No path, name or message ever fits in
 * here, which is the point: the reason is a word from this list or null.
 */
enum Reason: string {
	case EncryptedPdf = 'encrypted_pdf';
	case UnsupportedFormat = 'unsupported_format';
	case TooManyPages = 'too_many_pages';
	case OutOfMemory = 'out_of_memory';
	case RepeatedlyStuck = 'repeatedly_stuck';
	case LeakDetected = 'leak_detected';
	case CheckError = 'check_error';
	case OriginalChanged = 'original_changed';
	case OriginalDeleted = 'original_deleted';
	case TargetNotWritable = 'target_not_writable';
	case BackendStateLost = 'backend_state_lost';
	case DownloadBlocked = 'download_blocked';
	case NotReadable = 'not_readable';
	case RenderFailed = 'render_failed';
	case BackendUnavailable = 'backend_unavailable';
	// Phase 2 (JOB-05): refusals of the pre-check and of the user.
	case E2eEncrypted = 'e2e_encrypted';
	case EncryptedDocument = 'encrypted_document';
	case WrongType = 'wrong_type';
	case Damaged = 'damaged';
	case TooLarge = 'too_large';
	case UnsafeContent = 'unsafe_content';
	case SignatureDeclined = 'signature_declined';
	// Quick 261128-st4: soffice stopped by its wall clock or RLIMIT_CPU; an error, it notifies.
	case RenderTimeout = 'render_timeout';
	// L-02-02: seccomp or Landlock is missing, DOCX and ODT are refused (replaces D-02-11).
	case ProtectionMissing = 'protection_missing';

	/**
	 * True for the words the pre-check of the container answers for a file
	 * it refuses (the verdicts of intake/verdict.py; too_many_pages also
	 * after the conversion, D-02-08). Such a job fails without a
	 * notification: the file card names the reason (D-02-02, owner decision
	 * of 2026-11-18). Every other reason is an error and notifies; a new
	 * reason is an error until it is listed here.
	 *
	 * protection_missing (L-02-02) is listed here as the proposal of plan
	 * 02-29, so it does not notify. It is honestly the odd one out of this
	 * list: the verdict does fall before the download, but it is a verdict
	 * about the host and not about the file, while D-02-02 speaks of
	 * verdicts about the file. Without a notification the user reads the
	 * card only when he opens the review page himself, and only the
	 * administration can fix the cause. The owner decides this question in
	 * task 2 of plan 02-29; if the answer is "notify", the word leaves this
	 * list and moves to the second literal list in ModelTest.php.
	 */
	public function isPrecheckRefusal(): bool {
		return match ($this) {
			self::EncryptedPdf,
			self::EncryptedDocument,
			self::WrongType,
			self::Damaged,
			self::TooLarge,
			self::TooManyPages,
			self::UnsafeContent,
			self::UnsupportedFormat,
			// L-02-02: proposal of plan 02-29, the owner decides it in task 2.
			self::ProtectionMissing => true,
			default => false,
		};
	}
}
