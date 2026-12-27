<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OC\AppFramework\Http\Request;
use OCA\PiiRedaction\AppInfo\Application;
use OCA\PiiRedaction\Controller\BackendOnly;
use OCP\AppFramework\Controller;
use OCP\AppFramework\Http;
use OCP\AppFramework\Http\Attribute\AppApiAdminAccessWithoutUser;
use OCP\AppFramework\Http\Attribute\ExAppRequired;
use OCP\AppFramework\Http\Attribute\ExAppRequired as Backend;
use OCP\AppFramework\Http\DataResponse;
use OCP\IConfig;
use OCP\IRequest;
use OCP\IRequestId;
use PHPUnit\Framework\Attributes\CoversTrait;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * Every route the server opens to an ExApp, found the way the server finds
 * it: the attribute under any name, the annotation in the docblock or the
 * attribute for admin access without a user, on any method of any controller.
 * Whoever adds one gets it judged here without naming it. Rule 1 of
 * backend/tests/test_php_gates.py reads the same in the text; this test asks
 * PHP.
 *
 * The requests are the real class of the server, so the test also shows that
 * the header Cookie arrives where the guard looks for it.
 */
#[CoversTrait(BackendOnly::class)]
final class BackendRoutesTest extends TestCase {
	private const ROUTES = [
		'GatewayController::file',
		'HandshakeController::handshake',
		'QueueController::ack',
		'QueueController::claim',
		'QueueController::claimPurge',
		'QueueController::progress',
	];
	/** The cookie that carries the key of the session data (CryptoWrapper::COOKIE_NAME). */
	private const PASSPHRASE = 'oc_sessionPassphrase';

	/**
	 * @return list<class-string>
	 */
	private static function controllers(): array {
		$root = dirname(__DIR__, 2) . '/lib/Controller';
		$classes = [];
		/** @var \SplFileInfo $file */
		foreach (new \RecursiveIteratorIterator(new \RecursiveDirectoryIterator($root, \FilesystemIterator::SKIP_DOTS)) as $file) {
			if ($file->getExtension() !== 'php') {
				continue;
			}
			$class = 'OCA\\PiiRedaction\\Controller\\' . strtr(substr($file->getPathname(), strlen($root) + 1, -4), '/', '\\');
			if (class_exists($class)) {
				$classes[] = $class;
			}
		}
		return $classes;
	}

	/**
	 * @param class-string $class
	 * @return list<\ReflectionMethod>
	 */
	private static function exAppMethods(string $class): array {
		return array_values(array_filter(
			(new \ReflectionClass($class))->getMethods(),
			static fn (\ReflectionMethod $method): bool => $method->getAttributes(ExAppRequired::class) !== []
				|| $method->getAttributes(AppApiAdminAccessWithoutUser::class) !== []
				|| preg_match('/@\s*ExAppRequired/i', (string)$method->getDocComment()) === 1,
		));
	}

	/** Whether the check a class calls is the one of the trait and not one of its own. */
	private static function usesTheSharedGuard(string $class): bool {
		return method_exists($class, 'rejectForeignCaller')
			&& (new \ReflectionMethod($class, 'rejectForeignCaller'))->getFileName() === (new \ReflectionClass(BackendOnly::class))->getFileName();
	}

	/**
	 * @return array<string, array{\ReflectionMethod}>
	 */
	public static function routes(): array {
		$routes = [];
		foreach (self::controllers() as $class) {
			foreach (self::exAppMethods($class) as $method) {
				$routes[(new \ReflectionClass($class))->getShortName() . '::' . $method->getName()] = [new \ReflectionMethod($class, $method->getName())];
			}
		}
		return $routes;
	}

	/**
	 * A request as the server builds it out of $_SERVER and $_COOKIE.
	 *
	 * @param array<string, string> $server
	 * @param array<string, string> $cookies
	 */
	private function request(array $server, array $cookies = []): IRequest {
		return new Request(
			['server' => $server, 'cookies' => $cookies, 'method' => 'POST'],
			$this->createMock(IRequestId::class),
			$this->createMock(IConfig::class),
		);
	}

	/**
	 * The controller with nothing but the request and the logger: a route that
	 * touches anything else before the guard dies on an uninitialised property.
	 */
	private function bare(string $class, IRequest $request): Controller {
		$reflection = new \ReflectionClass($class);
		$controller = $reflection->newInstanceWithoutConstructor();
		self::assertInstanceOf(Controller::class, $controller);
		$reflection->getProperty('request')->setValue($controller, $request);
		$reflection->getProperty('logger')->setValue($controller, $this->createMock(LoggerInterface::class));
		return $controller;
	}

	/** @return list<mixed> */
	private static function arguments(\ReflectionMethod $method): array {
		$arguments = [];
		foreach ($method->getParameters() as $parameter) {
			if ($parameter->isOptional()) {
				break;
			}
			$arguments[] = match ((string)$parameter->getType()) {
				'int' => 1,
				'string' => 'x',
				'array' => [],
				'bool' => false,
				default => null,
			};
		}
		return $arguments;
	}

	/**
	 * @return array<string, array{array<string, string>, array<string, string>}>
	 */
	private static function strangers(): array {
		$own = ['HTTP_EX_APP_ID' => Application::BACKEND_APP_ID];
		$session = (string)session_name();
		return [
			'no id' => [[], []],
			'another app' => [['HTTP_EX_APP_ID' => 'other_app'], []],
			'a session' => [$own + ['HTTP_COOKIE' => self::PASSPHRASE . '=x; ' . $session . '=y'], [self::PASSPHRASE => 'x', $session => 'y']],
			'any cookie' => [$own + ['HTTP_COOKIE' => 'a=b'], ['a' => 'b']],
			'the header alone' => [$own + ['HTTP_COOKIE' => 'a=b'], []],
			'the passphrase without the header' => [$own, [self::PASSPHRASE => 'x']],
			'the session without the header' => [$own, [$session => 'y']],
		];
	}

	public function testTheSixRoutesOfTheContainerAreAllThereIs(): void {
		$names = array_keys(self::routes());
		sort($names);
		self::assertSame(self::ROUTES, $names);
	}

	#[DataProvider('routes')]
	public function testEveryExAppRouteRefusesAStranger(\ReflectionMethod $route): void {
		self::assertTrue($route->isPublic());
		self::assertTrue(self::usesTheSharedGuard($route->class), $route->class . ' has a check of its own');

		foreach (self::strangers() as $who => [$server, $cookies]) {
			$response = $route->invokeArgs($this->bare($route->class, $this->request($server, $cookies)), self::arguments($route));
			self::assertInstanceOf(DataResponse::class, $response, $who);
			self::assertSame(Http::STATUS_FORBIDDEN, $response->getStatus(), $who);
		}
	}

	/** Without this a guard that refuses everybody would pass the test above. */
	#[DataProvider('routes')]
	public function testTheGuardLetsTheBackendThrough(\ReflectionMethod $route): void {
		$controller = $this->bare($route->class, $this->request(['HTTP_EX_APP_ID' => Application::BACKEND_APP_ID]));
		self::assertNull((new \ReflectionMethod($route->class, 'rejectForeignCaller'))->invoke($controller));
	}

	/** The finder against every spelling PHP or the server accepts. */
	public function testEverySpellingOfARouteIsFound(): void {
		$staged = new class {
			use BackendOnly;

			/**
			 * @ExAppRequired
			 */
			public function annotation(): void {
			}

			#[ExAppRequired]
			#[\OCP\AppFramework\Http\Attribute\ApiRoute(
				verb: 'GET',
				url: '/staged',
			)]
			public function severalLines(): void {
			}

			#[ExAppRequired]
			/** Between the attribute and the method. */
			public function docblockBetween(): void {
			}

			#[ExAppRequired]

			public function blankLine(): void {
			}

			#[ExAppRequired]
			final public function finalMethod(): void {
			}

			#[ExAppRequired]
			function withoutVisibility(): void {
			}

			#[Backend]
			public function alias(): void {
			}

			#[AppApiAdminAccessWithoutUser]
			public function adminAccess(): void {
			}

			public function rejectforeigncaller(): ?DataResponse {
				return NULL;
			}
		};

		self::assertSame(
			['annotation', 'severalLines', 'docblockBetween', 'blankLine', 'finalMethod', 'withoutVisibility', 'alias', 'adminAccess'],
			array_map(static fn (\ReflectionMethod $method): string => $method->getName(), self::exAppMethods($staged::class)),
		);
		self::assertFalse(self::usesTheSharedGuard($staged::class));
	}
}
