<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\AppInfo\Application;
use OCA\PiiRedaction\Controller\GatewayController;
use OCA\PiiRedaction\Model\Status;
use OCP\AppFramework\Http;
use OCP\AppFramework\Http\DataResponse;
use OCP\AppFramework\Http\StreamResponse;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\IRequest;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * The job bound gateway with the real JobMapper, JobService and FileAccess
 * against the database of the test instance. File 42 of alice is a double;
 * its content is an in-memory stream.
 */
#[CoversClass(GatewayController::class)]
final class GatewayControllerTest extends TestCase {
	use JobServiceFactory;

	protected function setUp(): void {
		parent::setUp();
		$this->setUpJobService();
	}

	protected function tearDown(): void {
		if (is_resource($this->content)) {
			fclose($this->content);
		}
		$this->cleanTables();
		parent::tearDown();
	}

	private function controller(string $callerAppId = Application::BACKEND_APP_ID, string $cookie = ''): GatewayController {
		$request = $this->createMock(IRequest::class);
		$request->method('getHeader')->willReturnCallback(
			static fn (string $name): string => match (strtoupper($name)) {
				'EX-APP-ID' => $callerAppId,
				'COOKIE' => $cookie,
				default => '',
			},
		);
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturnCallback(fn (): int => $this->clock);

		return new GatewayController(
			$request,
			$this->mapper,
			$this->service,
			$this->access,
			$time,
			$this->createMock(LoggerInterface::class),
		);
	}

	/**
	 * A started job on file 42, claimed like the container does.
	 *
	 * @return array{jobId: int, token: string}
	 */
	private function claimed(): array {
		self::assertNotNull($this->service->start('alice', 42)['job']);
		$claim = $this->mapper->claimNext();
		self::assertNotNull($claim);
		return ['jobId' => $claim['job']->getId(), 'token' => $claim['token']];
	}

	private function withContent(): void {
		$stream = fopen('php://memory', 'rb+');
		self::assertIsResource($stream);
		fwrite($stream, '%PDF-1.7 PIIKANARIE7Q4XZ9');
		rewind($stream);
		$this->content = $stream;
	}

	private function jobStatus(int $jobId): Status {
		return $this->mapper->find($jobId)->getStatusEnum();
	}

	public function testAForeignExAppGets403(): void {
		$claim = $this->claimed();
		$this->withContent();

		$response = $this->controller('other_app')->file($claim['jobId'], $claim['token']);

		self::assertInstanceOf(DataResponse::class, $response);
		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertSame([], $this->openedAs);
	}

	/** @return iterable<string, array{0: string}> */
	public static function cookies(): iterable {
		yield 'a session' => ['ocinstance=abc; oc_sessionPassphrase=def'];
		yield 'any other cookie' => ['x'];
	}

	/**
	 * A session AppAPI accepted once stays accepted, even when this request
	 * brings a wrong secret; so the id of the backend counts without one only.
	 */
	#[DataProvider('cookies')]
	public function testTheIdOfTheBackendWithACookieGets403(string $cookie): void {
		$claim = $this->claimed();
		$this->withContent();

		$response = $this->controller(cookie: $cookie)->file($claim['jobId'], $claim['token']);

		self::assertInstanceOf(DataResponse::class, $response);
		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertSame([], $this->openedAs);
		self::assertInstanceOf(StreamResponse::class, $this->controller()->file($claim['jobId'], $claim['token']));
	}

	public function testAForeignTokenGets404(): void {
		$claim = $this->claimed();
		$this->withContent();

		$response = $this->controller()->file($claim['jobId'], str_repeat('0', 32));

		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		self::assertSame([], $this->openedAs);
		self::assertSame(Status::Analyzing, $this->jobStatus($claim['jobId']));
	}

	public function testAnUnknownJobGets404(): void {
		$claim = $this->claimed();
		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->file($claim['jobId'] + 1000, $claim['token'])->getStatus());
	}

	public function testALeaseThatRanOutGets404(): void {
		$claim = $this->claimed();
		$this->withContent();
		$this->clock += 10_000;

		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->file($claim['jobId'], $claim['token'])->getStatus());
		self::assertSame([], $this->openedAs);
	}

	public function testAJobInReviewGets404(): void {
		$claim = $this->claimed();
		$this->withContent();
		$job = $this->mapper->find($claim['jobId']);
		// The token stays on the row here, so only the state can refuse.
		$job->setStatus(Status::Review->value);
		$this->mapper->update($job);

		self::assertSame(Http::STATUS_NOT_FOUND, $this->controller()->file($claim['jobId'], $claim['token'])->getStatus());
		self::assertSame([], $this->openedAs);
	}

	public function testAFileGoneForTheInitiatorGets404AndFailsTheJob(): void {
		$claim = $this->claimed();
		$this->readable = false;

		$response = $this->controller()->file($claim['jobId'], $claim['token']);

		self::assertSame(Http::STATUS_NOT_FOUND, $response->getStatus());
		$job = $this->mapper->find($claim['jobId']);
		self::assertSame(Status::Failed, $job->getStatusEnum());
		self::assertSame('not_readable', $job->getReason());
	}

	public function testADownloadBlockGets403AndFailsTheJob(): void {
		$claim = $this->claimed();
		$this->downloadAllowed = false;

		$response = $this->controller()->file($claim['jobId'], $claim['token']);

		self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus());
		self::assertSame('download_blocked', $this->mapper->find($claim['jobId'])->getReason());
		self::assertSame([], $this->openedAs);
	}

	public function testAChangedFileGets409AndMakesTheJobStale(): void {
		$claim = $this->claimed();
		$this->etag = 'etag-2';

		$response = $this->controller()->file($claim['jobId'], $claim['token']);

		self::assertSame(Http::STATUS_CONFLICT, $response->getStatus());
		self::assertSame(Status::Stale, $this->jobStatus($claim['jobId']));
		self::assertSame(['job_stale'], $this->subjects());
		self::assertSame([], $this->openedAs);
	}

	public function testTheJobFileIsStreamedWithItsEtagAndWithoutAName(): void {
		$claim = $this->claimed();
		$this->withContent();

		$response = $this->controller()->file($claim['jobId'], $claim['token']);

		self::assertInstanceOf(StreamResponse::class, $response);
		self::assertSame(Http::STATUS_OK, $response->getStatus());
		self::assertSame(['rb'], $this->openedAs);
		$headers = $response->getHeaders();
		self::assertSame('etag-1', $headers['X-Pii-Etag'] ?? null);
		self::assertSame('application/octet-stream', $headers['Content-Type'] ?? null);
		self::assertSame('no-store', $headers['Cache-Control'] ?? null);
		self::assertArrayNotHasKey('Content-Disposition', $headers);
		foreach ($headers as $name => $value) {
			self::assertStringNotContainsString('Bescheid', $name . ': ' . (is_string($value) ? $value : (string)json_encode($value)));
		}
		self::assertSame(Status::Analyzing, $this->jobStatus($claim['jobId']));
	}

	public function testAFileThatCannotBeOpenedGets503AndKeepsTheJob(): void {
		$claim = $this->claimed();
		$this->content = false;

		$response = $this->controller()->file($claim['jobId'], $claim['token']);

		self::assertSame(Http::STATUS_SERVICE_UNAVAILABLE, $response->getStatus());
		self::assertSame(Status::Analyzing, $this->jobStatus($claim['jobId']));
	}

	/** @return iterable<string, array{0: int}> */
	public static function refusals(): iterable {
		yield 'a foreign caller' => [Http::STATUS_FORBIDDEN];
		yield 'a foreign token' => [Http::STATUS_NOT_FOUND];
		yield 'a changed file' => [Http::STATUS_CONFLICT];
		yield 'a file that cannot be opened' => [Http::STATUS_SERVICE_UNAVAILABLE];
	}

	/**
	 * The container asks for JSON and takes a refusal for one of the PHP app
	 * only with the OCS envelope (_from_the_app in nc.py). Built here the way
	 * the dispatcher of the server does it.
	 */
	#[DataProvider('refusals')]
	public function testEveryRefusalCarriesTheOcsEnvelope(int $status): void {
		$claim = $this->claimed();
		$this->content = false;
		$token = $claim['token'];
		$caller = Application::BACKEND_APP_ID;
		if ($status === Http::STATUS_FORBIDDEN) {
			$caller = 'other_app';
		} elseif ($status === Http::STATUS_NOT_FOUND) {
			$token = str_repeat('0', 32);
		} elseif ($status === Http::STATUS_CONFLICT) {
			$this->etag = 'etag-2';
		}
		$controller = $this->controller($caller);

		$response = $controller->file($claim['jobId'], $token);

		self::assertInstanceOf(DataResponse::class, $response);
		$sent = $controller->buildResponse($response, 'json');
		self::assertSame($status, $sent->getStatus());
		$body = json_decode($sent->render(), true, 16, JSON_THROW_ON_ERROR);
		self::assertIsArray($body);
		self::assertArrayHasKey('data', $body['ocs'] ?? []);
	}
}
