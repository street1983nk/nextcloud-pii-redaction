<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Db\JobHintMapper;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Db\RetriedTransaction;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Recheck;
use OCA\PiiRedaction\Model\Stage;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Subject;
use OCA\PiiRedaction\Model\Task;
use OCP\AppFramework\Db\DoesNotExistException;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\Files\File;
use OCP\IDBConnection;
use OCP\IUserManager;
use OCP\L10N\IFactory as IL10NFactory;
use Psr\Log\LoggerInterface;

/**
 * The user side of a job and the one place that changes its state
 * (01-SKELETON.md "Zustandsübergänge").
 *
 * Every transition checks the state it starts from, stamps updated_at with
 * the one clock, records an event, gives a held lease back, sends the
 * notification of the skeleton and, after an end state, hands the job to
 * the purge task. The state is checked twice: in the job of the caller, where
 * a wrong one is a mistake in the code and throws, and in the database, where
 * another process may have been faster. Then the transition does nothing and
 * returns false: an ended job stays ended.
 *
 * A job stores the file id, the etag, the initiator, the mode and the
 * language; never a name, a path or a mime type.
 */
final class JobService {
	/** The formats of phase 1, by the mime type Nextcloud reports. */
	public const ALLOWED_MIMES = [
		'application/pdf',
		'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
		'application/vnd.oasis.opendocument.text',
	];

	/** The word the container expects for each allowed mime type (plan 02-15). */
	private const FORMATS = [
		'application/pdf' => 'pdf',
		'application/vnd.openxmlformats-officedocument.wordprocessingml.document' => 'docx',
		'application/vnd.oasis.opendocument.text' => 'odt',
	];

	/**
	 * The limit per user on DOCX and ODT starts (L-02-11, T-02-05): the open
	 * analyze jobs of the starter (queued, analyzing) PLUS their jobs that
	 * ended as failed/render_timeout inside the window count as ONE sum.
	 * Measured (run 46177278034, commit 1dee877): soffice is killed after
	 * 125.2 CPU-s, the wall clock gate fires after about 120 000 ms, and
	 * without the jail the same file needs over 900 CPU-s, so more time
	 * would not help. Both ways count because only the sum stops a batch
	 * start: several DOCX placed before the first runs out are open jobs,
	 * not ended ones, and the global queue works one job at a time. Three
	 * times about 120 s is six of sixty minutes, at most a tenth of the
	 * single worker per user and hour, whether that time is already spent
	 * or claimed right now; three leaves two honest retries or two waiting
	 * documents. One hour lets the block end by itself, without an admin
	 * and without a state table. Fixed constants with a test, no admin
	 * switch (D-02-07); owner approval 2026-12-13 ("summe-drei").
	 */
	private const MAX_OWN_LOAD = 3;
	private const TIMEOUT_WINDOW_SECONDS = 3600;

	public function __construct(
		private JobMapper $jobs,
		private JobEventMapper $events,
		private JobHintMapper $hints,
		private FileAccess $files,
		private ExAppService $exApp,
		private NotificationSender $notifications,
		private IDBConnection $db,
		private ITimeFactory $time,
		private IL10NFactory $l10nFactory,
		private IUserManager $userManager,
		private LoggerInterface $logger,
	) {
	}

	// -- start and view ----------------------------------------------------------

	/**
	 * Starts a job on $fileId for $uid, or returns the open one on the same
	 * file, etag and user. $precheck is the answer of
	 * FileAccess::recheckForStart when the caller already asked it.
	 *
	 * @param array{0: Recheck, 1: ?File}|null $precheck
	 * @return array{job: ?Job, created: bool, ahead: int, reason: ?Reason}
	 */
	public function start(string $uid, int $fileId, ?array $precheck = null): array {
		if (!$this->exApp->startAllowed()) {
			return self::refused(Reason::BackendUnavailable);
		}

		[$verdict, $file] = $precheck ?? $this->files->recheckForStart($uid, $fileId);
		if ($verdict === Recheck::DownloadBlocked) {
			return self::refused(Reason::DownloadBlocked);
		}
		if ($verdict !== Recheck::Ok || $file === null) {
			return self::refused(Reason::NotReadable);
		}

		try {
			$mime = $file->getMimetype();
			$etag = $file->getEtag();
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: file facts not readable at start', ['fileId' => $fileId, 'class' => $e::class]);
			return self::refused(Reason::NotReadable);
		}
		if (!in_array($mime, self::ALLOWED_MIMES, true)) {
			return self::refused(Reason::UnsupportedFormat);
		}
		// The server holds only cipher text below an E2E folder (JOB-05); no
		// notification for a refusal (D-02-02), the toast says it.
		if ($this->files->inE2eFolder($file)) {
			return self::refused(Reason::E2eEncrypted);
		}
		if ($etag === '' || strlen($etag) > 40) {
			// The column holds 40 characters and the container refuses longer
			// ones; a file without a usable etag cannot be bound to a job.
			return self::refused(Reason::NotReadable);
		}

		// L-02-11: the limit per user, only for starts that reach soffice
		// (DOCX and ODT; a PDF start cannot cause render_timeout, same line
		// as the PDF path of 02-29). The refusal falls BEFORE a job exists:
		// the point of the limit is to keep the single worker free, so no
		// job row, no card and no notification, only the start toast. The
		// gate sits behind findOpenFor: a click on a file whose analysis
		// already runs answers the running job (the more precise sentence
		// wins), the limit only refuses a start that would create a new
		// job. No own log line: the controller logs every refused start
		// with its reason.
		if (self::FORMATS[$mime] !== 'pdf' && $this->jobs->findOpenFor($fileId, $uid, $etag) === null) {
			$since = $this->time->getTime() - self::TIMEOUT_WINDOW_SECONDS;
			if ($this->jobs->countOpenAnalyze($uid) + $this->jobs->countRecentTimeouts($uid, $since) >= self::MAX_OWN_LOAD) {
				return self::refused(Reason::TooManyConversions);
			}
		}

		// The transaction reads first and writes after; on SQLite a writer in
		// between (cron placing a copy, the container claiming work) locks it
		// out at once, so a lock rolls back and runs the whole closure again
		// (CI run 43667132427). findOpenFor answers anew on every attempt.
		$created = false;
		$transaction = new RetriedTransaction($this->db, $this->logger);
		/** @var Job $job */
		$job = $transaction->run(function () use ($fileId, $uid, $etag, &$created): Job {
			$created = false;
			$open = $this->jobs->findOpenFor($fileId, $uid, $etag);
			if ($open !== null) {
				return $open;
			}
			$job = $this->jobs->enqueue($fileId, $uid, $etag, Mode::Redact, $this->languageOf($uid));
			$this->events->record($job->getId(), $uid, Status::Queued->value);
			$created = true;
			return $job;
		});

		$ahead = $job->getStatusEnum() === Status::Queued ? $this->jobs->ahead($job) : 0;
		return ['job' => $job, 'created' => $created, 'ahead' => $ahead, 'reason' => null];
	}

	/**
	 * What the initiator may see of a job, or null when the job is not
	 * there, not theirs, or the file is no longer readable for them. The
	 * three cases are one answer, so nothing can be told apart from outside.
	 *
	 * @return array{jobId: int, fileId: int, status: string, stage: ?string, reason: ?string, ahead: ?int, pagesDone: ?int, pagesTotal: ?int, backendReady: bool, outputFileId: ?int, outputName: ?string, fileName: ?string, createdAt: int, image: ?array{width: int, height: int}, recheck: string, macrosRemoved: bool, signatureConfirmed: bool, ownerProtectionDropped: bool, hints: list<array{type: string, page: ?int, rect: ?list<int>, count: int}>, hintsAcknowledged: bool}|null
	 */
	public function view(int $jobId, string $uid, ?Recheck $known = null): ?array {
		$job = $this->forMember($jobId, $uid);
		if ($job === null) {
			return null;
		}
		$verdict = $known ?? $this->recheckJob($job, $uid);
		if ($verdict === Recheck::Missing) {
			return null;
		}
		if ($verdict === Recheck::Changed) {
			// It just ended, here or in another process: show what is stored.
			$job = $this->jobs->find($jobId);
		}
		$this->catchUpGiveUp($job);

		$status = $job->getStatusEnum();
		$width = $job->getImageWidth();
		$height = $job->getImageHeight();
		$outputFileId = $job->getOutputFileId();

		return [
			'jobId' => $job->getId(),
			'fileId' => $job->getFileId(),
			'status' => $status->value,
			'stage' => $job->getStage(),
			'reason' => $job->getReason(),
			'ahead' => $status === Status::Queued ? $this->jobs->ahead($job) : null,
			'pagesDone' => $job->getPagesDone(),
			'pagesTotal' => $job->getPagesTotal(),
			'backendReady' => $this->exApp->startAllowed(),
			'outputFileId' => $outputFileId,
			'outputName' => $outputFileId !== null ? $this->nameOf($uid, $outputFileId) : null,
			'fileName' => $this->nameOf($uid, $job->getFileId()),
			'createdAt' => $job->getCreatedAt(),
			'image' => $width !== null && $height !== null ? ['width' => $width, 'height' => $height] : null,
			'recheck' => $verdict->value,
			// D-02-12 and D-02-04: both live only as events of the job.
			'macrosRemoved' => $this->events->hasAction($job->getId(), JobEventMapper::ACTION_MACROS_REMOVED),
			'signatureConfirmed' => $this->events->hasAction($job->getId(), JobEventMapper::ACTION_SIGNATURE_CONFIRMED),
			// D-02-10 and L-02-07: the copy does not carry the print, copy and
			// change restrictions of an owner-protected PDF. The loss was only
			// in the log until now (T-02-27), so the review page says it too.
			// Like the two above, the field lives only as an event of the job.
			'ownerProtectionDropped' => $this->events->hasAction($job->getId(), JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED),
			// Plan 03-10 (D-03-01): the hints and whether the initiator
			// acknowledged them, only in review. Each hint carries its kind,
			// page, area and count, never content (T-03-05). At most
			// QueueController::MAX_HINTS rows exist, the ack refuses more.
			'hints' => $status === Status::Review ? $this->hints->findForJob($job->getId()) : [],
			'hintsAcknowledged' => $status === Status::Review && $this->hintsAcknowledged($job),
		];
	}

	/**
	 * Whether the job has hints the initiator must acknowledge before the
	 * copy may be created (plan 03-10).
	 */
	public function hasHints(Job $job): bool {
		return $this->hints->countForJob($job->getId()) > 0;
	}

	/**
	 * Stores the acknowledgment of the current hints (T-03-25: uid and time
	 * in the protocol). Decided by hintsAcknowledged, not by hasAction: an
	 * acknowledgment of an earlier analysis must not stand in for the
	 * current list. A second click on the same list writes nothing.
	 *
	 * The first one is a change of the job: its retention starts anew (owner
	 * decision 26.12.2026). False when the job left review after the caller
	 * read it; nothing is stored then.
	 */
	public function acknowledgeHints(Job $job, string $uid): bool {
		$from = $this->expect($job, Status::Review);
		$this->expectInitiator($job, $uid);
		$now = $this->time->getTime();
		$transaction = new RetriedTransaction($this->db, $this->logger);
		return $transaction->run(function () use ($job, $uid, $from, $now): bool {
			// Held first, so the state and the acknowledgment of a second tab
			// are what is stored, and nobody ends the job in between.
			$stored = $this->jobs->hold($job->getId());
			if (!in_array($stored->getStatus(), $from, true)) {
				return false;
			}
			if ($this->hintsAcknowledged($stored)) {
				return true;
			}
			$this->events->record($stored->getId(), $uid, JobEventMapper::ACTION_HINTS_ACKNOWLEDGED);
			if ($stored->getUpdatedAt() === $now) {
				return true;
			}
			$stored->setUpdatedAt($now);
			return $this->jobs->updateFrom($stored, $from);
		});
	}

	/**
	 * The job when $uid started it, otherwise null (also for an unknown id).
	 */
	public function forMember(int $jobId, string $uid): ?Job {
		if ($jobId <= 0 || $uid === '') {
			return null;
		}
		try {
			$job = $this->jobs->find($jobId);
		} catch (DoesNotExistException) {
			return null;
		}
		return $job->getInitiatorUid() === $uid ? $job : null;
	}

	/**
	 * The job of $uid that ended because nobody could read the file any more,
	 * null for every other one. Only such a job may still be shown when the
	 * recheck says Missing, and nothing about the file with it.
	 */
	public function outOfReach(int $jobId, string $uid): ?Job {
		$job = $this->forMember($jobId, $uid);
		return $job !== null && $job->getStatusEnum() === Status::Failed
			&& $job->getReasonEnum() === Reason::NotReadable ? $job : null;
	}

	/**
	 * The recheck of a job for its initiator, with the etag stored at the
	 * start; null when $uid is not the initiator. A changed file turns an
	 * open job stale on the spot.
	 */
	public function recheckMember(int $jobId, string $uid): ?Recheck {
		$job = $this->forMember($jobId, $uid);
		return $job === null ? null : $this->recheckJob($job, $uid);
	}

	/**
	 * The format word of an allowed mime type, or null for any other.
	 */
	public static function formatOf(string $mime): ?string {
		return in_array($mime, self::ALLOWED_MIMES, true) ? self::FORMATS[$mime] : null;
	}

	/**
	 * What the claim of an analyze task tells the container: the format the
	 * file should have (from the mime type Nextcloud reports now, null when
	 * the file is gone or of another type) and whether the initiator already
	 * confirmed the loss of a signature (the event signature_confirmed).
	 *
	 * @return array{expected: ?string, confirmed: bool}
	 */
	public function claimFacts(Job $job): array {
		$file = $this->files->resolve($job->getInitiatorUid(), $job->getFileId());
		$expected = null;
		if ($file !== null) {
			try {
				$expected = self::formatOf($file->getMimetype());
			} catch (\Throwable $e) {
				$this->logger->warning('PII Redaction: mime type not readable at claim', ['jobId' => $job->getId(), 'class' => $e::class]);
			}
		}
		return [
			'expected' => $expected,
			'confirmed' => $this->events->hasAction($job->getId(), JobEventMapper::ACTION_SIGNATURE_CONFIRMED),
		];
	}

	// -- transitions ---------------------------------------------------------------

	/**
	 * @param ?\Closure(): void $record what the ack reported beside the review
	 *                                   (recordAckFlags, recordHints): stored
	 *                                   with the review or not at all
	 */
	public function toReview(Job $job, int $pagesTotal, int $imageWidth, int $imageHeight, ?\Closure $record = null): bool {
		$from = $this->expect($job, Status::Analyzing);
		$job->setStatus(Status::Review->value);
		$job->setReason(null);
		$job->setTask(null);
		$job->setStage(Stage::Done->value);
		$job->setPagesTotal($pagesTotal);
		$job->setPagesDone($pagesTotal);
		$job->setImageWidth($imageWidth);
		$job->setImageHeight($imageHeight);
		// A later apply run counts its own hand-outs (plan 02 note).
		$job->setAttempts(0);
		return $this->finish($job, $from, Status::Review, $job->getInitiatorUid(), Subject::ReviewReady, $record, held: true);
	}

	/**
	 * The job ends as failed and goes to the purge task. An error sends
	 * job_failed; a refusal of the pre-check sends nothing, the file card
	 * names the reason (D-02-02).
	 *
	 * @param ?\Closure(): bool $still asked first in the transaction, false
	 *                                 leaves the job as it is
	 * @param bool $held the container reports it: only while its claim is the
	 *                   current one
	 */
	public function toFailed(Job $job, Reason $reason, ?\Closure $still = null, bool $held = false): bool {
		$from = $this->expectOpen($job);
		$job->setStatus(Status::Failed->value);
		$job->setReason($reason->value);
		$job->setTask(Task::Purge->value);
		$refused = $reason->isPrecheckRefusal();
		$done = $this->finish($job, $from, Status::Failed, $job->getInitiatorUid(), $refused ? null : Subject::JobFailed, still: $still, held: $held);
		if ($done && $refused) {
			// As for a cancelled job: no older notification of this job may
			// stay and announce a review that will not come.
			$this->notifications->dismiss($job);
		}
		return $done;
	}

	public function toStale(Job $job): bool {
		$from = $this->expectOpen($job);
		$job->setStatus(Status::Stale->value);
		$job->setReason(Reason::OriginalChanged->value);
		$job->setTask(Task::Purge->value);
		return $this->finish($job, $from, Status::Stale, $job->getInitiatorUid(), Subject::JobStale);
	}

	public function toCancelled(Job $job, Reason $reason): bool {
		return $this->cancel($job, $this->expectOpen($job), $reason);
	}

	/**
	 * The retention of an unfinished job has run out (CleanupJob, owner
	 * decision 26.12.2026: no notification). Only from the very state the
	 * caller read and only while the job is due, decided by the UPDATE that
	 * stores the end: a job the container claimed again or the user moved on
	 * meanwhile stays.
	 */
	public function toExpired(Job $job): bool {
		$read = $job->getStatusEnum();
		if ($read->isTerminal()) {
			throw new \LogicException('job state transition not allowed');
		}
		return $this->endQuietly($job, [$read->value], Status::Expired, true);
	}

	/**
	 * The pre-check found a signed PDF (D-02-04): the job leaves the queue
	 * until the initiator confirms that the signature will be lost. No
	 * notification (D-02-02); the file card shows the question.
	 */
	public function toConfirm(Job $job): bool {
		$from = $this->expect($job, Status::Analyzing);
		$job->setStatus(Status::Confirm->value);
		$job->setReason(null);
		$job->setTask(null);
		$job->setStage(null);
		$uid = $job->getInitiatorUid();
		return $this->finish($job, $from, Status::Confirm, $uid, null, function () use ($job, $uid): void {
			$this->events->record($job->getId(), $uid, JobEventMapper::ACTION_SIGNATURE_NOTICE);
		}, held: true);
	}

	/**
	 * The initiator accepted the loss of the signature: back into the queue
	 * for the analysis. The confirmation is the event signature_confirmed;
	 * the claim reads it from there (plan 02-15), so it is stored together
	 * with the state that lets the job be claimed.
	 */
	public function confirmSignature(Job $job, string $uid): bool {
		$from = $this->expect($job, Status::Confirm);
		$this->expectInitiator($job, $uid);
		$job->setStatus(Status::Queued->value);
		$job->setTask(Task::Analyze->value);
		$job->setStage(Stage::Waiting->value);
		$job->setAttempts(0);
		return $this->finish($job, $from, Status::Queued, $uid, null, function () use ($job, $uid): void {
			$this->events->record($job->getId(), $uid, JobEventMapper::ACTION_SIGNATURE_CONFIRMED);
		});
	}

	/**
	 * The initiator keeps the signature: the job ends as cancelled with
	 * signature_declined, without a notification.
	 */
	public function declineSignature(Job $job, string $uid): bool {
		$from = $this->expect($job, Status::Confirm);
		$this->expectInitiator($job, $uid);
		return $this->cancel($job, $from, Reason::SignatureDeclined);
	}

	/**
	 * What the pre-check and the sanitizer reported with the ack (plan
	 * 02-15): one event per flag that is set, and none otherwise.
	 */
	public function recordAckFlags(Job $job, bool $macrosRemoved, int $externalLinksRemoved, bool $ownerProtectionDropped): void {
		$uid = $job->getInitiatorUid();
		if ($macrosRemoved) {
			$this->events->record($job->getId(), $uid, JobEventMapper::ACTION_MACROS_REMOVED);
		}
		if ($externalLinksRemoved > 0) {
			$this->events->record($job->getId(), $uid, JobEventMapper::ACTION_EXTERNAL_LINKS_REMOVED);
		}
		if ($ownerProtectionDropped) {
			$this->events->record($job->getId(), $uid, JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED);
		}
	}

	/**
	 * The hints the container reported with ack(review) (plan 03-08, DOC-03),
	 * already checked by QueueController::ackReview: HintType words and
	 * numbers only. They replace every earlier list of the job, so a new
	 * analysis never appends to the hints of an old one.
	 *
	 * @param list<array{type: string, page: ?int, rect: ?list<int>, count: int}> $hints
	 */
	public function recordHints(Job $job, array $hints): void {
		$this->hints->insertForJob($job->getId(), $hints, $this->time->getTime());
	}

	/**
	 * Whether the initiator acknowledged the current hints of the job (plan
	 * 03-10 asks this before the job may go on). True when the job has no
	 * hints, there is nothing to acknowledge. Otherwise only an
	 * acknowledgment that is not older than the current list counts: one
	 * from an earlier analysis of the same job stays in the protocol but
	 * no longer counts (checker W4 of plan 03-08).
	 *
	 * The same second counts as "not older" (plan 03-08: "nicht vor"). A
	 * tie with an old acknowledgment would need the job to leave review,
	 * be claimed, analyzed and acked again within the second of the click;
	 * review and analyzing exclude each other. A strict "after" would
	 * instead throw away a real acknowledgment in the second of the ack.
	 */
	public function hintsAcknowledged(Job $job): bool {
		$stored = $this->hints->latestCreatedAt($job->getId());
		if ($stored === null) {
			return true;
		}
		$seen = $this->events->lastActionAt($job->getId(), JobEventMapper::ACTION_HINTS_ACKNOWLEDGED);
		return $seen !== null && $seen >= $stored;
	}

	public function toApproved(Job $job, string $uid): bool {
		$from = $this->expect($job, Status::Review);
		$job->setStatus(Status::Approved->value);
		$job->setTask(Task::Apply->value);
		$job->setStage(Stage::Waiting->value);
		$job->setAttempts(0);
		return $this->finish($job, $from, Status::Approved, $uid, null);
	}

	/**
	 * @param ?\Closure(): void $record what has to be stored with the state or
	 *                                  not at all: the background job of the copy
	 */
	public function toVerified(Job $job, string $sha256, int $size, ?\Closure $record = null): bool {
		$from = $this->expect($job, Status::Applying);
		if (preg_match('/^[0-9a-f]{64}$/D', $sha256) !== 1 || $size <= 0) {
			throw new \InvalidArgumentException('output checksum or size out of range');
		}
		$job->setStatus(Status::Verified->value);
		$job->setTask(null);
		$job->setStage(Stage::Done->value);
		$job->setOutputSha256($sha256);
		$job->setOutputSize($size);
		$job->setAttempts(0);
		return $this->finish($job, $from, Status::Verified, $job->getInitiatorUid(), null, $record, held: true);
	}

	public function toPublished(Job $job, int $outputFileId): bool {
		$from = $this->expect($job, Status::Verified);
		if ($outputFileId <= 0) {
			throw new \InvalidArgumentException('output file id out of range');
		}
		$job->setStatus(Status::Published->value);
		$job->setOutputFileId($outputFileId);
		$job->setTask(Task::Purge->value);
		return $this->finish($job, $from, Status::Published, $job->getInitiatorUid(), Subject::CopyCreated);
	}

	/** Whether this file is the copy of any job, in whatever state the job is. */
	public function isOutput(int $fileId): bool {
		return $this->jobs->isOutput($fileId);
	}

	/**
	 * The container confirmed that it deleted everything of this job. The
	 * state stays; only the task ends. There is no event: "purged" is not a
	 * word of the closed lists the event table accepts.
	 */
	public function toPurged(Job $job): void {
		if ($job->getTaskEnum() !== Task::Purge) {
			throw new \LogicException('job is not waiting for purge');
		}
		$this->releaseLease($job);
		$job->setTask(null);
		$job->setUpdatedAt($this->time->getTime());
		$this->jobs->update($job);
	}

	// -- helpers -------------------------------------------------------------------

	private function recheckJob(Job $job, string $uid): Recheck {
		$verdict = $this->files->recheck($uid, $job->getFileId(), $job->getFileEtag());
		if ($verdict === Recheck::Changed && $job->getStatusEnum()->isOpen()) {
			$this->toStale($job);
		}
		return $verdict;
	}

	/**
	 * The mapper fails a job that was handed out three times without an ack
	 * (repeatedly_stuck) and cannot notify. The first reader of such a job
	 * records the event and sends job_failed, once. Only for this one
	 * reason: a refusal of the pre-check already carries its failed event
	 * and never gets a notification afterwards (D-02-02).
	 */
	private function catchUpGiveUp(Job $job): void {
		if ($job->getStatusEnum() !== Status::Failed || $job->getReasonEnum() !== Reason::RepeatedlyStuck) {
			return;
		}
		foreach ($this->events->findForJob($job->getId()) as $event) {
			if ($event->getAction() === Status::Failed->value) {
				return;
			}
		}
		$this->events->record($job->getId(), $job->getInitiatorUid(), Status::Failed->value);
		$this->notifications->notify($job, Subject::JobFailed);
	}

	/**
	 * Stores the transition when the job is still in one of the states $from,
	 * then records and announces it. False when another process was faster.
	 *
	 * @param list<string> $from
	 * @param ?\Closure(): void $record what else the protocol says about this
	 *                                   transition; runs again after a lock
	 * @param bool $due only while the retention of the job has run out
	 * @param ?\Closure(): bool $still a condition of the caller, see toFailed()
	 * @param bool $held only while the claim $job was read with is the current
	 *                   one: the steps the container reports
	 */
	private function finish(Job $job, array $from, Status $status, string $uid, ?Subject $subject, ?\Closure $record = null, bool $due = false, ?\Closure $still = null, bool $held = false): bool {
		$job->setUpdatedAt($this->time->getTime());
		$token = $job->getClaimToken();
		// State, lease and protocol together, again after a lock: this must
		// not be lost. The notification comes after the commit, so its failure
		// cannot take the state or the purge task back.
		$transaction = new RetriedTransaction($this->db, $this->logger);
		$done = $transaction->run(function () use ($job, $token, $from, $uid, $status, $record, $due, $still, $held): bool {
			if ($still !== null && !$still()) {
				return false;
			}
			// A run before this one may have released the claim, and the lock
			// took that back in the database only.
			$job->setClaimToken($token);
			$stored = $this->jobs->updateFrom($job, $from, $due, $held);
			// The container may have claimed the job, or claimed it again,
			// since the caller read it. The update holds the row, so the token
			// in it is the one to give back now. A caller that came too late
			// gives back the claim it knows, never the one of somebody else.
			// A job that is not due is not late but at work: nothing to give back.
			$back = $stored ? $this->jobs->storedToken($job->getId()) : ($due ? null : $token);
			if ($back !== null && $back !== '') {
				$this->jobs->release($job, $back);
			}
			if ($stored) {
				$this->events->record($job->getId(), $uid, $status->value);
				if ($record !== null) {
					$record();
				}
			}
			return $stored;
		});
		if (!$done) {
			$this->logger->info('PII Redaction: transition came too late', ['jobId' => $job->getId(), 'status' => $status->value]);
			return false;
		}
		if ($subject !== null) {
			$this->notifications->notify($job, $subject);
		}
		return true;
	}

	/** @param list<string> $from */
	private function cancel(Job $job, array $from, Reason $reason): bool {
		$job->setReason($reason->value);
		return $this->endQuietly($job, $from, Status::Cancelled);
	}

	/** @param list<string> $from */
	private function endQuietly(Job $job, array $from, Status $status, bool $due = false): bool {
		$job->setStatus($status->value);
		$job->setTask(Task::Purge->value);
		$done = $this->finish($job, $from, $status, $job->getInitiatorUid(), null, null, $due);
		if ($done) {
			// No notification for a cancelled or expired job, and none of the
			// old ones may point at a review page with nothing left to show.
			$this->notifications->dismiss($job);
		}
		return $done;
	}

	private function releaseLease(Job $job): void {
		$token = $job->getClaimToken();
		if ($token !== null && $token !== '') {
			$this->jobs->release($job, $token);
		}
	}

	/** @return list<string> the state the transition may start from */
	private function expect(Job $job, Status $from): array {
		if ($job->getStatusEnum() !== $from) {
			throw new \LogicException('job state transition not allowed');
		}
		return [$from->value];
	}

	private function expectInitiator(Job $job, string $uid): void {
		if ($uid === '' || $uid !== $job->getInitiatorUid()) {
			throw new \LogicException('only the initiator decides on the job');
		}
	}

	/**
	 * Any open state may follow, not only the one the caller read: a file that
	 * changes ends the job even when the review was stored a moment ago.
	 *
	 * @return list<string>
	 */
	private function expectOpen(Job $job): array {
		if (!$job->getStatusEnum()->isOpen()) {
			throw new \LogicException('job state transition not allowed');
		}
		return Status::openValues();
	}

	private function languageOf(string $uid): Lang {
		return Lang::fromLanguageCode($this->l10nFactory->getUserLanguage($this->userManager->get($uid)));
	}

	private function nameOf(string $uid, int $fileId): ?string {
		$file = $this->files->resolve($uid, $fileId);
		if ($file === null) {
			return null;
		}
		try {
			return $file->getName();
		} catch (\Throwable) {
			return null;
		}
	}

	/**
	 * @return array{job: null, created: false, ahead: 0, reason: Reason}
	 */
	private static function refused(Reason $reason): array {
		return ['job' => null, 'created' => false, 'ahead' => 0, 'reason' => $reason];
	}
}
