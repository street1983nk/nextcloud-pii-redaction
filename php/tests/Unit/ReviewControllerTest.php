<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Controller\ReviewController;
use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Service\NotificationSender;
use OCP\AppFramework\Http;
use OCP\AppFramework\Http\DataDisplayResponse;
use OCP\AppFramework\Http\JSONResponse;
use OCP\AppFramework\Http\Response;
use OCP\AppFramework\Http\TemplateResponse;
use OCP\AppFramework\Services\IInitialState;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\IL10N;
use OCP\IRequest;
use OCP\IUser;
use OCP\IUserSession;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * Every state of the review page (UI-SPEC Fläche 2) with its HTTP status,
 * the page image proxy and the placeholder action, with the real JobService
 * and FileAccess against the database of the test instance.
 */
#[CoversClass(ReviewController::class)]
final class ReviewControllerTest extends TestCase {
	use JobServiceFactory;

	private const PNG = "\x89PNG\r\n\x1a\nPIXELS";

	private ?string $signedIn = 'alice';
	/** @var array<string, mixed>|null */
	private ?array $initial = null;

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
		$this->initial = null;
	}

	protected function tearDown(): void {
		$this->cleanTables();
		parent::tearDown();
	}

	private function controller(): ReviewController {
		$session = $this->createMock(IUserSession::class);
		$session->method('getUser')->willReturnCallback(function (): ?IUser {
			if ($this->signedIn === null) {
				return null;
			}
			$user = $this->createMock(IUser::class);
			$user->method('getUID')->willReturn($this->signedIn);
			return $user;
		});
		$initialState = $this->createMock(IInitialState::class);
		$initialState->method('provideInitialState')->willReturnCallback(function (string $key, mixed $data): void {
			self::assertSame('review', $key);
			$this->initial = $data;
		});
		$l10n = $this->createMock(IL10N::class);
		$l10n->method('t')->willReturnCallback(
			static fn (string $text, mixed $parameters = []): string => vsprintf($text, is_array($parameters) ? $parameters : [$parameters]),
		);
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturnCallback(fn (): int => $this->clock);
		$time->method('getDateTime')->willReturnCallback(fn (): \DateTime => new \DateTime('@' . $this->clock));

		return new ReviewController(
			$this->createMock(IRequest::class),
			$session,
			$this->service,
			$this->exApp,
			new NotificationSender($this->notificationManager(), $this->mapper, $this->db, $time, $this->createMock(LoggerInterface::class)),
			$this->events,
			$initialState,
			$l10n,
			$this->createMock(LoggerInterface::class),
		);
	}

	private function started(): Job {
		$job = $this->service->start('alice', 42)['job'];
		self::assertNotNull($job);
		return $job;
	}

	private function inReview(): Job {
		$this->started();
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->toReview($claim['job'], 3, 992, 1403);
		return $this->mapper->find($claim['job']->getId());
	}

	/** @return array<string, mixed> */
	private function initial(): array {
		self::assertIsArray($this->initial);
		return $this->initial;
	}

	private static function assertGuarded(Response $response): void {
		$headers = $response->getHeaders();
		self::assertSame('private, no-store', $headers['Cache-Control'] ?? null);
		self::assertSame('nosniff', $headers['X-Content-Type-Options'] ?? null);
	}

	private static function title(TemplateResponse $response): string {
		$title = $response->getParams()['pageTitle'] ?? null;
		self::assertIsString($title);
		return $title;
	}

	// -- the page ---------------------------------------------------------------

	public function testAQueuedJobShowsItsStateAndNameWithoutAnImage(): void {
		$job = $this->started();

		$response = $this->controller()->page($job->getId());

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertSame('review', $response->getTemplateName());
		$initial = $this->initial();
		self::assertSame('job', $initial['state']);
		self::assertSame('queued', $initial['status']);
		self::assertSame('Bescheid.pdf', $initial['fileName']);
		self::assertSame(42, $initial['fileId']);
		self::assertArrayNotHasKey('image', $initial);
		self::assertSame('Review: Bescheid.pdf', self::title($response));
	}

	public function testAJobInReviewCarriesTheImageSize(): void {
		$job = $this->inReview();

		$this->controller()->page($job->getId());

		$initial = $this->initial();
		self::assertSame('review', $initial['status']);
		self::assertSame(['width' => 992, 'height' => 1403], $initial['image']);
		self::assertSame(3, $initial['pagesTotal']);
		self::assertFalse($initial['macrosRemoved']);
		self::assertFalse($initial['signatureConfirmed']);
		self::assertFalse($initial['ownerProtectionDropped']);
	}

	public function testAJobInReviewCarriesTheMacroFlag(): void {
		$this->started();
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->recordAckFlags($claim['job'], true, 0, false);
		$this->service->toReview($claim['job'], 3, 992, 1403);

		$this->controller()->page($claim['job']->getId());

		self::assertTrue($this->initial()['macrosRemoved']);
		self::assertFalse($this->initial()['signatureConfirmed']);
		self::assertFalse($this->initial()['ownerProtectionDropped']);
	}

	/**
	 * L-02-07: the initial state carries the lost owner protection, so the note
	 * is on the page the moment it loads, without waiting for the first poll.
	 */
	public function testAJobInReviewCarriesTheOwnerProtectionFlag(): void {
		$this->started();
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->recordAckFlags($claim['job'], false, 0, true);
		$this->service->toReview($claim['job'], 3, 992, 1403);

		$this->controller()->page($claim['job']->getId());

		$initial = $this->initial();
		self::assertTrue($initial['ownerProtectionDropped']);
		self::assertFalse($initial['macrosRemoved']);
		self::assertFalse($initial['signatureConfirmed']);
	}

	public function testAForeignUserGetsA404WithoutAnyName(): void {
		$job = $this->started();
		$this->signedIn = 'bob';

		$response = $this->controller()->page($job->getId());

		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertSame(['state' => 'unavailable'], $this->initial());
		self::assertSame('Review', self::title($response));
		self::assertStringNotContainsString('Bescheid', (string)json_encode($response->getParams()));
	}

	public function testAnUnknownJobGetsTheSame404(): void {
		$response = $this->controller()->page(987654);
		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertSame(['state' => 'unavailable'], $this->initial());
	}

	public function testAFileNoLongerReadableGetsTheSame404(): void {
		$job = $this->started();
		$this->readable = false;

		$response = $this->controller()->page($job->getId());

		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertSame(['state' => 'unavailable'], $this->initial());
	}

	public function testADeletedOriginalShowsTheCancelledStateWithoutAName(): void {
		$job = $this->started();
		$this->service->toCancelled($job, Reason::OriginalDeleted);
		$this->readable = false;

		$response = $this->controller()->page($job->getId());

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$initial = $this->initial();
		self::assertSame('cancelled', $initial['status']);
		self::assertSame('original_deleted', $initial['reason']);
		self::assertArrayNotHasKey('fileName', $initial);
		self::assertSame('Review', self::title($response));
		self::assertStringNotContainsString('Bescheid', (string)json_encode([$initial, $response->getParams()]));
	}

	/** The job ended because the file is out of reach: the page says so, and nothing about the file. */
	public function testAFileOutOfReachShowsWhyTheJobEndedAndNothingElse(): void {
		$job = $this->outOfReach($this->inReview());
		$before = count($this->dismissed);

		$response = $this->controller()->page($job->getId());

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertGuarded($response);
		self::assertSame([
			'state' => 'job',
			'jobId' => $job->getId(),
			'status' => 'failed',
			'reason' => 'not_readable',
			'createdAt' => $job->getCreatedAt(),
			'backendReady' => true,
			'recheck' => 'missing',
		], $this->initial());
		self::assertSame('Review', self::title($response));
		self::assertStringNotContainsString('Bescheid', (string)json_encode([$this->initial(), $response->getParams()]));
		self::assertSame(['job:' . $job->getId()], array_slice($this->dismissed, $before));
	}

	public function testAForeignUserLearnsNothingOfAFileOutOfReach(): void {
		$job = $this->outOfReach($this->inReview());
		foreach (['bob', null] as $uid) {
			$this->signedIn = $uid;
			$before = count($this->dismissed);

			$response = $this->controller()->page($job->getId());

			self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
			self::assertSame(['state' => 'unavailable'], $this->initial());
			self::assertSame($before, count($this->dismissed));
		}
	}

	/** Without the right to read, only a job that ended for that reason has a page. */
	public function testEveryOtherStateWithoutTheRightToReadStaysA404(): void {
		$job = $this->inReview();
		$this->readable = false;
		foreach (self::statesOutOfReach() as [$status, $reason]) {
			if ([$status, $reason] === [Status::Cancelled, Reason::OriginalDeleted]) {
				continue;
			}
			$this->put($job, $status, $reason);

			$response = $this->controller()->page($job->getId());

			self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus(), $status->value . ' ' . $reason?->value);
			self::assertSame(['state' => 'unavailable'], $this->initial());
		}
	}

	/** The page opens, the image and every action stay closed. */
	public function testAFileOutOfReachOpensNoOtherRoute(): void {
		$job = $this->outOfReach($this->inReview());
		$this->pagePng = self::PNG;
		$controller = $this->controller();

		$responses = [
			$controller->pageImage($job->getId(), 1),
			$controller->placeholder($job->getId()),
			$controller->hintsSeen($job->getId()),
			$controller->confirmSignature($job->getId()),
			$controller->declineSignature($job->getId()),
		];

		foreach ($responses as $response) {
			self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
			self::assertStringNotContainsString('not_readable', $response->render());
		}
		self::assertSame([], $this->pageCalls);
		self::assertSame([Status::Failed, 'not_readable'], [$this->mapper->find($job->getId())->getStatusEnum(), $this->mapper->find($job->getId())->getReason()]);
	}

	public function testADownloadBlockShowsTheBlockedStateWithoutAnImage(): void {
		$job = $this->inReview();
		$this->downloadAllowed = false;

		$response = $this->controller()->page($job->getId());

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		$initial = $this->initial();
		self::assertSame('blocked', $initial['state']);
		self::assertSame('download_blocked', $initial['recheck']);
		self::assertArrayNotHasKey('image', $initial);
	}

	public function testAChangedFileShowsTheJobAsStale(): void {
		$job = $this->inReview();
		$this->etag = 'etag-2';

		$response = $this->controller()->page($job->getId());

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertSame('stale', $this->initial()['status']);
		self::assertSame('original_changed', $this->initial()['reason']);
		self::assertArrayNotHasKey('image', $this->initial());
	}

	public function testOpeningThePageDismissesTheNotification(): void {
		$job = $this->inReview();
		$before = count($this->dismissed);

		$this->controller()->page($job->getId());

		self::assertSame(['job:' . $job->getId()], array_slice($this->dismissed, $before));
	}

	// -- the page image ---------------------------------------------------------

	public function testThePageImageIsAGuardedPng(): void {
		$job = $this->inReview();
		$this->pagePng = self::PNG;

		$response = $this->controller()->pageImage($job->getId(), 1);

		self::assertInstanceOf(DataDisplayResponse::class, $response);
		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertSame(self::PNG, $response->getData());
		self::assertSame('image/png', $response->getHeaders()['Content-Type'] ?? null);
		self::assertGuarded($response);
		self::assertSame([[$job->getId(), 1, 'alice']], $this->pageCalls);
	}

	public function testAChangedFileAnswersTheImageWith409AndMakesTheJobStale(): void {
		$job = $this->inReview();
		$this->pagePng = self::PNG;
		$this->etag = 'etag-2';

		$response = $this->controller()->pageImage($job->getId(), 1);

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertGuarded($response);
		self::assertSame(Status::Stale, $this->mapper->find($job->getId())->getStatusEnum());
		self::assertSame([], $this->pageCalls);
	}

	public function testADownloadBlockAnswersTheImageWith403(): void {
		$job = $this->inReview();
		$this->pagePng = self::PNG;
		$this->downloadAllowed = false;

		$response = $this->controller()->pageImage($job->getId(), 1);

		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertGuarded($response);
		self::assertSame([], $this->pageCalls);
	}

	public function testTheImageAnswers404ForAForeignUserAnotherPageOrAnotherState(): void {
		$queued = $this->started();
		$this->pagePng = self::PNG;
		$response = $this->controller()->pageImage($queued->getId(), 1);
		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertGuarded($response);

		$this->cleanTables();
		$job = $this->inReview();
		// pagesTotal is 3: page 4 and page 0 are not pages of the job.
		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->pageImage($job->getId(), 4)->getStatus());
		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->pageImage($job->getId(), 0)->getStatus());
		$this->signedIn = 'bob';
		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->pageImage($job->getId(), 1)->getStatus());
		self::assertSame([], $this->pageCalls);
	}

	public function testNoUsableImageFromTheContainerAnswers502(): void {
		$job = $this->inReview();
		$this->pagePng = null;

		$response = $this->controller()->pageImage($job->getId(), 1);

		self::assertSame(Http::STATUS_BAD_GATEWAY, $response->getStatus());
		self::assertGuarded($response);
	}

	// -- the placeholder action -------------------------------------------------

	public function testThePlaceholderApprovesAJobInReview(): void {
		$job = $this->inReview();

		$response = $this->controller()->placeholder($job->getId());

		self::assertSame(Http::STATUS_ACCEPTED, $response->getStatus());
		self::assertSame(['status' => 'approved'], $response->getData());
		self::assertSame(Status::Approved, $this->mapper->find($job->getId())->getStatusEnum());
		self::assertContains('placeholder_requested', $this->actions($job->getId()));
		self::assertGuarded($response);
	}

	public function testThePlaceholderIsRefusedOutsideReview(): void {
		$job = $this->started();

		$response = $this->controller()->placeholder($job->getId());

		self::assertInstanceOf(JSONResponse::class, $response);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(Status::Queued, $this->mapper->find($job->getId())->getStatusEnum());
	}

	public function testThePlaceholderWaitsForTheBackend(): void {
		$job = $this->inReview();
		$this->backendReady = false;

		$response = $this->controller()->placeholder($job->getId());

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['reason' => 'backend_unavailable'], $response->getData());
		self::assertSame(Status::Review, $this->mapper->find($job->getId())->getStatusEnum());
	}

	public function testThePlaceholderIsRefusedUnderABlockOrAfterAChange(): void {
		$job = $this->inReview();
		$this->downloadAllowed = false;
		self::assertSame(['reason' => 'download_blocked'], $this->controller()->placeholder($job->getId())->getData());

		$this->downloadAllowed = true;
		$this->etag = 'etag-2';
		$response = $this->controller()->placeholder($job->getId());
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['reason' => 'original_changed'], $response->getData());
		self::assertSame(Status::Stale, $this->mapper->find($job->getId())->getStatusEnum());
	}

	public function testThePlaceholderOfAForeignJobIs404(): void {
		$job = $this->inReview();
		$this->signedIn = 'bob';

		$response = $this->controller()->placeholder($job->getId());

		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertSame(Status::Review, $this->mapper->find($job->getId())->getStatusEnum());
	}

	// -- page images beyond page 1 (plan 03-10) ---------------------------------

	public function testPageTwoOfThreeComesFromTheContainerWithTheSameGuards(): void {
		$job = $this->inReview();
		$this->pagePng = self::PNG;

		$response = $this->controller()->pageImage($job->getId(), 2);

		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertGuarded($response);
		self::assertSame([[$job->getId(), 2, 'alice']], $this->pageCalls);
	}

	public function testTheLastPageIsServedAndTheOneAfterIsNot(): void {
		$job = $this->inReview();
		$this->pagePng = self::PNG;

		self::assertSame(Http::STATUS_OK, $this->controller()->pageImage($job->getId(), 3)->getStatus());
		$after = $this->controller()->pageImage($job->getId(), 4);
		self::assertSame(Http::STATUS_NOT_FOUND, $after->getStatus());
		self::assertGuarded($after);
		self::assertSame([[$job->getId(), 3, 'alice']], $this->pageCalls);
	}

	public function testPageTwoOfAForeignJobIs404WithoutAContainerCall(): void {
		$job = $this->inReview();
		$this->pagePng = self::PNG;
		$this->signedIn = 'bob';

		$response = $this->controller()->pageImage($job->getId(), 2);

		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertGuarded($response);
		self::assertSame([], $this->pageCalls);
	}

	// -- hints and their acknowledgment (plan 03-10, D-03-01) ---------------

	private const WHITE = ['type' => 'white_text', 'page' => 2, 'rect' => [1000, 2000, 3000, 2500], 'count' => 3];
	private const PROPS = ['type' => 'document_properties', 'page' => null, 'rect' => null, 'count' => 1];

	private function inReviewWithHints(): Job {
		$job = $this->inReview();
		$this->service->recordHints($job, [self::WHITE, self::PROPS]);
		return $job;
	}

	private function acknowledgments(int $jobId): int {
		return count(array_filter(
			$this->actions($jobId),
			static fn (string $action): bool => $action === 'hints_acknowledged',
		));
	}

	public function testThePageCarriesTheHintsAndTheOpenAcknowledgment(): void {
		$job = $this->inReviewWithHints();

		$this->controller()->page($job->getId());

		$state = $this->initial();
		self::assertSame([self::WHITE, self::PROPS], $state['hints']);
		self::assertFalse($state['hintsAcknowledged']);
	}

	public function testOutsideReviewThePageCarriesNoHints(): void {
		$job = $this->started();
		$this->service->recordHints($job, [self::WHITE]);

		$this->controller()->page($job->getId());

		$state = $this->initial();
		self::assertSame([], $state['hints']);
		self::assertFalse($state['hintsAcknowledged']);
	}

	public function testThePlaceholderWithHintsAndWithoutAcknowledgmentIs409(): void {
		$job = $this->inReviewWithHints();

		$response = $this->controller()->placeholder($job->getId());

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['status' => 'review', 'hintsPending' => true], $response->getData());
		self::assertGuarded($response);
		self::assertSame(Status::Review, $this->mapper->find($job->getId())->getStatusEnum());
		self::assertNotContains('placeholder_requested', $this->actions($job->getId()));
	}

	public function testThePlaceholderAfterTheAcknowledgmentIs202(): void {
		$job = $this->inReviewWithHints();
		$this->clock += 5;
		self::assertSame(Http::STATUS_OK, $this->controller()->hintsSeen($job->getId())->getStatus());

		$response = $this->controller()->placeholder($job->getId());

		self::assertSame(Http::STATUS_ACCEPTED, $response->getStatus());
		self::assertSame(Status::Approved, $this->mapper->find($job->getId())->getStatusEnum());
	}

	public function testAnAcknowledgmentOfAnEarlierListDoesNotOpenTheCopy(): void {
		$job = $this->inReviewWithHints();
		$this->clock += 5;
		$this->controller()->hintsSeen($job->getId());
		// A new analysis stored a new list after the acknowledgment.
		$this->clock += 60;
		$this->service->recordHints($job, [self::PROPS]);

		$response = $this->controller()->placeholder($job->getId());

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['status' => 'review', 'hintsPending' => true], $response->getData());
		self::assertSame(Status::Review, $this->mapper->find($job->getId())->getStatusEnum());

		// The second acknowledgment, for the new list, is written and counts.
		$this->clock += 5;
		self::assertSame(['hintsAcknowledged' => true], $this->controller()->hintsSeen($job->getId())->getData());
		self::assertSame(2, $this->acknowledgments($job->getId()));
		self::assertSame(Http::STATUS_ACCEPTED, $this->controller()->placeholder($job->getId())->getStatus());
	}

	public function testWithoutHintsThePlaceholderNeedsNoAcknowledgment(): void {
		$job = $this->inReview();

		$response = $this->controller()->placeholder($job->getId());

		self::assertSame(Http::STATUS_ACCEPTED, $response->getStatus());
		self::assertSame(0, $this->acknowledgments($job->getId()));
	}

	public function testTheAcknowledgmentIsStoredOnceWithTheUid(): void {
		$job = $this->inReviewWithHints();

		$first = $this->controller()->hintsSeen($job->getId());
		$second = $this->controller()->hintsSeen($job->getId());

		self::assertSame(Http::STATUS_OK, $first->getStatus());
		self::assertSame(['hintsAcknowledged' => true], $first->getData());
		self::assertGuarded($first);
		self::assertSame(Http::STATUS_OK, $second->getStatus());
		self::assertSame(1, $this->acknowledgments($job->getId()));

		$this->controller()->page($job->getId());
		self::assertTrue($this->initial()['hintsAcknowledged']);
	}

	/** The file was deleted between the look at the job and the click on it. */
	public function testTheAcknowledgmentOfAJobThatMovedOnIs409AndStoresNothing(): void {
		$job = $this->inReviewWithHints();
		$this->clock += 5;
		$row = null;
		$this->meanwhile = function () use ($job, &$row): void {
			self::assertTrue($this->service->toCancelled($this->mapper->find($job->getId()), Reason::OriginalDeleted));
			$row = $this->mapper->find($job->getId());
		};

		$response = $this->controller()->hintsSeen($job->getId());

		self::assertNull($this->meanwhile);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['status' => 'cancelled'], $response->getData());
		self::assertGuarded($response);
		self::assertSame(0, $this->acknowledgments($job->getId()));
		self::assertEquals($row, $this->mapper->find($job->getId()));
	}

	public function testTheAcknowledgmentOfAForeignJobIs404(): void {
		$job = $this->inReviewWithHints();
		$this->signedIn = 'bob';

		$response = $this->controller()->hintsSeen($job->getId());

		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertSame([], $response->getData());
		self::assertSame(0, $this->acknowledgments($job->getId()));
	}

	public function testTheAcknowledgmentOutsideReviewIs409(): void {
		$job = $this->started();
		$this->service->recordHints($job, [self::WHITE]);

		$response = $this->controller()->hintsSeen($job->getId());

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['status' => 'queued'], $response->getData());
		self::assertSame(0, $this->acknowledgments($job->getId()));
	}

	public function testTheAcknowledgmentWithoutHintsIs409(): void {
		$job = $this->inReview();

		$response = $this->controller()->hintsSeen($job->getId());

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['status' => 'review', 'hintsPending' => false], $response->getData());
		self::assertSame(0, $this->acknowledgments($job->getId()));
	}

	public function testTheAcknowledgmentUnderABlockOrAfterAChangeIsRefused(): void {
		$job = $this->inReviewWithHints();
		$this->downloadAllowed = false;
		self::assertSame(['reason' => 'download_blocked'], $this->controller()->hintsSeen($job->getId())->getData());

		$this->downloadAllowed = true;
		$this->etag = 'etag-2';
		$response = $this->controller()->hintsSeen($job->getId());
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['reason' => 'original_changed'], $response->getData());
		self::assertSame(0, $this->acknowledgments($job->getId()));
	}

	// -- the signature question (D-02-04) ------------------------------------

	private function inConfirm(): Job {
		$this->started();
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		$this->service->toConfirm($claim['job']);
		return $this->mapper->find($claim['job']->getId());
	}

	public function testTheInitiatorConfirmsTheSignatureLoss(): void {
		$job = $this->inConfirm();

		$response = $this->controller()->confirmSignature($job->getId());

		self::assertSame(Http::STATUS_ACCEPTED, $response->getStatus());
		self::assertSame(['status' => 'queued'], $response->getData());
		self::assertSame(Status::Queued, $this->mapper->find($job->getId())->getStatusEnum());
		self::assertContains('signature_confirmed', $this->actions($job->getId()));
		self::assertGuarded($response);
	}

	public function testTheInitiatorDeclinesAndTheJobEndsWithoutANotification(): void {
		$job = $this->inConfirm();
		$this->sent = [];

		$response = $this->controller()->declineSignature($job->getId());

		self::assertSame(Http::STATUS_ACCEPTED, $response->getStatus());
		self::assertSame(['status' => 'cancelled'], $response->getData());
		$after = $this->mapper->find($job->getId());
		self::assertSame(Status::Cancelled, $after->getStatusEnum());
		self::assertSame(Reason::SignatureDeclined, $after->getReasonEnum());
		self::assertSame([], $this->sent);
		self::assertGuarded($response);
	}

	public function testAForeignUserGetsTheSame404ForBothAnswers(): void {
		$job = $this->inConfirm();
		$this->signedIn = 'bob';

		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->confirmSignature($job->getId())->getStatus());
		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->declineSignature($job->getId())->getStatus());
		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->confirmSignature(999999)->getStatus());
		self::assertSame(Status::Confirm, $this->mapper->find($job->getId())->getStatusEnum());
	}

	public function testAFileNoLongerReadableAnswers404(): void {
		$job = $this->inConfirm();
		$this->readable = false;

		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->confirmSignature($job->getId())->getStatus());
		self::assertSame(Status::Confirm, $this->mapper->find($job->getId())->getStatusEnum());
	}

	public function testAnAnswerOutsideConfirmIs409WithTheState(): void {
		$job = $this->inReview();

		$confirm = $this->controller()->confirmSignature($job->getId());
		$decline = $this->controller()->declineSignature($job->getId());

		self::assertSame(Http::STATUS_CONFLICT, $confirm->getStatus());
		self::assertSame(['status' => 'review'], $confirm->getData());
		self::assertSame(Http::STATUS_CONFLICT, $decline->getStatus());
		self::assertSame(Status::Review, $this->mapper->find($job->getId())->getStatusEnum());
	}

	/** @return iterable<string, array{0: string, 1: Status}> */
	public static function lateDecisions(): iterable {
		yield 'copy' => ['placeholder', Status::Review];
		yield 'confirm' => ['confirmSignature', Status::Confirm];
		yield 'decline' => ['declineSignature', Status::Confirm];
	}

	/** The file changes while the click is on its way. */
	#[DataProvider('lateDecisions')]
	public function testADecisionOnAJobThatEndedMeanwhileIs409(string $route, Status $status): void {
		$job = $this->inReview();
		$job->setStatus($status->value);
		$this->mapper->update($job);
		$this->meanwhile = fn () => $this->service->toStale($this->mapper->find($job->getId()));

		$response = $this->controller()->{$route}($job->getId());

		self::assertNull($this->meanwhile);
		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(['status' => 'stale'], $response->getData());
		self::assertGuarded($response);
		self::assertNotContains('placeholder_requested', $this->actions($job->getId()));
	}
}
