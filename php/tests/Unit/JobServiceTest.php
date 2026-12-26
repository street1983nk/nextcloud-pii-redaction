<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use Doctrine\DBAL\Exception\RetryableException;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Stage;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\DB\QueryBuilder\IQueryBuilder;
use OCP\IDBConnection;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/**
 * Start, refusals, idempotence and every transition of JobService, against
 * the real database of the test instance (php.yml enables the app first).
 */
#[CoversClass(JobService::class)]
#[CoversClass(NotificationSender::class)]
final class JobServiceTest extends TestCase {
	use JobServiceFactory;

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
	}

	protected function tearDown(): void {
		$this->cleanTables();
		parent::tearDown();
	}

	private function started(): Job {
		$result = $this->service->start('alice', 42);
		self::assertNotNull($result['job']);
		return $result['job'];
	}

	private function reload(Job $job): Job {
		return $this->mapper->find($job->getId());
	}

	/** Claims the job like the container does: queued becomes analyzing. */
	private function claimed(): Job {
		$this->started();
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		return $claim['job'];
	}

	private function inReview(): Job {
		$job = $this->claimed();
		$this->service->toReview($job, 3, 992, 1403);
		return $this->reload($job);
	}

	public function testABackendThatIsNotReadyRefusesTheStart(): void {
		$this->backendReady = false;
		$result = $this->service->start('alice', 42);
		self::assertNull($result['job']);
		self::assertSame(Reason::BackendUnavailable, $result['reason']);
	}

	public function testAnUnreadableFileRefusesTheStart(): void {
		$this->readable = false;
		self::assertSame(Reason::NotReadable, $this->service->start('alice', 42)['reason']);
		self::assertSame(Reason::NotReadable, $this->service->start('bob', 42)['reason']);
		self::assertSame(Reason::NotReadable, $this->service->start('alice', 7)['reason']);
	}

	public function testADownloadBlockRefusesTheStart(): void {
		$this->downloadAllowed = false;
		self::assertSame(Reason::DownloadBlocked, $this->service->start('alice', 42)['reason']);
	}

	public function testAnotherFormatRefusesTheStart(): void {
		$this->mime = 'image/png';
		self::assertSame(Reason::UnsupportedFormat, $this->service->start('alice', 42)['reason']);
	}

	public function testAFileInAnE2eFolderRefusesTheStartWithoutANotification(): void {
		$this->parentEncrypted = true;
		$result = $this->service->start('alice', 42);
		self::assertNull($result['job']);
		self::assertSame(Reason::E2eEncrypted, $result['reason']);
		self::assertSame([], $this->sent);
	}

	public function testAServerSideEncryptedFileStillStarts(): void {
		$this->fileEncrypted = true;
		self::assertTrue($this->service->start('alice', 42)['created']);
	}

	public function testDocxAndOdtAreAccepted(): void {
		$this->mime = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
		self::assertTrue($this->service->start('alice', 42)['created']);
		$this->etag = 'etag-2';
		$this->mime = 'application/vnd.oasis.opendocument.text';
		self::assertTrue($this->service->start('alice', 42)['created']);
	}

	public function testANewJobStoresIdsEtagModeAndLanguageOnly(): void {
		$result = $this->service->start('alice', 42);
		self::assertTrue($result['created']);
		self::assertNull($result['reason']);
		self::assertSame(0, $result['ahead']);

		$job = $this->reload($result['job']);
		self::assertSame(42, $job->getFileId());
		self::assertSame('alice', $job->getInitiatorUid());
		self::assertSame('etag-1', $job->getFileEtag());
		self::assertSame(Mode::Redact, $job->getModeEnum());
		self::assertSame(Lang::En, $job->getLangEnum());
		self::assertSame(Status::Queued, $job->getStatusEnum());
		self::assertSame([Status::Queued->value], $this->actions($job->getId()));
	}

	public function testASecondStartReturnsTheOpenJob(): void {
		$first = $this->service->start('alice', 42);
		$second = $this->service->start('alice', 42);

		self::assertFalse($second['created']);
		self::assertSame($first['job']?->getId(), $second['job']?->getId());
		self::assertSame([Status::Queued->value], $this->actions($first['job']->getId()));
	}

	public function testAChangedEtagStartsANewJob(): void {
		$first = $this->service->start('alice', 42);
		$this->etag = 'etag-2';
		$second = $this->service->start('alice', 42);

		self::assertTrue($second['created']);
		self::assertNotSame($first['job']?->getId(), $second['job']?->getId());
		self::assertSame(1, $second['ahead']);
	}

	// -- L-02-11: the limit per user on DOCX and ODT starts -----------------------------------

	private const DOCX = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

	/** A queued analyze job of $uid, straight in the table: it claims work right now. */
	private function openAnalyze(string $uid, int $fileId): void {
		$this->mapper->enqueue($fileId, $uid, 'etag-open-' . $fileId, Mode::Redact, Lang::En);
	}

	/** A job of $uid that ended as failed/$reason, with updated_at at $endedAt. */
	private function endedWith(string $uid, int $fileId, Reason $reason, int $endedAt): void {
		$job = $this->mapper->enqueue($fileId, $uid, 'etag-end-' . $fileId, Mode::Redact, Lang::En);
		$qb = $this->db->getQueryBuilder();
		$qb->update('pii_jobs')
			->set('status', $qb->createNamedParameter(Status::Failed->value))
			->set('reason', $qb->createNamedParameter($reason->value))
			->set('task', $qb->createNamedParameter(Task::Purge->value))
			->set('updated_at', $qb->createNamedParameter($endedAt, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($job->getId(), IQueryBuilder::PARAM_INT)));
		self::assertSame(1, $qb->executeStatement());
	}

	private function countJobs(): int {
		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('id'))->from('pii_jobs');
		$result = $qb->executeQuery();
		$count = $result->fetchOne();
		$result->closeCursor();
		return is_numeric($count) ? (int)$count : 0;
	}

	/**
	 * The table of the limit (L-02-11): the open analyze jobs of the starter
	 * plus their render_timeout endings of the last hour count as ONE sum of
	 * three. Columns: open jobs, timeouts inside the window, timeouts older
	 * than the window, endings with another reason, rows belong to another
	 * user, the mime of the start, and the expected refusal (null starts).
	 */
	public static function ownLoadCases(): iterable {
		yield 'a: two ended timeouts inside the window still start a DOCX' => [0, 2, 0, 0, false, self::DOCX, null];
		yield 'b: three ended timeouts inside the window refuse a DOCX' => [0, 3, 0, 0, false, self::DOCX, Reason::TooManyConversions];
		yield 'c: the batch start (Stapelstart): three OPEN analyze jobs refuse a DOCX although not one has ended' => [3, 0, 0, 0, false, self::DOCX, Reason::TooManyConversions];
		yield 'd: the sum counts: two open jobs plus one ended timeout refuse a DOCX' => [2, 1, 0, 0, false, self::DOCX, Reason::TooManyConversions];
		yield 'e: three ended timeouts leave a PDF start alone' => [0, 3, 0, 0, false, 'application/pdf', null];
		yield 'f: three timeouts older than the window still start a DOCX' => [0, 0, 3, 0, false, self::DOCX, null];
		yield 'g: three jobs of ANOTHER user still start a DOCX' => [3, 3, 0, 0, true, self::DOCX, null];
		yield 'h: three endings with another reason still start a DOCX' => [0, 0, 0, 3, false, self::DOCX, null];
	}

	#[DataProvider('ownLoadCases')]
	public function testTheLimitCountsOpenAndTimedOutJobsAsOneSum(int $open, int $recent, int $old, int $other, bool $foreign, string $mime, ?Reason $expected): void {
		$uid = $foreign ? 'bob' : 'alice';
		$fileId = 1000;
		for ($i = 0; $i < $open; $i++) {
			$this->openAnalyze($uid, $fileId++);
		}
		for ($i = 0; $i < $recent; $i++) {
			$this->endedWith($uid, $fileId++, Reason::RenderTimeout, $this->clock - 1800);
		}
		for ($i = 0; $i < $old; $i++) {
			// One second outside the window of 3600 s: gte($since) misses it.
			$this->endedWith($uid, $fileId++, Reason::RenderTimeout, $this->clock - 3601);
		}
		for ($i = 0; $i < $other; $i++) {
			$this->endedWith($uid, $fileId++, Reason::RenderFailed, $this->clock - 60);
		}
		$this->mime = $mime;

		$rows = $this->countJobs();
		$result = $this->service->start('alice', 42);

		if ($expected === null) {
			self::assertTrue($result['created']);
			self::assertNull($result['reason']);
			return;
		}
		self::assertNull($result['job']);
		self::assertSame($expected, $result['reason']);
		self::assertSame($rows, $this->countJobs(), 'a refused start must not create a job row');
		self::assertSame([], $this->sent);
	}

	/** i: the order at the gate: a running analysis on the same file wins over the limit. */
	public function testARunningAnalysisOnTheSameFileWinsOverTheLimit(): void {
		$this->mime = self::DOCX;
		$first = $this->service->start('alice', 42);
		self::assertTrue($first['created']);
		$this->openAnalyze('alice', 1000);
		$this->openAnalyze('alice', 1001);

		// Three own open jobs, but the click hits the file whose analysis
		// already runs: the running job answers (the more precise sentence
		// wins), not the limit.
		$second = $this->service->start('alice', 42);
		self::assertFalse($second['created']);
		self::assertNull($second['reason']);
		self::assertSame($first['job']?->getId(), $second['job']?->getId());

		// The same file with a changed etag is a new start and hits the limit.
		$this->etag = 'etag-2';
		self::assertSame(Reason::TooManyConversions, $this->service->start('alice', 42)['reason']);
	}

	public function testGermanUserLanguageGivesDe(): void {
		$this->languages['alice'] = 'de_DE';
		self::assertSame(Lang::De, $this->reload($this->started())->getLangEnum());
	}

	public function testFrenchUserLanguageGivesFr(): void {
		$this->languages['alice'] = 'fr';
		self::assertSame(Lang::Fr, $this->reload($this->started())->getLangEnum());
	}

	public function testReviewNotifiesAndReleasesTheSlot(): void {
		$job = $this->inReview();

		self::assertSame(Status::Review, $job->getStatusEnum());
		self::assertNull($job->getTaskEnum());
		self::assertSame(Stage::Done, $job->getStageEnum());
		self::assertSame(3, $job->getPagesTotal());
		self::assertSame(992, $job->getImageWidth());
		self::assertSame(0, $job->getAttempts());
		self::assertNull($job->getClaimToken());
		self::assertSame(['review_ready'], $this->subjects());
		self::assertSame('alice', $this->sent[0]['user']);
		self::assertSame('job:' . $job->getId(), $this->sent[0]['object']);

		// The slot is free again: a second job can be claimed at once.
		$this->etag = 'etag-2';
		$this->started();
		self::assertNotNull($this->mapper->claimNext());
	}

	public function testFailedNotifiesAndGoesToPurge(): void {
		$job = $this->claimed();
		$this->service->toFailed($job, Reason::RenderFailed);
		$job = $this->reload($job);

		self::assertSame(Status::Failed, $job->getStatusEnum());
		self::assertSame(Reason::RenderFailed, $job->getReasonEnum());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		self::assertSame(['job_failed'], $this->subjects());
	}

	/**
	 * The refusals of the pre-check, written out here on purpose: the test
	 * must not read the list the product reads (Reason::isPrecheckRefusal).
	 *
	 * @return iterable<string, array{string}>
	 */
	public static function precheckRefusals(): iterable {
		yield 'encrypted_pdf' => ['encrypted_pdf'];
		yield 'encrypted_document' => ['encrypted_document'];
		yield 'wrong_type' => ['wrong_type'];
		yield 'damaged' => ['damaged'];
		yield 'too_large' => ['too_large'];
		yield 'too_many_pages' => ['too_many_pages'];
		yield 'unsafe_content' => ['unsafe_content'];
		yield 'unsupported_format' => ['unsupported_format'];
	}

	#[DataProvider('precheckRefusals')]
	public function testARefusalOfThePrecheckFailsAndGoesToPurgeWithoutANotification(string $reason): void {
		$job = $this->claimed();
		$this->service->toFailed($job, Reason::from($reason));
		$job = $this->reload($job);

		self::assertSame(Status::Failed, $job->getStatusEnum());
		self::assertSame($reason, $job->getReason());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		self::assertNull($job->getClaimToken());
		self::assertSame(['queued', 'failed'], $this->actions($job->getId()));

		// Neither the transition nor a later reader of the job sends one.
		self::assertSame('failed', $this->service->view($job->getId(), 'alice')['status'] ?? null);
		$this->service->view($job->getId(), 'alice');
		self::assertSame([], $this->sent);
		self::assertSame(['queued', 'failed'], $this->actions($job->getId()));
		// And no older notification of the job stays behind.
		self::assertContains('job:' . $job->getId(), $this->dismissed);
	}

	/**
	 * The errors, written out as well: every one of them still notifies.
	 * protection_missing belongs here since the owner decision of 2026-12-11
	 * (L-02-02, plan 02-29): its verdict falls before the download like a
	 * refusal, but only the administration can fix the cause, so the user is
	 * told instead of finding the card by chance.
	 *
	 * @return iterable<string, array{string}>
	 */
	public static function errorReasons(): iterable {
		yield 'render_failed' => ['render_failed'];
		yield 'check_error' => ['check_error'];
		yield 'not_readable' => ['not_readable'];
		yield 'download_blocked' => ['download_blocked'];
		yield 'target_not_writable' => ['target_not_writable'];
		yield 'storage_full' => ['storage_full'];
		yield 'backend_unavailable' => ['backend_unavailable'];
		yield 'backend_state_lost' => ['backend_state_lost'];
		yield 'out_of_memory' => ['out_of_memory'];
		yield 'leak_detected' => ['leak_detected'];
		yield 'repeatedly_stuck' => ['repeatedly_stuck'];
		yield 'render_timeout' => ['render_timeout'];
		yield 'protection_missing' => ['protection_missing'];
	}

	#[DataProvider('errorReasons')]
	public function testAnErrorFailsGoesToPurgeAndNotifiesOnce(string $reason): void {
		$job = $this->claimed();
		$this->service->toFailed($job, Reason::from($reason));
		$job = $this->reload($job);

		self::assertSame(Status::Failed, $job->getStatusEnum());
		self::assertSame($reason, $job->getReason());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		self::assertSame(['queued', 'failed'], $this->actions($job->getId()));

		self::assertSame('failed', $this->service->view($job->getId(), 'alice')['status'] ?? null);
		self::assertSame(['job_failed'], $this->subjects());
		self::assertSame('alice', $this->sent[0]['user']);
		self::assertSame('job:' . $job->getId(), $this->sent[0]['object']);
	}

	public function testStaleNotifiesAndGoesToPurge(): void {
		$job = $this->started();
		$this->service->toStale($job);
		$job = $this->reload($job);

		self::assertSame(Status::Stale, $job->getStatusEnum());
		self::assertSame(Reason::OriginalChanged, $job->getReasonEnum());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		self::assertSame(['job_stale'], $this->subjects());
	}

	public function testCancelledSendsNothingAndRemovesOldNotifications(): void {
		$job = $this->inReview();
		$this->sent = [];
		$this->service->toCancelled($job, Reason::OriginalDeleted);
		$job = $this->reload($job);

		self::assertSame(Status::Cancelled, $job->getStatusEnum());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		self::assertSame([], $this->sent);
		self::assertContains('job:' . $job->getId(), $this->dismissed);
	}

	public function testThePlaceholderPathEndsPublishedWithCopyCreated(): void {
		$job = $this->inReview();
		$this->service->toApproved($job, 'alice');
		$job = $this->reload($job);
		self::assertSame(Status::Approved, $job->getStatusEnum());
		self::assertSame(Task::Apply, $job->getTaskEnum());

		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		self::assertSame(Status::Applying, $claim['job']->getStatusEnum());
		$this->service->toVerified($claim['job'], str_repeat('a', 64), 1234);
		$job = $this->reload($job);
		self::assertSame(Status::Verified, $job->getStatusEnum());
		self::assertSame(1234, $job->getOutputSize());

		$this->service->toPublished($job, 99);
		$job = $this->reload($job);
		self::assertSame(Status::Published, $job->getStatusEnum());
		self::assertSame(99, $job->getOutputFileId());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		self::assertSame(['review_ready', 'copy_created'], $this->subjects());
		self::assertSame(
			['queued', 'review', 'approved', 'verified', 'published'],
			$this->actions($job->getId()),
		);

		$this->service->toPurged($job);
		self::assertNull($this->reload($job)->getTaskEnum());
	}

	private function inConfirm(): Job {
		$job = $this->claimed();
		$this->service->toConfirm($job);
		return $this->reload($job);
	}

	public function testASignedFileWaitsForConfirmationWithoutANotification(): void {
		$job = $this->inConfirm();

		self::assertSame(Status::Confirm, $job->getStatusEnum());
		self::assertNull($job->getTaskEnum());
		self::assertNull($job->getStage());
		self::assertNull($job->getClaimToken());
		self::assertSame([], $this->sent);
		$actions = $this->actions($job->getId());
		self::assertContains('confirm', $actions);
		self::assertContains(JobEventMapper::ACTION_SIGNATURE_NOTICE, $actions);
		self::assertFalse($this->service->view($job->getId(), 'alice')['signatureConfirmed'] ?? true);
	}

	public function testConfirmOnlyFromAnalyzing(): void {
		$job = $this->started();
		$this->expectException(\LogicException::class);
		$this->service->toConfirm($job);
	}

	public function testAConfirmedSignatureSendsTheJobBackToTheQueue(): void {
		$job = $this->inConfirm();
		$this->service->confirmSignature($job, 'alice');
		$job = $this->reload($job);

		self::assertSame(Status::Queued, $job->getStatusEnum());
		self::assertSame(Task::Analyze, $job->getTaskEnum());
		self::assertSame(Stage::Waiting, $job->getStageEnum());
		self::assertContains(JobEventMapper::ACTION_SIGNATURE_CONFIRMED, $this->actions($job->getId()));
		self::assertTrue($this->service->view($job->getId(), 'alice')['signatureConfirmed'] ?? false);
		self::assertSame([], $this->sent);
	}

	public function testTheConfirmationOutlivesEveryLaterTransition(): void {
		$job = $this->inConfirm();
		$this->service->confirmSignature($job, 'alice');
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->toReview($claim['job'], 1, 100, 100);
		$this->service->toApproved($this->reload($job), 'alice');

		$view = $this->service->view($job->getId(), 'alice');
		self::assertSame('approved', $view['status'] ?? null);
		self::assertTrue($view['signatureConfirmed'] ?? false);
	}

	public function testOnlyTheInitiatorConfirms(): void {
		$job = $this->inConfirm();
		$this->expectException(\LogicException::class);
		$this->service->confirmSignature($job, 'bob');
	}

	public function testConfirmingOutsideConfirmThrows(): void {
		$job = $this->inReview();
		$this->expectException(\LogicException::class);
		$this->service->confirmSignature($job, 'alice');
	}

	public function testADeclinedSignatureCancelsWithoutANotification(): void {
		$job = $this->inConfirm();
		$this->service->declineSignature($job, 'alice');
		$job = $this->reload($job);

		self::assertSame(Status::Cancelled, $job->getStatusEnum());
		self::assertSame(Reason::SignatureDeclined, $job->getReasonEnum());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		self::assertSame([], $this->sent);
		self::assertContains('job:' . $job->getId(), $this->dismissed);
	}

	public function testOnlyTheInitiatorDeclines(): void {
		$job = $this->inConfirm();
		$this->expectException(\LogicException::class);
		$this->service->declineSignature($job, 'bob');
	}

	public function testAckFlagsWriteOneEventPerSetFlag(): void {
		$job = $this->claimed();
		$this->service->recordAckFlags($job, true, 0, false);
		$actions = $this->actions($job->getId());
		self::assertSame(1, count(array_keys($actions, JobEventMapper::ACTION_MACROS_REMOVED, true)));
		self::assertNotContains(JobEventMapper::ACTION_EXTERNAL_LINKS_REMOVED, $actions);
		self::assertNotContains(JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED, $actions);
		self::assertTrue($this->service->view($job->getId(), 'alice')['macrosRemoved'] ?? false);
		self::assertFalse($this->service->view($job->getId(), 'alice')['ownerProtectionDropped'] ?? true);

		$this->service->recordAckFlags($job, false, 3, true);
		$actions = $this->actions($job->getId());
		self::assertContains(JobEventMapper::ACTION_EXTERNAL_LINKS_REMOVED, $actions);
		self::assertContains(JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED, $actions);
	}

	public function testAPlainJobShowsNeitherNotice(): void {
		$job = $this->started();
		$view = $this->service->view($job->getId(), 'alice');
		self::assertFalse($view['macrosRemoved'] ?? true);
		self::assertFalse($view['signatureConfirmed'] ?? true);
		self::assertFalse($view['ownerProtectionDropped'] ?? true);
	}

	/**
	 * L-02-07: the view carries the lost owner protection, so the review page
	 * can say it. The field is nothing but the event of the job (D-02-10), and
	 * the log entry that JOB-05 asks for stays where it was.
	 */
	public function testTheOwnerProtectionNoticeFollowsItsEvent(): void {
		$job = $this->claimed();
		self::assertFalse($this->service->view($job->getId(), 'alice')['ownerProtectionDropped'] ?? true);

		$this->service->recordAckFlags($job, false, 0, true);

		$view = $this->service->view($job->getId(), 'alice');
		self::assertTrue($view['ownerProtectionDropped'] ?? false);
		// A PDF never reports removed macros: the two notices exclude each other
		// (runner.py:478-486, PDF sets the one flag, DOCX and ODT the others).
		self::assertFalse($view['macrosRemoved'] ?? true);
		// JOB-05: the event is in the log of the job, once.
		$actions = $this->actions($job->getId());
		self::assertSame(1, count(array_keys($actions, JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED, true)));
	}

	public function testTheOwnerProtectionNoticeStaysOffForAForeignUser(): void {
		$job = $this->claimed();
		$this->service->recordAckFlags($job, false, 0, true);

		// T-02-73: the field never leaves forMember, so bob learns nothing.
		self::assertNull($this->service->view($job->getId(), 'bob'));
	}

	// -- hints (plan 03-08) ------------------------------------------------------

	public function testRecordHintsStoresTheListInTheFormOfTheAck(): void {
		$job = $this->claimed();
		$hints = [
			['type' => 'hidden_layer', 'page' => 1, 'rect' => [100, 200, 300, 400], 'count' => 2],
			['type' => 'xmp_metadata', 'page' => null, 'rect' => null, 'count' => 1],
		];

		$this->service->recordHints($job, $hints);

		self::assertSame($hints, $this->hints->findForJob($job->getId()));
		self::assertSame(2, $this->hints->countForJob($job->getId()));
		self::assertSame($this->clock, $this->hints->latestCreatedAt($job->getId()));
	}

	public function testASecondRecordHintsReplacesTheList(): void {
		$job = $this->claimed();
		$this->service->recordHints($job, [
			['type' => 'white_text', 'page' => 1, 'rect' => null, 'count' => 1],
			['type' => 'tiny_text', 'page' => 1, 'rect' => null, 'count' => 1],
			['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 4],
		]);
		$this->clock += 60;
		$second = [['type' => 'attachment', 'page' => null, 'rect' => null, 'count' => 1]];

		$this->service->recordHints($job, $second);

		self::assertSame(1, $this->hints->countForJob($job->getId()));
		self::assertSame($second, $this->hints->findForJob($job->getId()));
		self::assertSame($this->clock, $this->hints->latestCreatedAt($job->getId()));
	}

	public function testAnEmptyListClearsTheHintsOfTheJobOnly(): void {
		$job = $this->claimed();
		$this->service->recordHints($job, [['type' => 'bookmarks', 'page' => null, 'rect' => null, 'count' => 3]]);
		// A row of another job stays where it is.
		$this->hints->insertForJob($job->getId() + 1000, [['type' => 'bookmarks', 'page' => null, 'rect' => null, 'count' => 3]], $this->clock);

		$this->service->recordHints($job, []);

		self::assertSame(0, $this->hints->countForJob($job->getId()));
		self::assertNull($this->hints->latestCreatedAt($job->getId()));
		self::assertSame(1, $this->hints->countForJob($job->getId() + 1000));
	}

	public function testTheMapperRefusesAWordOutsideHintType(): void {
		$job = $this->claimed();
		$this->service->recordHints($job, [['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 1]]);
		try {
			$this->hints->insertForJob($job->getId(), [['type' => 'Max Mustermann', 'page' => null, 'rect' => null, 'count' => 1]], $this->clock);
			self::fail('a word outside HintType was stored');
		} catch (\InvalidArgumentException) {
		}
		// Refused before the transaction: the old list is untouched.
		self::assertSame(1, $this->hints->countForJob($job->getId()));
	}

	public function testHintsAreAcknowledgedOnlyByAnAcknowledgmentOfTheCurrentList(): void {
		$job = $this->claimed();
		$id = $job->getId();
		// Without hints there is nothing to acknowledge.
		self::assertTrue($this->service->hintsAcknowledged($job));

		$this->service->recordHints($job, [['type' => 'white_text', 'page' => 1, 'rect' => null, 'count' => 1]]);
		self::assertFalse($this->service->hintsAcknowledged($job));

		$this->clock += 30;
		$this->events->record($id, 'alice', JobEventMapper::ACTION_HINTS_ACKNOWLEDGED);
		self::assertTrue($this->service->hintsAcknowledged($job));
		self::assertSame($this->clock, $this->events->lastActionAt($id, JobEventMapper::ACTION_HINTS_ACKNOWLEDGED));

		// A new analysis of the same job: the old acknowledgment stays in
		// the protocol but does not count for the new list.
		$this->clock += 30;
		$this->service->recordHints($job, [['type' => 'covered_text', 'page' => 1, 'rect' => null, 'count' => 1]]);
		self::assertFalse($this->service->hintsAcknowledged($job));
		self::assertContains(JobEventMapper::ACTION_HINTS_ACKNOWLEDGED, $this->actions($id));

		$this->clock += 30;
		$this->events->record($id, 'alice', JobEventMapper::ACTION_HINTS_ACKNOWLEDGED);
		self::assertTrue($this->service->hintsAcknowledged($job));
	}

	public function testTheViewCarriesHintsAndAcknowledgmentOnlyInReview(): void {
		$job = $this->claimed();
		$hint = ['type' => 'hidden_layer', 'page' => 1, 'rect' => [100, 200, 300, 400], 'count' => 2];
		$this->service->recordHints($job, [$hint]);
		$analyzing = $this->service->view($job->getId(), 'alice');
		self::assertNotNull($analyzing);
		self::assertSame([], $analyzing['hints']);
		self::assertFalse($analyzing['hintsAcknowledged']);

		$this->service->toReview($job, 3, 992, 1403);
		$review = $this->service->view($job->getId(), 'alice');
		self::assertNotNull($review);
		self::assertSame([$hint], $review['hints']);
		self::assertFalse($review['hintsAcknowledged']);

		$this->clock += 5;
		$this->service->acknowledgeHints($this->reload($job), 'alice');
		self::assertTrue($this->service->view($job->getId(), 'alice')['hintsAcknowledged'] ?? false);
	}

	public function testAcknowledgeHintsWritesOneEventPerList(): void {
		$job = $this->inReview();
		self::assertFalse($this->service->hasHints($job));
		$this->service->recordHints($job, [['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 1]]);
		self::assertTrue($this->service->hasHints($job));

		$this->service->acknowledgeHints($job, 'alice');
		$this->service->acknowledgeHints($job, 'alice');
		$count = static fn (array $actions): int => count(array_keys($actions, JobEventMapper::ACTION_HINTS_ACKNOWLEDGED, true));
		self::assertSame(1, $count($this->actions($job->getId())));

		$this->clock += 60;
		$this->service->recordHints($job, [['type' => 'attachment', 'page' => null, 'rect' => null, 'count' => 1]]);
		$this->service->acknowledgeHints($job, 'alice');
		self::assertSame(2, $count($this->actions($job->getId())));
	}

	/** The acknowledgment is a change of the job, so its retention starts anew; a second one is not. */
	public function testTheFirstAcknowledgmentOfAListIsAChange(): void {
		$job = $this->inReview();
		$this->service->recordHints($job, [['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 1]]);
		$before = $this->row($job->getId());

		$this->clock += 60;
		self::assertTrue($this->service->acknowledgeHints($this->reload($job), 'alice'));

		self::assertSame($this->clock, $this->reload($job)->getUpdatedAt());
		self::assertSame($before, [...$this->row($job->getId()), 'updated_at' => $before['updated_at']], 'only the age moved');
		$after = $this->row($job->getId());
		$this->clock += 60;
		self::assertTrue($this->service->acknowledgeHints($this->reload($job), 'alice'));
		self::assertSame($after, $this->row($job->getId()));
	}

	/** Two tabs, both read the job before either stored something. */
	public function testAnAcknowledgmentInASecondTabIsStoredOnce(): void {
		$job = $this->inReview();
		$this->service->recordHints($job, [['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 1]]);
		$this->clock += 60;
		$this->meanwhile = function () use ($job): void {
			self::assertTrue($this->service->acknowledgeHints($this->reload($job), 'alice'));
		};

		self::assertTrue($this->service->acknowledgeHints($this->reload($job), 'alice'));

		self::assertNull($this->meanwhile);
		self::assertCount(1, array_keys($this->actions($job->getId()), JobEventMapper::ACTION_HINTS_ACKNOWLEDGED, true));
	}

	public function testAcknowledgeHintsRefusesAnotherStateAndAnotherUser(): void {
		$job = $this->claimed();
		$this->service->recordHints($job, [['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 1]]);
		try {
			$this->service->acknowledgeHints($job, 'alice');
			self::fail('a job outside review took an acknowledgment');
		} catch (\LogicException) {
		}
		$this->service->toReview($job, 3, 992, 1403);
		try {
			$this->service->acknowledgeHints($this->reload($job), 'bob');
			self::fail('another user acknowledged the hints');
		} catch (\LogicException) {
		}
		self::assertNotContains(JobEventMapper::ACTION_HINTS_ACKNOWLEDGED, $this->actions($job->getId()));
	}

	public function testAnAcknowledgmentInTheSecondOfTheListCounts(): void {
		$job = $this->claimed();
		$this->service->recordHints($job, [['type' => 'form_field', 'page' => 1, 'rect' => null, 'count' => 1]]);
		// Plan 03-08: "not before" the list, so the same second counts.
		$this->events->record($job->getId(), 'alice', JobEventMapper::ACTION_HINTS_ACKNOWLEDGED);
		self::assertTrue($this->service->hintsAcknowledged($job));
	}

	public function testLastActionAtIsNullWithoutTheEventAndRefusesAForeignWord(): void {
		$job = $this->claimed();
		self::assertNull($this->events->lastActionAt($job->getId(), JobEventMapper::ACTION_HINTS_ACKNOWLEDGED));
		$this->expectException(\InvalidArgumentException::class);
		$this->events->lastActionAt($job->getId(), "x' OR '1'='1");
	}

	public function testHasActionRefusesAWordOutsideTheClosedLists(): void {
		$this->expectException(\InvalidArgumentException::class);
		$this->events->hasAction(1, "x' OR '1'='1");
	}

	public function testAForbiddenTransitionThrows(): void {
		$job = $this->started();
		$this->expectException(\LogicException::class);
		$this->service->toPublished($job, 99);
	}

	public function testAnEndStateCannotTurnStale(): void {
		$job = $this->claimed();
		$this->service->toFailed($job, Reason::RenderFailed);
		$this->expectException(\LogicException::class);
		$this->service->toStale($this->reload($job));
	}

	/**
	 * The ack of the container read the job while it was analyzing, then the
	 * file changed and the job ended as stale, and only now does the ack go on
	 * with its old copy of the row. The stale job has to stay stale, and the
	 * user must not be told that a review is ready. Whether the late step is
	 * refused with an exception or in silence is left open here.
	 */
	public function testALateReviewDoesNotReviveAJobThatWentStale(): void {
		$late = $this->claimed();
		$this->service->toStale($this->reload($late));
		self::assertSame(['job_stale'], $this->shownFor($late->getId()));

		try {
			$this->service->toReview($late, 3, 992, 1403);
		} catch (\LogicException) {
		}

		self::assertSame(
			['status' => Status::Stale, 'shown' => ['job_stale']],
			['status' => $this->reload($late)->getStatusEnum(), 'shown' => $this->shownFor($late->getId())],
		);
	}

	/** @return iterable<string, array{0: Status, 1: Status}> */
	public static function lateTransitions(): iterable {
		foreach ([Status::Published, Status::Failed, Status::Stale, Status::Cancelled, Status::Expired] as $end) {
			foreach ([Status::Review, Status::Confirm, Status::Queued, Status::Approved, Status::Verified, Status::Published, Status::Failed, Status::Stale, Status::Cancelled, Status::Expired] as $late) {
				yield "{$late->value} after {$end->value}" => [$end, $late];
			}
		}
	}

	/**
	 * Another process ended the job after the caller read it. Whatever the
	 * caller wants, the job stays ended and its working files stay on the
	 * list of the purge; nothing is recorded, sent or removed.
	 */
	#[DataProvider('lateTransitions')]
	public function testAnEndedJobStaysEndedAndIsStillPurged(Status $end, Status $late): void {
		$from = match ($late) {
			Status::Queued => Status::Confirm,
			Status::Approved => Status::Review,
			Status::Verified => Status::Applying,
			Status::Published => Status::Verified,
			default => Status::Analyzing,
		};
		$id = $this->claimed()->getId();
		$this->put($id, $from);
		$caller = $this->mapper->find($id);
		if ($end === Status::Published) {
			$this->put($id, Status::Verified);
		}
		$other = $this->mapper->find($id);
		if ($end === Status::Expired) {
			$this->clock += JobMapper::RETENTION;
		}
		self::assertTrue(match ($end) {
			Status::Published => $this->service->toPublished($other, 99),
			Status::Failed => $this->service->toFailed($other, Reason::CheckError),
			Status::Stale => $this->service->toStale($other),
			Status::Expired => $this->service->toExpired($other),
			default => $this->service->toCancelled($other, Reason::OriginalDeleted),
		});
		$row = $this->row($id);
		$actions = $this->actions($id);
		[$shown, $dismissed] = [$this->shown, $this->dismissed];

		// Long enough that the age of the job is no reason to refuse the end.
		$this->clock += JobMapper::RETENTION;
		self::assertFalse(match ($late) {
			Status::Review => $this->service->toReview($caller, 3, 992, 1403),
			Status::Confirm => $this->service->toConfirm($caller),
			Status::Queued => $this->service->confirmSignature($caller, 'alice'),
			Status::Approved => $this->service->toApproved($caller, 'alice'),
			Status::Verified => $this->service->toVerified($caller, str_repeat('a', 64), 10),
			Status::Published => $this->service->toPublished($caller, 98),
			Status::Failed => $this->service->toFailed($caller, Reason::Damaged),
			Status::Stale => $this->service->toStale($caller),
			Status::Expired => $this->service->toExpired($caller),
			default => $this->service->toCancelled($caller, Reason::OriginalDeleted),
		});

		self::assertSame($end->value, $row['status']);
		self::assertSame(Task::Purge->value, $row['task']);
		self::assertSame($row, $this->row($id));
		self::assertSame($actions, $this->actions($id));
		self::assertSame([$shown, $dismissed], [$this->shown, $this->dismissed]);
		$claim = $this->mapper->claimNext();
		self::assertSame([$id, Task::Purge], [$claim['job']->getId(), $claim['job']->getTaskEnum()]);
	}

	/** @return iterable<string, array{0: string, 1: Status, 2: Status}> */
	public static function lateSteps(): iterable {
		$steps = [
			'toReview' => Status::Analyzing,
			'toConfirm' => Status::Analyzing,
			'confirmSignature' => Status::Confirm,
			'declineSignature' => Status::Confirm,
			'toApproved' => Status::Review,
			'toVerified' => Status::Applying,
			'toPublished' => Status::Verified,
		];
		foreach ($steps as $step => $read) {
			foreach (Status::openValues() as $stored) {
				if ($stored !== $read->value) {
					yield "{$step} read {$read->value}, stored is {$stored}" => [$step, $read, Status::from($stored)];
				}
			}
		}
	}

	/**
	 * A step of the normal way starts from one state only. When the job is
	 * still open but in another one by now, a second click or a second tab
	 * must not take it back or end it.
	 */
	#[DataProvider('lateSteps')]
	public function testAStepLeavesAJobThatIsElsewhereByNow(string $step, Status $read, Status $stored): void {
		$id = $this->claimed()->getId();
		$this->put($id, $read);
		$caller = $this->mapper->find($id);
		$this->put($id, $stored);
		$row = $this->row($id);
		$actions = $this->actions($id);

		$this->clock += 5;
		self::assertFalse(match ($step) {
			'toReview' => $this->service->toReview($caller, 3, 992, 1403),
			'toConfirm' => $this->service->toConfirm($caller),
			'confirmSignature' => $this->service->confirmSignature($caller, 'alice'),
			'declineSignature' => $this->service->declineSignature($caller, 'alice'),
			'toApproved' => $this->service->toApproved($caller, 'alice'),
			'toVerified' => $this->service->toVerified($caller, str_repeat('a', 64), 10),
			'toPublished' => $this->service->toPublished($caller, 98),
		});

		self::assertSame($row, $this->row($id));
		self::assertSame($actions, $this->actions($id));
		self::assertSame([], $this->sent);
	}

	/** State, lease and protocol are stored together or not at all. */
	public function testAFailingRecordTakesTheTransitionBack(): void {
		$job = $this->claimed();
		$row = $this->row($job->getId());
		$actions = $this->actions($job->getId());
		$fails = new \RuntimeException('no record');

		$this->clock += 5;
		try {
			$this->service->toReview($job, 3, 992, 1403, static fn () => throw $fails);
			self::fail('the failure has to surface');
		} catch (\RuntimeException $caught) {
			self::assertSame($fails, $caught);
		}

		self::assertSame($row, $this->row($job->getId()));
		self::assertSame($actions, $this->actions($job->getId()));
		self::assertSame([], $this->sent);
		self::assertFalse($this->db->inTransaction());
	}

	/** After a lock everything runs again and is stored once. */
	public function testALockedRecordIsStoredOnceWithItsHints(): void {
		$job = $this->claimed();
		$hint = ['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 1];
		$calls = 0;

		self::assertTrue($this->service->toReview($job, 3, 992, 1403, function () use ($job, $hint, &$calls): void {
			$this->service->recordAckFlags($job, true, 0, false);
			$this->service->recordHints($job, [$hint]);
			if (++$calls === 1) {
				throw new class ('database is locked') extends \RuntimeException implements RetryableException {
				};
			}
		}));

		self::assertSame(2, $calls);
		$stored = $this->reload($job);
		self::assertSame([Status::Review, null, 0], [$stored->getStatusEnum(), $stored->getClaimToken(), $stored->getLeaseUntil()]);
		self::assertSame([$hint], $this->hints->findForJob($job->getId()));
		$counts = array_count_values($this->actions($job->getId()));
		self::assertSame([1, 1], [$counts['review'], $counts[JobEventMapper::ACTION_MACROS_REMOVED]]);
		self::assertSame(['review_ready'], $this->shownFor($job->getId()));
	}

	/** Stores the state as if the steps before had run. */
	private function put(int $id, Status $status): void {
		$job = $this->mapper->find($id);
		$job->setStatus($status->value);
		$job->setClaimToken(null);
		$job->setLeaseUntil(0);
		$this->mapper->update($job);
	}

	/** @return array<string, mixed> every column of the job as stored */
	private function row(int $id): array {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')->from('pii_jobs')->where($qb->expr()->eq('id', $qb->createNamedParameter($id, IQueryBuilder::PARAM_INT)));
		$result = $qb->executeQuery();
		$row = $result->fetch();
		$result->closeCursor();
		self::assertIsArray($row);
		return $row;
	}

	/** The listener read the job as analyzing, then the ack stored the review. */
	public function testAChangeEndsAJobThatReachedReviewMeanwhile(): void {
		$listener = $this->claimed();
		$this->service->toReview($this->reload($listener), 3, 992, 1403);

		self::assertTrue($this->service->toStale($listener));

		self::assertSame(Status::Stale, $this->reload($listener)->getStatusEnum());
		self::assertSame(Task::Purge, $this->reload($listener)->getTaskEnum());
		self::assertSame(['job_stale'], $this->shownFor($listener->getId()));
	}

	/**
	 * The listener read the job while it was waiting, then the container
	 * claimed it: the token of that claim is not in the job of the listener,
	 * and the slot has to be free all the same (04-40, IN-02).
	 */
	public function testAnEndGivesBackTheClaimItNeverRead(): void {
		$waiting = $this->started();
		$read = $this->reload($waiting);
		self::assertNotNull($this->mapper->claimNext());

		self::assertTrue($this->service->toCancelled($read, Reason::OriginalDeleted));

		$stored = $this->reload($waiting);
		self::assertSame([null, 0], [$stored->getClaimToken(), $stored->getLeaseUntil()]);
		$this->assertTheSlotIsFree();
	}

	/** After a lock everything runs again, the slot is given back once more. */
	public function testALockedEndGivesTheSlotBack(): void {
		$job = $this->claimed();
		$calls = 0;

		self::assertTrue($this->service->toReview($job, 3, 992, 1403, static function () use (&$calls): void {
			if (++$calls === 1) {
				throw new class ('database is locked') extends \RuntimeException implements RetryableException {
				};
			}
		}));

		self::assertSame(2, $calls);
		$this->assertTheSlotIsFree();
	}

	/** A step that came too late gives back its own claim, never another one. */
	public function testALateStepLeavesTheClaimOfAnotherAlone(): void {
		$late = $this->claimed();
		$this->clock += JobMapper::LEASE_ANALYZE;
		$again = $this->mapper->claimNext();
		self::assertNotNull($again);
		self::assertTrue($this->service->toReview($again['job'], 3, 992, 1403));
		self::assertTrue($this->service->toApproved($this->reload($late), 'alice'));
		$apply = $this->mapper->claimNext();
		self::assertNotNull($apply);

		self::assertFalse($this->service->toReview($late, 3, 992, 1403));

		self::assertSame($apply['token'], $this->reload($late)->getClaimToken());
		$this->mapper->enqueue(43, 'alice', 'etag-1', Mode::Redact, Lang::En);
		self::assertNull($this->mapper->claimNext(), 'the slot was taken from the running task');
	}

	/** @return iterable<string, array{0: int}> */
	public static function momentsOfAClaim(): iterable {
		yield 'before the claim reads its job back' => [1];
		yield 'before the claim writes its job into the slot' => [2];
	}

	/**
	 * A user deletes the file while the container claims the job: the end gives
	 * the slot back, so the same claim may not go on to the next job with it.
	 */
	#[DataProvider('momentsOfAClaim')]
	public function testAJobThatEndsWhileItIsClaimedLeavesNoOtherWithoutASlot(int $moment): void {
		$first = $this->mapper->enqueue(42, 'alice', 'etag-1', Mode::Redact, Lang::En);
		$second = $this->mapper->enqueue(43, 'alice', 'etag-1', Mode::Redact, Lang::En);
		$this->mapper->ensureSlot();
		$db = $this->createMock(IDBConnection::class);
		$db->method('getQueryBuilder')->willReturnCallback(function () use ($first, &$moment) {
			if ($moment > 0 && $this->mapper->find($first->getId())->getStatusEnum() === Status::Analyzing && --$moment === 0) {
				self::assertTrue($this->service->toCancelled($this->mapper->find($first->getId()), Reason::OriginalDeleted));
			}
			return $this->db->getQueryBuilder();
		});
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturn($this->clock);

		self::assertNull((new JobMapper($db, $time))->claimNext());

		self::assertSame(0, $moment);
		self::assertSame([Status::Cancelled, Status::Queued], [$this->reload($first)->getStatusEnum(), $this->reload($second)->getStatusEnum()]);
		self::assertSame(0, $this->reload($second)->getAttempts());
		// The purge first, then the second job with a slot of its own.
		$purge = $this->mapper->claimNext();
		self::assertSame([$first->getId(), Task::Purge], [$purge['job']->getId(), $purge['job']->getTaskEnum()]);
		self::assertSame($second->getId(), $this->mapper->claimNext()['job']->getId());
	}

	/** The caller knows the claim that is running: a refused end takes nothing from it. */
	public function testARefusedExpiryLeavesTheRunningClaimAlone(): void {
		$claim = $this->claimed();
		$row = $this->row($claim->getId());
		$token = (string)$claim->getClaimToken();

		self::assertFalse($this->service->toExpired($claim));

		self::assertSame($row, $this->row($claim->getId()));
		self::assertTrue($this->mapper->extendLease($this->reload($claim), $token));
	}

	/** What a waiting job gets from the next claims: first the purge, then the slot. */
	private function assertTheSlotIsFree(): void {
		$next = $this->mapper->enqueue(43, 'alice', 'etag-1', Mode::Redact, Lang::En);
		$claim = $this->mapper->claimNext();
		if ($claim !== null && $claim['job']->getTaskEnum() === Task::Purge) {
			$claim = $this->mapper->claimNext();
		}
		self::assertNotNull($claim, 'the slot is still taken');
		self::assertSame($next->getId(), $claim['job']->getId());
	}

	/** Two readers of a changed file, one is faster: both see it as ended. */
	public function testTheSlowerReaderSeesWhatIsStored(): void {
		$job = $this->inReview();
		$this->etag = 'etag-2';
		$this->meanwhile = function () use ($job): void {
			$this->service->toCancelled($this->reload($job), Reason::OriginalDeleted);
		};

		$view = $this->service->view($job->getId(), 'alice');

		self::assertNull($this->meanwhile);
		self::assertSame(['cancelled', 'original_deleted'], [$view['status'] ?? null, $view['reason'] ?? null]);
	}

	public function testAGivenUpJobIsNotifiedOnceOnTheFirstView(): void {
		$job = $this->started();
		$job->setStatus(Status::Failed->value);
		$job->setReason(Reason::RepeatedlyStuck->value);
		$job->setTask(Task::Purge->value);
		$this->mapper->update($job);

		self::assertSame('failed', $this->service->view($job->getId(), 'alice')['status'] ?? null);
		$this->service->view($job->getId(), 'alice');
		self::assertSame(['job_failed'], $this->subjects());
	}
}
