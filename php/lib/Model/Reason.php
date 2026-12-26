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
	// It notifies (owner 2026-12-11), see isPrecheckRefusal() below.
	case ProtectionMissing = 'protection_missing';
	// L-02-09: angebotene Schutzschicht nicht ladbar (Kind-Exit 71), fail closed.
	case ProtectionBroken = 'protection_broken';
	// L-02-11: Grenze je Nutzer über offene Analyse-Aufträge plus beendete
	// render_timeout-Aufträge im Fenster, abgelehnt vor dem Auftrag.
	case TooManyConversions = 'too_many_conversions';
	// Phase 3: the index child failed; an error of the run, it notifies.
	case IndexFailed = 'index_failed';
	// Phase 4 (04-44): no room for the copy, neither the file nor the backend is wrong.
	case StorageFull = 'storage_full';

	/**
	 * True for the words the pre-check of the container answers for a file
	 * it refuses (the verdicts of intake/verdict.py; too_many_pages also
	 * after the conversion, D-02-08). Such a job fails without a
	 * notification: the file card names the reason (D-02-02, owner decision
	 * of 2026-11-18). Every other reason is an error and notifies; a new
	 * reason is an error until it is listed here.
	 *
	 * protection_missing (L-02-02) is deliberately NOT in this list, by the
	 * owner decision of 2026-12-11 ("benachrichtigen", task 2 of plan 02-29),
	 * although its verdict falls before the download like the ones above.
	 * The reason the owner gave: D-02-02 stays silent because the user can
	 * fix the cause himself; here the cause sits on the host and only the
	 * administration can fix it, so the job must not lie around silently.
	 * The case only happens on a wrongly set up host, not in normal
	 * operation. It therefore notifies with the existing job_failed text;
	 * plan 02-31 decides the related case protection_broken the same way.
	 *
	 * protection_broken (L-02-09) is NOT in this list either: a protection
	 * layer was offered but could not be loaded in the child (exit 71). That
	 * is an error of the host, not a verdict on the file, so the job notifies
	 * with job_failed as before and stays fail closed for every format.
	 *
	 * too_many_conversions (L-02-11) is NOT in this list because it never
	 * reaches toFailed at all: the refusal falls in JobService::start()
	 * before a job is created, so no job fails and no notification arises.
	 * The word only travels in the refused start answer, as a start toast.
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
			self::UnsupportedFormat => true,
			default => false,
		};
	}
}
