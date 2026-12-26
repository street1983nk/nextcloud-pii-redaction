<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Controller;

use OCA\PiiRedaction\AppInfo\Application;
use OCA\PiiRedaction\BackgroundJob\PublishJob;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\HintType;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Recheck;
use OCA\PiiRedaction\Model\Stage;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCA\PiiRedaction\Service\FileAccess;
use OCA\PiiRedaction\Service\JobService;
use OCP\AppFramework\Db\DoesNotExistException;
use OCP\AppFramework\Http;
use OCP\AppFramework\Http\DataResponse;
use OCP\AppFramework\OCSController;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\IJobList;
use OCP\IRequest;
use Psr\Log\LoggerInterface;

/**
 * The pull queue of the container: claim, claim-purge, progress and ack (Findling
 * QueueController, reduced to one job at a time).
 *
 * The container is outside the trust boundary even though AppAPI signed its
 * request. Every value it sends is checked against a closed list or a range
 * before anything is stored, and nothing it says reaches a log: only the job
 * id, a status, a reason and class names. A report with a value outside its
 * list or range is a 400; a report for a job that is no longer the caller's
 * (unknown job, foreign token, wrong state, lease run out) is a 409, so the
 * container stops working on it.
 *
 * Every state change goes through JobService, which also gives the lease
 * back. The copy is not written here: ack(verified) queues a PublishJob, so a
 * slow storage never holds the request of the container (plan 14).
 */
final class QueueController extends OCSController {
	/** The ceiling of a page count the container may report. */
	public const MAX_PAGES = 100000;
	/** The ceiling of the external links the sanitizer may report removed. */
	public const MAX_LINKS_REMOVED = 10000;
	/** The ceiling of the hints of one review ack (MAX_HINTS of index/model.py, plan 03-08). */
	public const MAX_HINTS = 200;
	/** A side of a hint rectangle on the scale of the page (RECT_SCALE of index/model.py). */
	public const HINT_RECT_SCALE = 10000;
	/** The ceiling of the count of one hint (MAX_HINT_COUNT of index/model.py). */
	public const MAX_HINT_COUNT = 10000000;
	/** The keys of one hint, exactly these (Hint.to_answer() of the container). */
	private const HINT_KEYS = ['count', 'page', 'rect', 'type'];
	/** The ceiling of a side of the page image in pixels. */
	public const MAX_IMAGE_SIDE = 20000;
	/** Mirror of PublishService::MAX_OUTPUT_BYTES (32 MiB, 01-SKELETON.md). */
	public const MAX_OUTPUT_BYTES = 33554432;

	/** The results of an ack (01-SKELETON.md, AckResult). */
	private const RESULTS = ['review', 'verified', 'purged', 'failed', 'confirm'];

	public function __construct(
		IRequest $request,
		private JobMapper $jobs,
		private JobService $service,
		private FileAccess $files,
		private IJobList $jobList,
		private ITimeFactory $time,
		private LoggerInterface $logger,
	) {
		parent::__construct(Application::APP_ID, $request);
	}

	/**
	 * POST /ocs/v2.php/apps/pii_redaction/api/v1/queue/claim
	 *
	 * At most one task, or an empty object when there is nothing to do or
	 * another analyze or apply task holds the slot.
	 */
	#[\OCP\AppFramework\Http\Attribute\ExAppRequired]
	#[\OCP\AppFramework\Http\Attribute\NoCSRFRequired]
	#[\OCP\AppFramework\Http\Attribute\ApiRoute(verb: 'POST', url: '/api/v1/queue/claim')]
	public function claim(): DataResponse {
		$foreign = $this->rejectForeignCaller();
		if ($foreign !== null) {
			return $foreign;
		}

		// claimNext creates the slot row itself, only when there is a task.
		return $this->handOut($this->jobs->claimNext());
	}

	/**
	 * POST /ocs/v2.php/apps/pii_redaction/api/v1/queue/claim-purge
	 *
	 * A purge in the form of claim(), or an empty object, never another task:
	 * the container asks here when it has no memory for an analysis, so that
	 * the working files of ended jobs do not wait for it (plan 04-42).
	 */
	#[\OCP\AppFramework\Http\Attribute\ExAppRequired]
	#[\OCP\AppFramework\Http\Attribute\NoCSRFRequired]
	#[\OCP\AppFramework\Http\Attribute\ApiRoute(verb: 'POST', url: '/api/v1/queue/claim-purge')]
	public function claimPurge(): DataResponse {
		$foreign = $this->rejectForeignCaller();
		if ($foreign !== null) {
			return $foreign;
		}

		return $this->handOut($this->jobs->claimPurgeOnly());
	}

	/**
	 * What the container gets for a claim: the task, or an empty object.
	 *
	 * @param array{job: Job, token: string, lease: int}|null $claim
	 */
	private function handOut(?array $claim): DataResponse {
		if ($claim === null) {
			return new DataResponse([]);
		}

		$job = $claim['job'];
		$answer = [
			'jobId' => $job->getId(),
			'task' => $job->getTask(),
			'token' => $claim['token'],
			'fileId' => $job->getFileId(),
			'userId' => $job->getInitiatorUid(),
			'etag' => $job->getFileEtag(),
			'leaseSeconds' => $claim['lease'],
		];
		if ($job->getTaskEnum() === Task::Analyze) {
			// The pre-check compares the bytes with the format Nextcloud
			// reports (wrong_type) and skips the signature question once
			// the initiator confirmed it (JOB-05, D-02-04).
			$facts = $this->service->claimFacts($job);
			$answer['expected'] = $facts['expected'];
			$answer['confirmed'] = $facts['confirmed'];
		}
		return new DataResponse($answer);
	}

	/**
	 * POST /ocs/v2.php/apps/pii_redaction/api/v1/queue/{jobId}/progress
	 *
	 * The stage and the page counters of a running task; extends the lease.
	 */
	#[\OCP\AppFramework\Http\Attribute\ExAppRequired]
	#[\OCP\AppFramework\Http\Attribute\NoCSRFRequired]
	#[\OCP\AppFramework\Http\Attribute\ApiRoute(verb: 'POST', url: '/api/v1/queue/{jobId}/progress', requirements: ['jobId' => '\d+'])]
	public function progress(int $jobId, string $token = '', string $stage = '', ?int $pagesDone = null, ?int $pagesTotal = null): DataResponse {
		$foreign = $this->rejectForeignCaller();
		if ($foreign !== null) {
			return $foreign;
		}

		$stageValue = Stage::tryFrom($stage);
		if ($stageValue === null || !self::countsInRange($pagesDone, $pagesTotal)) {
			return self::badRequest();
		}

		$job = $this->running($jobId, $token);
		if ($job === null || !in_array($job->getStatusEnum(), [Status::Analyzing, Status::Applying], true)
			|| $job->getLeaseUntil() <= $this->time->getTime()) {
			return $this->conflict($jobId);
		}
		if (!$this->jobs->extendLease($job, $token)) {
			return $this->conflict($jobId);
		}

		$job->setStage($stageValue->value);
		$job->setPagesDone($pagesDone);
		$job->setPagesTotal($pagesTotal);
		$job->setUpdatedAt($this->time->getTime());
		// The job may have ended since the lease was extended. Then nothing is
		// stored: an ended job must not get a lease back, it waits for its purge.
		if (!$this->jobs->updateFrom($job, [Status::Analyzing->value, Status::Applying->value])) {
			return $this->conflict($jobId);
		}

		return new DataResponse(['ok' => true]);
	}

	/**
	 * POST /ocs/v2.php/apps/pii_redaction/api/v1/queue/{jobId}/ack
	 *
	 * The end of a task. The token alone decides whether the caller still
	 * holds the job: once a lease runs out, the next claim replaces it, so an
	 * old token can no longer finish the job of somebody else.
	 *
	 * The three sanitizer flags of a review ack are untyped on purpose: the
	 * framework would cast "yes" to a bool and "7" to an int, and only a
	 * real JSON bool or int in range is taken (plan 02-15). The hints of a
	 * review ack are untyped for the same reason; the field is required
	 * there, an empty list included (plan 03-08).
	 *
	 * @param array<mixed>|null $image
	 * @param array<mixed>|null $output
	 */
	#[\OCP\AppFramework\Http\Attribute\ExAppRequired]
	#[\OCP\AppFramework\Http\Attribute\NoCSRFRequired]
	#[\OCP\AppFramework\Http\Attribute\ApiRoute(verb: 'POST', url: '/api/v1/queue/{jobId}/ack', requirements: ['jobId' => '\d+'])]
	public function ack(
		int $jobId,
		string $token = '',
		string $result = '',
		?string $reason = null,
		?int $pagesTotal = null,
		?string $etagSeen = null,
		?array $image = null,
		?array $output = null,
		mixed $macrosRemoved = null,
		mixed $externalLinksRemoved = null,
		mixed $ownerProtectionDropped = null,
		mixed $hints = null,
	): DataResponse {
		$foreign = $this->rejectForeignCaller();
		if ($foreign !== null) {
			return $foreign;
		}
		if (!in_array($result, self::RESULTS, true)) {
			return self::badRequest();
		}

		$job = $this->running($jobId, $token);
		if ($job === null) {
			return $this->conflict($jobId);
		}

		return match ($result) {
			'review' => $this->ackReview($job, $pagesTotal, $etagSeen, $image, [$macrosRemoved, $externalLinksRemoved, $ownerProtectionDropped], $hints),
			'verified' => $this->ackVerified($job, $output),
			'failed' => $this->ackFailed($job, $reason),
			'purged' => $this->ackPurged($job),
			'confirm' => $this->ackConfirm($job),
			default => self::badRequest(),
		};
	}

	// -- the five results -----------------------------------------------------

	/**
	 * @param array<mixed>|null $image
	 * @param array{0: mixed, 1: mixed, 2: mixed} $flags macrosRemoved, externalLinksRemoved, ownerProtectionDropped
	 */
	private function ackReview(Job $job, ?int $pagesTotal, ?string $etagSeen, ?array $image, array $flags, mixed $hints): DataResponse {
		$width = self::side($image['width'] ?? null);
		$height = self::side($image['height'] ?? null);
		[$macros, $links, $owner] = $flags;
		if ($pagesTotal === null || $pagesTotal < 1 || $pagesTotal > self::MAX_PAGES
			|| $width === null || $height === null || $etagSeen === null || $etagSeen === '') {
			return self::badRequest();
		}
		if (!self::optionalBool($macros) || !self::optionalBool($owner)
			|| ($links !== null && (!is_int($links) || $links < 0 || $links > self::MAX_LINKS_REMOVED))) {
			return self::badRequest();
		}
		// Checked as a whole before any state changes: one bad hint refuses the ack.
		$checkedHints = self::checkedHints($hints, $pagesTotal);
		if ($checkedHints === null) {
			return self::badRequest();
		}
		if ($job->getStatusEnum() !== Status::Analyzing || $job->getTaskEnum() !== Task::Analyze) {
			return $this->conflict($job->getId());
		}

		// The container read a different version than the job was started on.
		if (!hash_equals($job->getFileEtag(), $etagSeen)) {
			$this->service->toStale($job);
			return $this->notTaken($job, Reason::OriginalChanged);
		}

		// And the file has to be what it was, for the initiator, right now.
		$verdict = $this->files->recheck($job->getInitiatorUid(), $job->getFileId(), $job->getFileEtag());
		if ($verdict === Recheck::Changed) {
			$this->service->toStale($job);
			return $this->notTaken($job, Reason::OriginalChanged);
		}
		if ($verdict !== Recheck::Ok) {
			$why = $verdict === Recheck::DownloadBlocked ? Reason::DownloadBlocked : Reason::NotReadable;
			$this->service->toFailed($job, $why);
			return $this->notTaken($job, $why);
		}

		return $this->taken($job, $this->service->toReview($job, $pagesTotal, $width, $height, function () use ($job, $macros, $links, $owner, $checkedHints): void {
			$this->service->recordAckFlags($job, $macros === true, is_int($links) ? $links : 0, $owner === true);
			$this->service->recordHints($job, $checkedHints);
		}));
	}

	/**
	 * The pre-check found a signed PDF the initiator has not confirmed yet
	 * (D-02-04): the job waits for the decision, outside the queue.
	 */
	private function ackConfirm(Job $job): DataResponse {
		if ($job->getStatusEnum() !== Status::Analyzing || $job->getTaskEnum() !== Task::Analyze) {
			return $this->conflict($job->getId());
		}

		return $this->taken($job, $this->service->toConfirm($job));
	}

	/**
	 * @param array<mixed>|null $output
	 */
	private function ackVerified(Job $job, ?array $output): DataResponse {
		$sha256 = $output['sha256'] ?? null;
		$size = $output['size'] ?? null;
		if (!is_string($sha256) || preg_match('/^[0-9a-f]{64}$/D', $sha256) !== 1
			|| !is_int($size) || $size < 1 || $size > self::MAX_OUTPUT_BYTES) {
			return self::badRequest();
		}
		if ($job->getStatusEnum() !== Status::Applying || $job->getTaskEnum() !== Task::Apply) {
			return $this->conflict($job->getId());
		}

		// The copy is written by a background job, never in this request. It is
		// queued together with the state: a process that dies in between, or a
		// job list that fails, would leave a copy nobody places. The container
		// then gets a 500 and reports again.
		return $this->taken($job, $this->service->toVerified($job, $sha256, $size, function () use ($job): void {
			$this->jobList->add(PublishJob::class, ['jobId' => $job->getId()]);
		}));
	}

	private function ackFailed(Job $job, ?string $reason): DataResponse {
		$why = Reason::tryFrom($reason ?? '');
		if ($why === null) {
			return self::badRequest();
		}
		if (!in_array($job->getStatusEnum(), [Status::Analyzing, Status::Applying], true)) {
			return $this->conflict($job->getId());
		}

		return $this->taken($job, $this->service->toFailed($job, $why));
	}

	private function ackPurged(Job $job): DataResponse {
		if ($job->getTaskEnum() !== Task::Purge) {
			return $this->conflict($job->getId());
		}

		$this->service->toPurged($job);
		return new DataResponse(['ok' => true]);
	}

	// -- helpers --------------------------------------------------------------

	/**
	 * The job when $token is the token of its current claim, otherwise null
	 * (also for an unknown id). The comparison takes constant time.
	 */
	private function running(int $jobId, string $token): ?Job {
		if ($jobId <= 0 || $token === '') {
			return null;
		}
		try {
			$job = $this->jobs->find($jobId);
		} catch (DoesNotExistException) {
			return null;
		}
		$held = $job->getClaimToken();
		if ($held === null || $held === '' || !hash_equals($held, $token)) {
			return null;
		}
		return $job;
	}

	/** Not negative, done not above total, total not above the ceiling. */
	private static function countsInRange(?int $done, ?int $total): bool {
		if (($done !== null && $done < 0) || ($total !== null && ($total < 0 || $total > self::MAX_PAGES))) {
			return false;
		}
		return $done === null || $total === null || $done <= $total;
	}

	/**
	 * The hints of a review ack when every one of them is in shape, else
	 * null (plan 03-08, T-03-17, T-03-18). Only words of HintType and whole
	 * numbers get through, so no text of the document can reach the table:
	 * a list of at most MAX_HINTS objects with exactly the keys type, page,
	 * rect and count; page null or 1 to $pagesTotal; rect null or four whole
	 * numbers 0 to HINT_RECT_SCALE with x0 <= x1 and y0 <= y1, and only
	 * with a page; count a whole number 1 to MAX_HINT_COUNT.
	 *
	 * @return list<array{type: string, page: ?int, rect: ?list<int>, count: int}>|null
	 */
	private static function checkedHints(mixed $hints, int $pagesTotal): ?array {
		if (!is_array($hints) || !array_is_list($hints) || count($hints) > self::MAX_HINTS) {
			return null;
		}
		$checked = [];
		foreach ($hints as $hint) {
			if (!is_array($hint)) {
				return null;
			}
			$keys = array_map('strval', array_keys($hint));
			sort($keys);
			if ($keys !== self::HINT_KEYS) {
				return null;
			}
			$type = $hint['type'];
			$page = $hint['page'];
			$rect = $hint['rect'];
			$count = $hint['count'];
			if (!is_string($type) || HintType::tryFrom($type) === null) {
				return null;
			}
			if ($page !== null && (!is_int($page) || $page < 1 || $page > $pagesTotal)) {
				return null;
			}
			if ($rect !== null && ($page === null || !self::hintRectInShape($rect))) {
				return null;
			}
			if (!is_int($count) || $count < 1 || $count > self::MAX_HINT_COUNT) {
				return null;
			}
			/** @var list<int>|null $rect */
			$checked[] = ['type' => $type, 'page' => $page, 'rect' => $rect, 'count' => $count];
		}
		return $checked;
	}

	/** Four whole numbers on the scale of the page, the corners in order. */
	private static function hintRectInShape(mixed $rect): bool {
		if (!is_array($rect) || !array_is_list($rect) || count($rect) !== 4) {
			return false;
		}
		foreach ($rect as $side) {
			if (!is_int($side) || $side < 0 || $side > self::HINT_RECT_SCALE) {
				return false;
			}
		}
		return $rect[0] <= $rect[2] && $rect[1] <= $rect[3];
	}

	/** Absent, or a real JSON bool. */
	private static function optionalBool(mixed $value): bool {
		return $value === null || is_bool($value);
	}

	/** A side of the page image as a whole number in range, or null. */
	private static function side(mixed $value): ?int {
		return is_int($value) && $value >= 1 && $value <= self::MAX_IMAGE_SIDE ? $value : null;
	}

	private static function badRequest(): DataResponse {
		return new DataResponse([], Http::STATUS_BAD_REQUEST);
	}

	private function conflict(int $jobId): DataResponse {
		$this->logger->info('PII Redaction: queue report refused', ['jobId' => $jobId]);
		return new DataResponse([], Http::STATUS_CONFLICT);
	}

	/** The answer to an ack: a job another process ended meanwhile refuses it. */
	private function taken(Job $job, bool $done): DataResponse {
		return $done ? new DataResponse(['ok' => true]) : $this->conflict($job->getId());
	}

	/**
	 * The ack was read, but the job did not take the result the container
	 * reported: the container stops, the purge task cleans up after it.
	 */
	private function notTaken(Job $job, Reason $reason): DataResponse {
		$this->logger->info('PII Redaction: review result not taken', ['jobId' => $job->getId(), 'reason' => $reason->value]);
		return new DataResponse(['reason' => $reason->value], Http::STATUS_CONFLICT);
	}

	/**
	 * ExAppRequired admits every registered ExApp; only the backend of this
	 * app may use the queue. AppAPI puts the authenticated app id into this
	 * header (residual risk as at the content gateway).
	 */
	private function rejectForeignCaller(): ?DataResponse {
		$callerAppId = $this->request->getHeader('EX-APP-ID');
		if ($callerAppId === Application::BACKEND_APP_ID) {
			return null;
		}

		$this->logger->warning('PII Redaction: queue called by a foreign ExApp', ['app' => $callerAppId]);

		return new DataResponse(
			['error' => 'This route is reserved for the PII Redaction backend.'],
			Http::STATUS_FORBIDDEN,
		);
	}
}
