<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Model\HintType;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Stage;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Subject;
use OCA\PiiRedaction\Model\Task;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/**
 * The closed lists, held against literal copies of 01-SKELETON.md: adding,
 * renaming or dropping a value turns this test red, so a change to a list is
 * always a deliberate one (the container speaks the same words).
 */
final class ModelTest extends TestCase {
	/**
	 * @param list<\BackedEnum> $cases
	 * @return list<string>
	 */
	private static function values(array $cases): array {
		return array_map(static fn (\BackedEnum $item): string => (string)$item->value, $cases);
	}

	public function testStatusIsTheClosedList(): void {
		self::assertSame(
			['queued', 'analyzing', 'review', 'submitted', 'approved', 'applying', 'verified', 'published', 'failed', 'stale', 'cancelled', 'expired', 'confirm'],
			self::values(Status::cases()),
		);
	}

	public function testReasonIsTheClosedList(): void {
		self::assertSame(
			['encrypted_pdf', 'unsupported_format', 'too_many_pages', 'out_of_memory', 'repeatedly_stuck', 'leak_detected', 'check_error', 'original_changed', 'original_deleted', 'target_not_writable', 'backend_state_lost', 'download_blocked', 'not_readable', 'render_failed', 'backend_unavailable', 'e2e_encrypted', 'encrypted_document', 'wrong_type', 'damaged', 'too_large', 'unsafe_content', 'signature_declined', 'render_timeout', 'protection_missing', 'protection_broken', 'too_many_conversions', 'index_failed', 'storage_full'],
			self::values(Reason::cases()),
		);
	}

	/**
	 * D-02-02: which reasons are refusals of the pre-check (no notification)
	 * and which are errors, as two literal lists. A new reason has to be put
	 * into one of them here, by hand. protection_missing (L-02-02) sits in
	 * the second list, so it notifies: owner decision of 2026-12-11 in task 2
	 * of plan 02-29, against the proposal of that plan. The cause sits on the
	 * host and only the administration can fix it. protection_broken (L-02-09)
	 * sits in the second list as well: an offered layer that cannot be loaded
	 * is an error of the host, not a verdict on the file (plan 02-31).
	 * too_many_conversions (L-02-11) sits in the second list too, but it
	 * never reaches toFailed: the refusal falls in start() before a job
	 * exists, so no notification can arise (plan 02-32). index_failed (phase 3,
	 * plan 03-08) sits in the second list: the index child of the container
	 * failed, an error of the run that notifies.
	 */
	public function testEveryReasonIsARefusalOfThePrecheckOrNot(): void {
		$refusals = array_values(array_filter(Reason::cases(), static fn (Reason $r): bool => $r->isPrecheckRefusal()));
		$others = array_values(array_filter(Reason::cases(), static fn (Reason $r): bool => !$r->isPrecheckRefusal()));

		self::assertSame(
			['encrypted_pdf', 'unsupported_format', 'too_many_pages', 'encrypted_document', 'wrong_type', 'damaged', 'too_large', 'unsafe_content'],
			self::values($refusals),
		);
		self::assertSame(
			['out_of_memory', 'repeatedly_stuck', 'leak_detected', 'check_error', 'original_changed', 'original_deleted', 'target_not_writable', 'backend_state_lost', 'download_blocked', 'not_readable', 'render_failed', 'backend_unavailable', 'e2e_encrypted', 'signature_declined', 'render_timeout', 'protection_missing', 'protection_broken', 'too_many_conversions', 'index_failed', 'storage_full'],
			self::values($others),
		);
	}

	public function testTheSmallListsAreClosed(): void {
		self::assertSame(['waiting', 'fetching', 'checking', 'converting', 'rendering', 'indexing', 'reading_images', 'done'], self::values(Stage::cases()));
		self::assertSame(['analyze', 'apply', 'purge'], self::values(Task::cases()));
		self::assertSame(['redact', 'pseudonymize'], self::values(Mode::cases()));
		self::assertSame(['review_ready', 'job_failed', 'job_stale', 'copy_created'], self::values(Subject::cases()));
		self::assertSame(['de', 'en', 'fr'], self::values(Lang::cases()));
	}

	/**
	 * The hint words of phase 3 (D-03-01), in the order of HintType in
	 * backend/src/pii_redaction_backend/index/model.py.
	 */
	public function testHintTypeIsTheClosedList(): void {
		self::assertSame(
			['offpage_text', 'invisible_text', 'transparent_text', 'white_text', 'covered_text', 'tiny_text', 'hidden_layer', 'actualtext_differs', 'annotation_text', 'form_field', 'attachment', 'older_revision', 'bookmarks', 'document_properties', 'xmp_metadata', 'hidden_text', 'unused_header_footer', 'comments', 'tracked_changes', 'embedded_object', 'alt_text', 'field_code', 'hidden_part', 'image_text_ocr', 'image_text_unread', 'ocr_low_resolution'],
			self::values(HintType::cases()),
		);
	}

	public function testTheJobEventActionsAreClosed(): void {
		foreach (['placeholder_requested', 'signature_notice', 'signature_confirmed', 'macros_removed', 'external_links_removed', 'owner_protection_dropped', 'hints_acknowledged', 'confirm', 'review_ready'] as $action) {
			self::assertTrue(JobEventMapper::isAllowedAction($action), $action);
		}
		foreach (['signature_noticed', '', 'Signature_notice', 'macros removed'] as $action) {
			self::assertFalse(JobEventMapper::isAllowedAction($action), $action);
		}
	}

	public function testAnUnknownWordIsNoValue(): void {
		self::assertNull(Status::tryFrom('unknown'));
		self::assertNull(Reason::tryFrom('unknown'));
		self::assertNull(Stage::tryFrom('unknown'));
		self::assertNull(Task::tryFrom('unknown'));
		self::assertNull(Mode::tryFrom('unknown'));
		self::assertNull(Subject::tryFrom('unknown'));
		self::assertNull(Lang::tryFrom('unknown'));
		self::assertNull(HintType::tryFrom('unknown'));
		self::assertNull(HintType::tryFrom('White_Text'));
	}

	public function testTerminalAndOpenStates(): void {
		$terminal = array_values(array_filter(Status::cases(), static fn (Status $s): bool => $s->isTerminal()));
		$open = array_values(array_filter(Status::cases(), static fn (Status $s): bool => $s->isOpen()));

		self::assertSame(['published', 'failed', 'stale', 'cancelled', 'expired'], self::values($terminal));
		self::assertSame(['queued', 'analyzing', 'review', 'approved', 'applying', 'verified', 'confirm'], self::values($open));
		self::assertTrue(Status::Confirm->isOpen());
		self::assertFalse(Status::Confirm->isTerminal());
		self::assertContains('confirm', Status::openValues());
		self::assertSame(self::values($open), Status::openValues());
	}

	/**
	 * @return iterable<string, array{string, Lang}>
	 */
	public static function languageCodes(): iterable {
		yield 'de' => ['de', Lang::De];
		yield 'de_DE' => ['de_DE', Lang::De];
		yield 'fr' => ['fr', Lang::Fr];
		yield 'fr_FR' => ['fr_FR', Lang::Fr];
		yield 'en' => ['en', Lang::En];
		yield 'es' => ['es', Lang::En];
	}

	#[DataProvider('languageCodes')]
	public function testALanguageCodeMapsToOneOfThree(string $code, Lang $expected): void {
		self::assertSame($expected, Lang::fromLanguageCode($code));
	}

	/**
	 * The column lengths of the migration (Version000100Date20261107000000).
	 *
	 * @return iterable<string, array{list<\BackedEnum>, int}>
	 */
	public static function columnLengths(): iterable {
		yield 'reason' => [Reason::cases(), 32];
		yield 'status' => [Status::cases(), 16];
		yield 'stage' => [Stage::cases(), 16];
		yield 'task' => [Task::cases(), 16];
		yield 'mode' => [Mode::cases(), 16];
		yield 'lang' => [Lang::cases(), 8];
		yield 'event action (status)' => [Status::cases(), 32];
		yield 'event action (subject)' => [Subject::cases(), 32];
	}

	/**
	 * @param list<\BackedEnum> $cases
	 */
	#[DataProvider('columnLengths')]
	public function testEveryValueFitsItsColumn(array $cases, int $length): void {
		foreach (self::values($cases) as $value) {
			self::assertLessThanOrEqual($length, strlen($value), $value);
		}
	}
}
