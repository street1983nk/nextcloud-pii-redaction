<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\AppInfo\Application;
use OCA\PiiRedaction\BackgroundJob\PublishJob;
use OCA\PiiRedaction\Controller\QueueController;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Db\JobEventMapper;
use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCP\AppFramework\Http;
use OCP\AppFramework\Http\DataResponse;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\BackgroundJob\IJobList;
use OCP\IRequest;
use OCP\Server;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * claim, progress and ack with the real JobMapper and JobService against
 * the database of the test instance. The container is played by the test:
 * it claims through the controller and reports with the token it got.
 */
#[CoversClass(QueueController::class)]
final class QueueControllerTest extends TestCase {
	use JobServiceFactory;

	private const SHA = 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa';

	/** @var list<array{0: mixed, 1: mixed}> */
	private array $queued = [];
	/** Queues in place of the double when set. */
	private ?\Closure $adding = null;
	/** Runs at the second look of the controller at the clock, see endsWhileStored(). */
	private ?\Closure $atTheSecondLook = null;

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
		$this->queued = [];
	}

	protected function tearDown(): void {
		Server::get(IJobList::class)->remove(PublishJob::class);
		$this->cleanTables();
		parent::tearDown();
	}

	private function controller(string $callerAppId = Application::BACKEND_APP_ID, string $cookie = ''): QueueController {
		$request = $this->createMock(IRequest::class);
		$request->method('getHeader')->willReturnCallback(
			static fn (string $name): string => match (strtoupper($name)) {
				'EX-APP-ID' => $callerAppId,
				'COOKIE' => $cookie,
				default => '',
			},
		);
		$time = $this->createMock(ITimeFactory::class);
		$looks = 0;
		$time->method('getTime')->willReturnCallback(function () use (&$looks): int {
			if (++$looks === 2 && $this->atTheSecondLook !== null) {
				($this->atTheSecondLook)();
				$this->atTheSecondLook = null;
			}
			return $this->clock;
		});
		$jobList = $this->createMock(IJobList::class);
		$jobList->method('add')->willReturnCallback($this->adding ?? function (mixed $job, mixed $argument = null): void {
			$this->queued[] = [$job, $argument];
		});

		return new QueueController(
			$request,
			$this->mapper,
			$this->service,
			$this->access,
			$jobList,
			$time,
			$this->createMock(LoggerInterface::class),
		);
	}

	/** @return array<string, mixed> */
	private static function data(DataResponse $response): array {
		$data = $response->getData();
		self::assertIsArray($data);
		return $data;
	}

	/**
	 * Starts a job on file 42 and claims it like the container.
	 *
	 * @return array{jobId: int, token: string}
	 */
	private function claimedAnalyze(): array {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$data = self::data($this->controller()->claim());
		self::assertSame('analyze', $data['task']);
		return ['jobId' => $data['jobId'], 'token' => $data['token']];
	}

	/**
	 * A job that went through review and approval and was claimed for apply.
	 *
	 * @return array{jobId: int, token: string}
	 */
	private function claimedApply(): array {
		$claim = $this->claimedAnalyze();
		$this->ackReview($claim);
		$this->service->toApproved($this->job($claim['jobId']), 'alice');
		$data = self::data($this->controller()->claim());
		self::assertSame('apply', $data['task']);
		return ['jobId' => $data['jobId'], 'token' => $data['token']];
	}

	/**
	 * @param array{jobId: int, token: string} $claim
	 * @param array<string, mixed>|null $image
	 */
	private function ackReview(array $claim, string $etagSeen = 'etag-1', ?array $image = ['width' => 992, 'height' => 1403], mixed $hints = []): DataResponse {
		return $this->controller()->ack($claim['jobId'], $claim['token'], 'review', null, 3, $etagSeen, $image, null, hints: $hints);
	}

	private function job(int $jobId): Job {
		return $this->mapper->find($jobId);
	}

	public function testAForeignExAppGets403OnClaim(): void {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$response = $this->controller('other_app')->claim();
		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		// Nothing was handed out: the backend itself still gets the task.
		self::assertSame('analyze', self::data($this->controller()->claim())['task']);
	}

	public function testAForeignExAppGets403OnProgress(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller('other_app')->progress($claim['jobId'], $claim['token'], 'fetching', null, null);
		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertSame('waiting', $this->job($claim['jobId'])->getStage());
	}

	public function testAForeignExAppGets403OnAck(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller('other_app')->ack($claim['jobId'], $claim['token'], 'review', null, 3, 'etag-1', ['width' => 10, 'height' => 10], null);
		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertSame(Status::Analyzing, $this->job($claim['jobId'])->getStatusEnum());
	}

	public function testAnEmptyQueueAnswersAnEmptyObject(): void {
		$response = $this->controller()->claim();
		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertSame([], self::data($response));
	}

	public function testAnIdleClaimWritesNoSlotRow(): void {
		// The container asks every one to ten seconds; an empty queue must
		// cost reads only (SQLite instances, "database is locked" at login).
		self::assertSame([], self::data($this->controller()->claim()));
		self::assertSame([], self::data($this->controller()->claim()));

		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('id'))->from('pii_slot');
		$result = $qb->executeQuery();
		$count = (int)$result->fetchOne();
		$result->closeCursor();
		self::assertSame(0, $count, 'an idle claim inserted the slot row');
	}

	public function testAClaimHandsOutOneTaskWithItsFields(): void {
		$job = $this->service->start('alice', 42)['job'];
		self::assertNotNull($job);

		$data = self::data($this->controller()->claim());

		self::assertSame(
			['jobId', 'task', 'token', 'fileId', 'userId', 'etag', 'leaseSeconds', 'expected', 'confirmed'],
			array_keys($data),
		);
		self::assertSame('pdf', $data['expected']);
		self::assertFalse($data['confirmed']);
		self::assertSame($job->getId(), $data['jobId']);
		self::assertSame(42, $data['fileId']);
		self::assertSame('alice', $data['userId']);
		self::assertSame('etag-1', $data['etag']);
		self::assertMatchesRegularExpression('/^[0-9a-f]{32}$/', $data['token']);
		self::assertSame(Status::Analyzing, $this->job($job->getId())->getStatusEnum());
		// One at a time: a second claim gets nothing while the lease lives.
		self::assertSame([], self::data($this->controller()->claim()));
	}

	// -- the claim of a purge only (04-42 task 2) -------------------------------

	/** An ended job on another file; its task is the purge. */
	private function ended(): Job {
		$job = $this->mapper->enqueue(43, 'alice', 'etag-1', Mode::Redact, Lang::En);
		self::assertTrue($this->service->toCancelled($job, Reason::OriginalDeleted));
		return $this->job($job->getId());
	}

	/** @return list<array<string, mixed>> jobs and slot as stored */
	private function stored(): array {
		$rows = [];
		foreach (['pii_jobs', 'pii_slot'] as $table) {
			$qb = $this->db->getQueryBuilder();
			$result = $qb->select('*')->from($table)->orderBy('id')->executeQuery();
			$rows = [...$rows, ...$result->fetchAll()];
			$result->closeCursor();
		}
		return $rows;
	}

	public function testTheClaimOfAPurgeAnswersInTheFormOfTheClaim(): void {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$ended = $this->ended();

		$response = $this->controller()->claimPurge();

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$data = self::data($response);
		self::assertSame(['jobId', 'task', 'token', 'fileId', 'userId', 'etag', 'leaseSeconds'], array_keys($data));
		self::assertSame([$ended->getId(), 'purge', 43, 'alice', 'etag-1'], [$data['jobId'], $data['task'], $data['fileId'], $data['userId'], $data['etag']]);
		self::assertSame(JobMapper::LEASE_PURGE, $data['leaseSeconds']);
		self::assertMatchesRegularExpression('/^[0-9a-f]{32}$/', $data['token']);
		self::assertSame(Http::STATUS_OK, $this->controller()->ack($ended->getId(), $data['token'], 'purged')->getStatus());
		self::assertNull($this->job($ended->getId())->getTaskEnum());
	}

	/** @return iterable<string, array{0: ?Status}> */
	public static function otherWork(): iterable {
		yield 'nothing at all' => [null];
		yield 'an analysis' => [Status::Queued];
		yield 'an approved copy' => [Status::Approved];
		yield 'an analysis whose lease ran out' => [Status::Analyzing];
	}

	#[DataProvider('otherWork')]
	public function testTheClaimOfAPurgeLeavesOtherWorkAlone(?Status $status): void {
		if ($status !== null) {
			$job = $this->mapper->enqueue(43, 'alice', 'etag-1', Mode::Redact, Lang::En);
			$job->setStatus($status->value);
			if ($status === Status::Approved) {
				$job->setTask(Task::Apply->value);
			}
			$this->mapper->update($job);
		}
		$before = $this->stored();

		$response = $this->controller()->claimPurge();

		self::assertSame([Http::STATUS_OK, []], [$response->getStatus(), self::data($response)]);
		// Nothing written, not even the slot row; the work goes to the claim.
		self::assertSame($before, $this->stored());
		if ($status !== null) {
			self::assertNotSame([], self::data($this->controller()->claim()));
		}
	}

	/** @return iterable<string, array{0: string}> */
	public static function foreignCallers(): iterable {
		yield 'another ExApp' => ['other_app'];
		yield 'no app id' => [''];
		yield 'the PHP app itself' => [Application::APP_ID];
		yield 'the id in another case' => [strtoupper(Application::BACKEND_APP_ID)];
		yield 'the id with an ending' => [Application::BACKEND_APP_ID . '_2'];
	}

	#[DataProvider('foreignCallers')]
	public function testAForeignCallerGets403OnTheClaimOfAPurge(string $caller): void {
		$ended = $this->ended();
		$before = $this->stored();

		$response = $this->controller($caller)->claimPurge();

		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertArrayNotHasKey('token', self::data($response));
		self::assertSame($before, $this->stored());
		self::assertSame($ended->getId(), self::data($this->controller()->claimPurge())['jobId']);
	}

	/** @return iterable<string, array{0: string, 1: string, 2: string}> */
	public static function refusedCalls(): iterable {
		foreach (['claim', 'claimPurge', 'progress', 'ack'] as $route) {
			yield $route . ' by another ExApp' => [$route, 'other_app', ''];
			yield $route . ' by another ExApp with its session' => [$route, 'other_app', 'ocinstance=abc; oc_sessionPassphrase=def'];
			// AppAPI keeps "this is an ExApp" in the session and does not take
			// it back when the next request brings a wrong secret: with a
			// session the app id header proves nothing.
			yield $route . ' under the id of the backend with a session' => [$route, Application::BACKEND_APP_ID, 'ocinstance=abc; oc_sessionPassphrase=def'];
			yield $route . ' under the id of the backend with any cookie' => [$route, Application::BACKEND_APP_ID, 'x'];
		}
	}

	#[DataProvider('refusedCalls')]
	public function testOnlyTheBackendWithoutASessionReachesARoute(string $route, string $caller, string $cookie): void {
		// Work for each of the two claims, a running analysis for the two reports.
		$claim = in_array($route, ['progress', 'ack'], true) ? $this->claimedAnalyze() : null;
		if ($claim === null) {
			self::assertNotNull($this->service->start('alice', 42)['job']);
		}
		$this->ended();
		$call = static fn (QueueController $controller): DataResponse => match ($route) {
			'claim' => $controller->claim(),
			'claimPurge' => $controller->claimPurge(),
			'progress' => $controller->progress((int)$claim['jobId'], (string)$claim['token'], 'fetching'),
			'ack' => $controller->ack((int)$claim['jobId'], (string)$claim['token'], 'failed', 'render_failed'),
		};
		$before = $this->stored();

		$response = $call($this->controller($caller, $cookie));

		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertSame(['error' => 'This route is reserved for the PII Redaction backend.'], $response->getData());
		self::assertSame($before, $this->stored());

		// The control: the same call of the backend itself does its work.
		self::assertSame(Http::STATUS_OK, $call($this->controller())->getStatus());
		self::assertNotSame($before, $this->stored());
	}

	/** Same attributes as the claim: signed by AppAPI, no page of a browser. */
	public function testTheRouteOfThePurgeIsGuardedLikeTheClaim(): void {
		$attributes = static fn (string $method): array => array_map(
			static fn (\ReflectionAttribute $attribute): array => [$attribute->getName(), array_diff_key($attribute->getArguments(), ['url' => ''])],
			(new \ReflectionMethod(QueueController::class, $method))->getAttributes(),
		);
		self::assertSame($attributes('claim'), $attributes('claimPurge'));
		self::assertContains(\OCP\AppFramework\Http\Attribute\ExAppRequired::class, array_column($attributes('claimPurge'), 0));
	}

	public function testThePurgeRunsBesideATaskThatHoldsTheSlot(): void {
		$running = $this->claimedAnalyze();
		$ended = $this->ended();

		$data = self::data($this->controller()->claimPurge());

		self::assertSame([$ended->getId(), 'purge'], [$data['jobId'], $data['task']]);
		self::assertSame(Http::STATUS_OK, $this->controller()->progress($running['jobId'], $running['token'], 'fetching')->getStatus());
	}

	public function testProgressWithAForeignTokenIs409(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller()->progress($claim['jobId'], str_repeat('0', 32), 'fetching', null, null);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
	}

	public function testProgressWithAnUnknownStageIs400(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller()->progress($claim['jobId'], $claim['token'], 'uploading', null, null);
		self::assertSame(Http::STATUS_BAD_REQUEST, $response->getStatus());
	}

	public function testProgressWithCountsOutOfRangeIs400(): void {
		$claim = $this->claimedAnalyze();
		$controller = $this->controller();
		self::assertSame(Http::STATUS_BAD_REQUEST, $controller->progress($claim['jobId'], $claim['token'], 'rendering', -1, 3)->getStatus());
		self::assertSame(Http::STATUS_BAD_REQUEST, $controller->progress($claim['jobId'], $claim['token'], 'rendering', 4, 3)->getStatus());
		self::assertSame(Http::STATUS_BAD_REQUEST, $controller->progress($claim['jobId'], $claim['token'], 'rendering', 0, 100001)->getStatus());
	}

	public function testProgressStoresStageAndCountsAndExtendsTheLease(): void {
		$claim = $this->claimedAnalyze();
		$before = $this->job($claim['jobId'])->getLeaseUntil();
		$this->clock += 30;

		$response = $this->controller()->progress($claim['jobId'], $claim['token'], 'rendering', 1, 3);

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame('rendering', $job->getStage());
		self::assertSame(1, $job->getPagesDone());
		self::assertSame(3, $job->getPagesTotal());
		self::assertGreaterThan($before, $job->getLeaseUntil());
	}

	/**
	 * The job ends after its lease was extended and before the progress is
	 * stored: the ended job keeps what it has, above all no lease that would
	 * hold back its purge (04-40, IN-01).
	 */
	public function testProgressForAJobThatEndsMeanwhileIs409(): void {
		$claim = $this->claimedAnalyze();
		$this->clock += 5;
		$ended = $this->endsWhileStored($claim['jobId']);

		$response = $this->controller()->progress($claim['jobId'], $claim['token'], 'rendering', 1, 3);

		self::assertNull($this->atTheSecondLook);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame($ended->rows, $this->stored());
		self::assertSame('purge', self::data($this->controller()->claim())['task']);
	}

	/** Two equal reports in one second: the second changes nothing and is no failure. */
	public function testTheSameProgressTwiceInASecondIsTakenTwice(): void {
		$claim = $this->claimedAnalyze();
		foreach ([1, 2] as $time) {
			$response = $this->controller()->progress($claim['jobId'], $claim['token'], 'rendering', 1, 3);
			self::assertSame(Http::STATUS_OK, $response->getStatus(), "report {$time}");
		}
		self::assertSame(['rendering', 1], [$this->job($claim['jobId'])->getStage(), $this->job($claim['jobId'])->getPagesDone()]);
	}

	/** Nothing to store does not mean that the job is still there. */
	public function testTheSameProgressForAJobThatEndsMeanwhileIs409(): void {
		$claim = $this->claimedAnalyze();
		self::assertSame(Http::STATUS_OK, $this->controller()->progress($claim['jobId'], $claim['token'], 'rendering', 1, 3)->getStatus());
		$ended = $this->endsWhileStored($claim['jobId']);

		$response = $this->controller()->progress($claim['jobId'], $claim['token'], 'rendering', 1, 3);

		self::assertNull($this->atTheSecondLook);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame($ended->rows, $this->stored());
	}

	/**
	 * The next progress looks at the clock for the second time when the lease
	 * is extended and nothing is stored yet: the user deletes the file then.
	 */
	private function endsWhileStored(int $jobId): object {
		$ended = new \stdClass();
		$this->atTheSecondLook = function () use ($jobId, $ended): void {
			self::assertTrue($this->service->toCancelled($this->job($jobId), Reason::OriginalDeleted));
			$ended->rows = $this->stored();
		};
		return $ended;
	}

	public function testProgressAfterTheLeaseRanOutIs409(): void {
		$claim = $this->claimedAnalyze();
		$this->clock += 10_000;
		$response = $this->controller()->progress($claim['jobId'], $claim['token'], 'fetching', null, null);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
	}

	public function testAckReviewWithTheSameEtagMovesTheJobToReview(): void {
		$claim = $this->claimedAnalyze();

		$response = $this->ackReview($claim);

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame(Status::Review, $job->getStatusEnum());
		self::assertSame(992, $job->getImageWidth());
		self::assertSame(1403, $job->getImageHeight());
		self::assertSame(3, $job->getPagesTotal());
		self::assertNull($job->getClaimToken());
		self::assertSame(['review_ready'], $this->subjects());
	}

	public function testAckReviewWithAnotherSeenEtagMakesTheJobStale(): void {
		$claim = $this->claimedAnalyze();

		$response = $this->ackReview($claim, 'etag-0');

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['reason' => 'original_changed'], self::data($response));
		self::assertSame(Status::Stale, $this->job($claim['jobId'])->getStatusEnum());
		self::assertNotContains('review_ready', $this->subjects());
	}

	public function testAckReviewWhenTheFileChangedMeanwhileMakesTheJobStale(): void {
		$claim = $this->claimedAnalyze();
		$this->etag = 'etag-2';

		$response = $this->ackReview($claim);

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(Status::Stale, $this->job($claim['jobId'])->getStatusEnum());
		self::assertSame(['job_stale'], $this->subjects());
	}

	public function testAckReviewWithAnImageOutOfRangeIs400(): void {
		$claim = $this->claimedAnalyze();
		self::assertSame(Http::STATUS_BAD_REQUEST, $this->ackReview($claim, 'etag-1', ['width' => 0, 'height' => 10])->getStatus());
		self::assertSame(Http::STATUS_BAD_REQUEST, $this->ackReview($claim, 'etag-1', ['width' => 20001, 'height' => 10])->getStatus());
		self::assertSame(Http::STATUS_BAD_REQUEST, $this->ackReview($claim, 'etag-1', ['width' => '992', 'height' => 10])->getStatus());
		self::assertSame(Http::STATUS_BAD_REQUEST, $this->ackReview($claim, 'etag-1', null)->getStatus());
		self::assertSame(Status::Analyzing, $this->job($claim['jobId'])->getStatusEnum());
	}

	public function testAckFailedWithoutOrWithAnUnknownReasonIs400(): void {
		$claim = $this->claimedAnalyze();
		$controller = $this->controller();
		self::assertSame(Http::STATUS_BAD_REQUEST, $controller->ack($claim['jobId'], $claim['token'], 'failed', null, null, null, null, null)->getStatus());
		self::assertSame(Http::STATUS_BAD_REQUEST, $controller->ack($claim['jobId'], $claim['token'], 'failed', 'disk full at /tmp', null, null, null, null)->getStatus());
		self::assertSame(Status::Analyzing, $this->job($claim['jobId'])->getStatusEnum());

		self::assertSame(Http::STATUS_OK, $controller->ack($claim['jobId'], $claim['token'], 'failed', 'render_failed', null, null, null, null)->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame(Status::Failed, $job->getStatusEnum());
		self::assertSame('render_failed', $job->getReason());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		// An error still notifies, once (control for the refusals below).
		self::assertSame(['job_failed'], $this->subjects());
	}

	public function testAnUnknownResultIs400(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller()->ack($claim['jobId'], $claim['token'], 'published', null, null, null, null, null);
		self::assertSame(Http::STATUS_BAD_REQUEST, $response->getStatus());
	}

	public function testAckConfirmFromAnalyzingWaitsForTheInitiator(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller()->ack($claim['jobId'], $claim['token'], 'confirm', null, null, null, null, null);
		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame(Status::Confirm, $job->getStatusEnum());
		self::assertNull($job->getTaskEnum());
		self::assertContains(JobEventMapper::ACTION_SIGNATURE_NOTICE, $this->actions($claim['jobId']));
		self::assertSame([], $this->sent);
	}

	public function testAckConfirmOutsideAnalyzeIs409(): void {
		$claim = $this->claimedApply();
		$response = $this->controller()->ack($claim['jobId'], $claim['token'], 'confirm', null, null, null, null, null);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(Status::Applying, $this->job($claim['jobId'])->getStatusEnum());
	}

	public function testAClaimNamesTheExpectedFormatOfEachType(): void {
		foreach ([
			'application/pdf' => 'pdf',
			'application/vnd.openxmlformats-officedocument.wordprocessingml.document' => 'docx',
			'application/vnd.oasis.opendocument.text' => 'odt',
		] as $mime => $format) {
			$this->cleanTables();
			$this->mime = $mime;
			self::assertNotNull($this->service->start('alice', 42)['job']);
			self::assertSame($format, self::data($this->controller()->claim())['expected'], $mime);
		}
	}

	public function testAFileOfAnotherTypeByNowHasNoExpectedFormat(): void {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$this->mime = 'image/png';
		self::assertNull(self::data($this->controller()->claim())['expected']);
	}

	public function testTheClaimSaysConfirmedOnlyAfterTheConfirmation(): void {
		$claim = $this->claimedAnalyze();
		$this->controller()->ack($claim['jobId'], $claim['token'], 'confirm', null, null, null, null, null);
		$this->service->confirmSignature($this->job($claim['jobId']), 'alice');

		$again = self::data($this->controller()->claim());
		self::assertSame($claim['jobId'], $again['jobId']);
		self::assertTrue($again['confirmed']);
	}

	public function testApplyClaimsCarryNoPrecheckFields(): void {
		$claim = $this->claimedAnalyze();
		$this->ackReview($claim);
		$this->service->toApproved($this->job($claim['jobId']), 'alice');
		$data = self::data($this->controller()->claim());
		self::assertSame('apply', $data['task']);
		self::assertArrayNotHasKey('expected', $data);
		self::assertArrayNotHasKey('confirmed', $data);
	}

	/**
	 * @return list<array{0: mixed, 1: mixed, 2: mixed}>
	 */
	public static function badFlags(): array {
		return [
			['yes', null, null],
			[1, null, null],
			[null, -1, null],
			[null, 10001, null],
			[null, '3', null],
			[null, 2.5, null],
			[null, null, 'true'],
		];
	}

	#[\PHPUnit\Framework\Attributes\DataProvider('badFlags')]
	public function testAckReviewWithAFlagOutOfTypeOrRangeIs400(mixed $macros, mixed $links, mixed $owner): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller()->ack(
			$claim['jobId'], $claim['token'], 'review', null, 3, 'etag-1', ['width' => 992, 'height' => 1403], null,
			$macros, $links, $owner, [],
		);
		self::assertSame(Http::STATUS_BAD_REQUEST, $response->getStatus());
		self::assertSame(Status::Analyzing, $this->job($claim['jobId'])->getStatusEnum());
	}

	public function testAckReviewRecordsTheFlagsItGot(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller()->ack(
			$claim['jobId'], $claim['token'], 'review', null, 3, 'etag-1', ['width' => 992, 'height' => 1403], null,
			true, 10000, true, [],
		);
		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$actions = $this->actions($claim['jobId']);
		self::assertContains(JobEventMapper::ACTION_MACROS_REMOVED, $actions);
		self::assertContains(JobEventMapper::ACTION_EXTERNAL_LINKS_REMOVED, $actions);
		self::assertContains(JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED, $actions);
		self::assertSame(Status::Review, $this->job($claim['jobId'])->getStatusEnum());
	}

	public function testAckReviewWithoutFlagsRecordsNone(): void {
		$claim = $this->claimedAnalyze();
		self::assertSame(Http::STATUS_OK, $this->ackReview($claim)->getStatus());
		$actions = $this->actions($claim['jobId']);
		self::assertNotContains(JobEventMapper::ACTION_MACROS_REMOVED, $actions);
		self::assertNotContains(JobEventMapper::ACTION_EXTERNAL_LINKS_REMOVED, $actions);
		self::assertNotContains(JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED, $actions);
	}

	// -- hints of the review ack (plan 03-08) -----------------------------------

	/**
	 * A hint in the form of Hint.to_answer() of the container.
	 *
	 * @return array<string, mixed>
	 */
	private static function hint(string $type = 'white_text', mixed $page = 2, mixed $rect = [0, 10, 500, 600], mixed $count = 12): array {
		return ['type' => $type, 'page' => $page, 'rect' => $rect, 'count' => $count];
	}

	/**
	 * One case per rule, against a job of three pages. Every value is
	 * written out here, none is read from the product.
	 *
	 * @return array<string, array{0: mixed}>
	 */
	public static function badHints(): array {
		$tooMany = array_fill(0, 201, ['type' => 'tiny_text', 'page' => 1, 'rect' => null, 'count' => 1]);
		return [
			'a word outside HintType' => [[self::hint('Max Mustermann')]],
			'a word in another case' => [[self::hint('White_Text')]],
			'an extra field' => [[self::hint() + ['snippet' => 'Max Mustermann']]],
			'a missing field' => [[['type' => 'white_text', 'page' => 2, 'count' => 12]]],
			'page 0' => [[self::hint(page: 0)]],
			'a page beyond pagesTotal' => [[self::hint(page: 4)]],
			'a rectangle side above 10000' => [[self::hint(rect: [0, 10, 10001, 600])]],
			'a negative rectangle side' => [[self::hint(rect: [-1, 10, 500, 600])]],
			'a rectangle without a page' => [[self::hint(page: null)]],
			'x0 above x1' => [[self::hint(rect: [600, 10, 500, 600])]],
			'y0 above y1' => [[self::hint(rect: [0, 700, 500, 600])]],
			'a rectangle of three' => [[self::hint(rect: [0, 10, 500])]],
			'count 0' => [[self::hint(count: 0)]],
			'count above 10000000' => [[self::hint(count: 10000001)]],
			'201 entries' => [$tooMany],
			'text instead of a number' => [[self::hint(count: '12')]],
			'a float page' => [[self::hint(page: 2.0)]],
			'the field missing' => [null],
			'an object instead of a list' => [['first' => self::hint()]],
			'a hint that is no object' => [['white_text']],
		];
	}

	#[\PHPUnit\Framework\Attributes\DataProvider('badHints')]
	public function testAckReviewWithHintsOutOfShapeIs400WithoutAnyChange(mixed $hints): void {
		$claim = $this->claimedAnalyze();
		$before = $this->actions($claim['jobId']);

		$response = $this->ackReview($claim, hints: $hints);

		self::assertSame(Http::STATUS_BAD_REQUEST, $response->getStatus());
		self::assertSame(Status::Analyzing, $this->job($claim['jobId'])->getStatusEnum());
		self::assertSame(0, $this->hints->countForJob($claim['jobId']));
		self::assertSame($before, $this->actions($claim['jobId']));
		self::assertSame([], $this->sent);
	}

	public function testAckReviewStoresThreeHintsInTheFormOfTheAck(): void {
		$claim = $this->claimedAnalyze();
		$hints = [
			['type' => 'white_text', 'page' => 2, 'rect' => [0, 10, 500, 600], 'count' => 12],
			['type' => 'document_properties', 'page' => null, 'rect' => null, 'count' => 1],
			['type' => 'comments', 'page' => 3, 'rect' => null, 'count' => 10000000],
		];

		$response = $this->ackReview($claim, hints: $hints);

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertSame(Status::Review, $this->job($claim['jobId'])->getStatusEnum());
		self::assertSame($hints, $this->hints->findForJob($claim['jobId']));
		self::assertSame(3, $this->hints->countForJob($claim['jobId']));
	}

	public function testAckReviewTakesTheEdgesOfEveryRange(): void {
		$claim = $this->claimedAnalyze();
		$hints = [
			['type' => 'ocr_low_resolution', 'page' => 1, 'rect' => [0, 0, 10000, 10000], 'count' => 1],
			['type' => 'tiny_text', 'page' => 3, 'rect' => [5, 5, 5, 5], 'count' => 1],
		];

		self::assertSame(Http::STATUS_OK, $this->ackReview($claim, hints: $hints)->getStatus());
		self::assertSame($hints, $this->hints->findForJob($claim['jobId']));
	}

	public function testAckReviewTakesAnEmptyHintList(): void {
		$claim = $this->claimedAnalyze();

		$response = $this->ackReview($claim, hints: []);

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertSame(Status::Review, $this->job($claim['jobId'])->getStatusEnum());
		self::assertSame(0, $this->hints->countForJob($claim['jobId']));
	}

	public function testAckReviewTakesExactlyTwoHundredHints(): void {
		$claim = $this->claimedAnalyze();
		$hints = array_fill(0, 200, ['type' => 'tiny_text', 'page' => 1, 'rect' => null, 'count' => 1]);

		self::assertSame(Http::STATUS_OK, $this->ackReview($claim, hints: $hints)->getStatus());
		self::assertSame(200, $this->hints->countForJob($claim['jobId']));
	}

	/**
	 * The words of a refused file, written out (not read from the product).
	 *
	 * @return list<array{0: string}>
	 */
	public static function precheckReasons(): array {
		return [['unsafe_content'], ['wrong_type'], ['damaged'], ['too_large'], ['encrypted_document'], ['encrypted_pdf'], ['too_many_pages'], ['unsupported_format']];
	}

	#[\PHPUnit\Framework\Attributes\DataProvider('precheckReasons')]
	public function testAckFailedTakesThePrecheckReasons(string $reason): void {
		$claim = $this->claimedAnalyze();
		$response = $this->controller()->ack($claim['jobId'], $claim['token'], 'failed', $reason, null, null, null, null);
		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame(Status::Failed, $job->getStatusEnum());
		self::assertSame($reason, $job->getReason());
		self::assertSame(Task::Purge, $job->getTaskEnum());
		// D-02-02: the file card names the reason, no notification on top.
		self::assertSame([], $this->sent);
	}

	public function testAckWithAForeignTokenIs409(): void {
		$claim = $this->claimedAnalyze();
		$response = $this->ackReview(['jobId' => $claim['jobId'], 'token' => str_repeat('f', 32)]);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(Status::Analyzing, $this->job($claim['jobId'])->getStatusEnum());
	}

	public function testAckVerifiedWithABrokenChecksumIs400AndQueuesNothing(): void {
		$claim = $this->claimedApply();
		$controller = $this->controller();
		foreach ([['sha256' => 'abc', 'size' => 10], ['sha256' => strtoupper(self::SHA), 'size' => 10], ['sha256' => self::SHA, 'size' => 0], ['sha256' => self::SHA, 'size' => 33554433], null] as $output) {
			$response = $controller->ack($claim['jobId'], $claim['token'], 'verified', null, null, null, null, $output);
			self::assertSame(Http::STATUS_BAD_REQUEST, $response->getStatus());
		}
		self::assertSame([], $this->queued);
		self::assertSame(Status::Applying, $this->job($claim['jobId'])->getStatusEnum());
	}

	public function testAckVerifiedQueuesThePublishJob(): void {
		$claim = $this->claimedApply();

		$response = $this->controller()->ack($claim['jobId'], $claim['token'], 'verified', null, null, null, null, ['sha256' => self::SHA, 'size' => 2048]);

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame(Status::Verified, $job->getStatusEnum());
		self::assertSame(self::SHA, $job->getOutputSha256());
		self::assertSame(2048, $job->getOutputSize());
		self::assertSame([['OCA\\PiiRedaction\\BackgroundJob\\PublishJob', ['jobId' => $claim['jobId']]]], $this->queued);
	}

	/**
	 * State and background job are stored together: without the background job
	 * the container has to report again, or nobody would ever place the copy.
	 */
	public function testAPublishJobThatCannotBeQueuedTakesTheVerifiedStateBack(): void {
		$claim = $this->claimedApply();
		$before = $this->stored();
		$actions = $this->actions($claim['jobId']);
		$fails = new \RuntimeException('no job list');
		$jobList = Server::get(IJobList::class);
		$this->adding = static function (mixed $job, mixed $argument) use ($jobList, &$fails): void {
			$jobList->add($job, $argument);
			if ($fails !== null) {
				throw $fails;
			}
		};
		$ack = fn (): DataResponse => $this->controller()->ack($claim['jobId'], $claim['token'], 'verified', null, null, null, null, ['sha256' => self::SHA, 'size' => 2048]);

		$caught = null;
		try {
			$ack();
		} catch (\RuntimeException $caught) {
		}

		// Not caught by the app, so the server answers 500 (ocs/v1.php).
		self::assertSame($fails, $caught);
		self::assertSame($before, $this->stored());
		self::assertSame($actions, $this->actions($claim['jobId']));
		self::assertFalse($jobList->has(PublishJob::class, ['jobId' => $claim['jobId']]));

		$fails = null;
		self::assertSame(Http::STATUS_OK, $ack()->getStatus());
		self::assertSame(Status::Verified, $this->job($claim['jobId'])->getStatusEnum());
		self::assertCount(1, [...$jobList->getJobsIterator(PublishJob::class, null, 0)]);
	}

	public function testAckPurgedEndsThePurgeTask(): void {
		$claim = $this->claimedAnalyze();
		$this->controller()->ack($claim['jobId'], $claim['token'], 'failed', 'render_failed', null, null, null, null);
		$purge = self::data($this->controller()->claim());
		self::assertSame('purge', $purge['task']);

		$response = $this->controller()->ack($purge['jobId'], $purge['token'], 'purged', null, null, null, null, null);

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertNull($job->getTask());
		self::assertSame(Status::Failed, $job->getStatusEnum());
	}

	/** @return iterable<string, array{0: string}> */
	public static function lateAcks(): iterable {
		foreach (['review', 'confirm', 'failed', 'verified'] as $result) {
			yield $result => [$result];
		}
	}

	/**
	 * The job ends between the look at it and the end of the ack: the
	 * container gets the refusal it knows, and no copy is placed.
	 */
	#[DataProvider('lateAcks')]
	public function testAnAckForAJobThatEndedMeanwhileIs409(string $result): void {
		$claim = $result === 'verified' ? $this->claimedApply() : $this->claimedAnalyze();
		$this->meanwhile = fn () => $this->service->toStale($this->job($claim['jobId']));

		$response = $result === 'review' ? $this->ackReview($claim) : $this->controller()->ack(
			$claim['jobId'], $claim['token'], $result, 'render_failed', null, null, null, ['sha256' => str_repeat('a', 64), 'size' => 10],
		);

		self::assertNull($this->meanwhile);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(Status::Stale, $this->job($claim['jobId'])->getStatusEnum());
		self::assertSame([], $this->queued);
	}

	/**
	 * What the container reports with a review belongs to that review. When
	 * the job ended meanwhile, neither the flags nor the hints are stored.
	 */
	public function testTheFlagsAndHintsOfALateReviewAreNotStored(): void {
		$claim = $this->claimedAnalyze();
		$this->meanwhile = fn () => $this->service->toStale($this->job($claim['jobId']));

		$response = $this->controller()->ack(
			$claim['jobId'], $claim['token'], 'review', null, 3, 'etag-1', ['width' => 992, 'height' => 1403], null,
			macrosRemoved: true, externalLinksRemoved: 2, ownerProtectionDropped: true,
			hints: [['type' => 'comments', 'page' => null, 'rect' => null, 'count' => 1]],
		);

		self::assertNull($this->meanwhile);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['queued', 'stale'], $this->actions($claim['jobId']));
		self::assertSame([], $this->hints->findForJob($claim['jobId']));
	}

	/**
	 * The container was held up for longer than its lease, and between the
	 * look at its token and the end of its ack the job is handed out again.
	 * The state is the same as before, only the claim is another one.
	 */
	#[DataProvider('lateAcks')]
	public function testAnAckDoesNotEndTheNextClaimOfTheSameJob(string $result): void {
		$claim = $result === 'verified' ? $this->claimedApply() : $this->claimedAnalyze();
		$again = null;
		$this->meanwhile = function () use (&$again): void {
			$this->clock += max(JobMapper::LEASE_ANALYZE, JobMapper::LEASE_APPLY);
			$again = $this->mapper->claimNext();
		};

		$response = $result === 'review' ? $this->ackReview($claim) : $this->controller()->ack(
			$claim['jobId'], $claim['token'], $result, 'render_failed', null, null, null, ['sha256' => str_repeat('a', 64), 'size' => 10],
		);

		self::assertNotNull($again);
		self::assertSame($claim['jobId'], $again['job']->getId());
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame($result === 'verified' ? Status::Applying : Status::Analyzing, $job->getStatusEnum());
		self::assertSame($again['token'], $job->getClaimToken());
		self::assertSame($again['job']->getLeaseUntil(), $job->getLeaseUntil());
		self::assertSame([], $this->queued);

		// And the one who holds it now can finish it.
		$held = ['jobId' => $claim['jobId'], 'token' => $again['token']];
		$response = $result === 'verified'
			? $this->controller()->ack($held['jobId'], $held['token'], 'verified', output: ['sha256' => str_repeat('b', 64), 'size' => 10])
			: $this->ackReview($held);
		self::assertSame(Http::STATUS_OK, $response->getStatus());
	}

	/**
	 * Its stage and its page counters belong to its claim as well: here the
	 * job is handed out again after the report extended its lease.
	 */
	public function testAReportDoesNotTouchTheNextClaimOfTheSameJob(): void {
		$claim = $this->claimedAnalyze();
		$again = null;
		$next = function () use (&$again): void {
			$this->clock += JobMapper::LEASE_ANALYZE;
			$again = $this->mapper->claimNext();
		};
		// The third look at the clock: after the check of the lease and its extension.
		$this->meanwhile = function () use ($next): void {
			$this->meanwhile = function () use ($next): void {
				$this->meanwhile = $next;
			};
		};

		$response = $this->controller()->progress($claim['jobId'], $claim['token'], 'checking', 2, 3);

		self::assertNotNull($again);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		$job = $this->job($claim['jobId']);
		self::assertSame([$again['token'], 'waiting', null], [$job->getClaimToken(), $job->getStage(), $job->getPagesDone()]);
	}
}
