<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Service;

use OCA\PiiRedaction\AppInfo\Application;
use OCP\App\IAppManager;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\Http\Client\IResponse;
use OCP\IAppConfig;
use OCP\IGroupManager;
use OCP\IUserManager;
use Psr\Container\ContainerExceptionInterface;
use Psr\Container\NotFoundExceptionInterface;
use Psr\Log\LoggerInterface;

/**
 * The one and only place in this app that talks to the container (taken over
 * from Audio & Video Search, reduced to what PII Redaction needs).
 *
 * backend/tests/test_php_gates.py (rule 3) holds the AppAPI call to exactly
 * one line of this file. Every route of the container goes through
 * proxyRequest: the JSON calls through call(), the page image buffered and
 * capped, the output as a stream (orchestrator decision 1).
 *
 * The container is outside the trust boundary. A JSON answer has to be a
 * bounded object, a page image has to be a PNG of at most 16 MiB with status
 * 200, an output stream needs status 200. Everything else ends in null (false
 * for an output the container refuses), and nothing the container says reaches
 * a log: only status codes and class names.
 *
 * The contract, as the container implements it (01-SKELETON.md):
 *   GET /status                 -> {version, ready, companion, busy, lastChild, sandbox}
 *   GET /jobs/{id}/pages/{n}.png -> PNG or 404
 *   GET /jobs/{id}/output        -> PDF stream or 404
 *
 * The state of the other half is read in two steps: the registration in
 * AppAPI first, without a network call, then GET /status. Eight codes come out
 * of it; a job may only start in ok and version_patch_differs.
 *
 * @final Not meant to be extended. The keyword is missing only because PHPUnit
 *        cannot double a final class, and the AppAPI class is absent from the
 *        autoload space of the unit suite, so proxyRequest is doubled there.
 */
class ExAppService {
	/** GET /status: the admin page and the start of a job wait for it. */
	public const STATUS_TIMEOUT_SECONDS = 1.5;
	/** One rendered page through the review page. */
	public const PAGE_TIMEOUT_SECONDS = 10.0;
	/** The finished copy, streamed into the user's folder. */
	public const OUTPUT_TIMEOUT_SECONDS = 120.0;

	/** Ceiling of one page image (provisional, phase 2 hardens it). */
	public const MAX_PAGE_BYTES = 16777216;
	/** Ceiling of a JSON answer before it is parsed. */
	private const MAX_BODY_BYTES = 1048576;
	private const PNG_MAGIC = "\x89PNG\r\n\x1a\n";

	/** The version of the other half, as it was last reported. */
	public const KEY_BACKEND_VERSION = 'backend_app_version';
	/** The last verdict, as JSON of codes, versions and numbers only. */
	public const KEY_BACKEND_STATE = 'backend_state';
	/** How long a verdict is trusted before it is determined again. */
	public const STATE_MAX_AGE_SECONDS = 60;

	/** The eight states of the other half, in the order they are checked. */
	public const STATE_NO_APP_API = 'no_app_api';
	public const STATE_BACKEND_MISSING = 'backend_missing';
	public const STATE_BACKEND_DISABLED = 'backend_disabled';
	public const STATE_VERSION_DRIFT = 'version_drift';
	public const STATE_BACKEND_UNREACHABLE = 'backend_unreachable';
	/** The container answers, but its own calls into this app are refused, do not arrive or are not made any more. */
	public const STATE_COMPANION_MISSING = 'companion_missing';
	public const STATE_VERSION_PATCH_DIFFERS = 'version_patch_differs';
	public const STATE_OK = 'ok';

	public const STATES = [
		self::STATE_NO_APP_API,
		self::STATE_BACKEND_MISSING,
		self::STATE_BACKEND_DISABLED,
		self::STATE_VERSION_DRIFT,
		self::STATE_BACKEND_UNREACHABLE,
		self::STATE_COMPANION_MISSING,
		self::STATE_VERSION_PATCH_DIFFERS,
		self::STATE_OK,
	];

	/** The two states in which a job may start. */
	private const STARTABLE_STATES = [self::STATE_OK, self::STATE_VERSION_PATCH_DIFFERS];

	/** What GET /status may say about the PHP half, seen from the container. */
	public const COMPANION_VALUES = ['ok', 'missing', 'unknown'];
	/** The kinds of child process the container reports in lastChild. */
	private const CHILD_KINDS = ['render', 'soffice', 'placeholder', 'precheck', 'sanitize'];

	/** The words of /status sandbox for seccomp and Landlock (plan 02-14). */
	public const SANDBOX_LAYER_VALUES = ['active', 'unavailable'];
	/** The words of /status sandbox for the jail of the child processes. */
	public const SANDBOX_JAIL_VALUES = ['ok', 'failed'];
	/** The layers the admin section can name as missing, in display order. */
	public const SANDBOX_LAYERS = ['seccomp', 'landlock', 'landlock_scope', 'jail'];
	/** The highest Landlock ABI that is still taken for a number of the contract. */
	private const MAX_LANDLOCK_ABI = 64;
	/**
	 * From this Landlock ABI on, a ruleset also scopes signals to processes
	 * outside the domain and abstract Unix sockets (SCOPE_SIGNAL and
	 * SCOPE_ABSTRACT_UNIX_SOCKET, handled_access in
	 * backend/src/pii_redaction_backend/sandbox/landlock.py sets scoped only
	 * from 6 on). Below it the file rules still hold, so the protection is
	 * reduced and not missing: L-02-03, owner decision of 2026-12-11.
	 * The check stands on the ABI alone and never on a kernel version, because
	 * distributions backport the feature (landlock(7), section VERSIONS).
	 */
	private const MIN_SCOPE_ABI = 6;

	/**
	 * What a version has to look like before it is compared or stored: major
	 * and minor mandatory, patch optional, a prerelease tail allowed.
	 */
	private const VERSION_PATTERN = '/^\d{1,5}\.\d{1,5}(?:\.[0-9A-Za-z][0-9A-Za-z.-]{0,19})?$/D';

	public function __construct(
		private IAppManager $appManager,
		private IUserManager $userManager,
		private IAppConfig $appConfig,
		private LoggerInterface $logger,
		private IGroupManager $groupManager,
		private ITimeFactory $timeFactory,
	) {
	}

	// -- the calls of the contract ----------------------------------------------

	/**
	 * GET /status, field by field, or null when the container gives no
	 * usable answer.
	 *
	 * @return array{version:?string,ready:bool,companion:?string,busy:bool,lastChild:?array{kind:string,rssKb:int,ms:int},sandbox:?array{seccomp:string,landlock:string,landlockAbi:int,jail:string}}|null
	 */
	public function status(?string $uid = null): ?array {
		$uid ??= $this->firstAdmin();
		if ($uid === null) {
			return null;
		}
		$raw = $this->call('/status', $uid, self::STATUS_TIMEOUT_SECONDS);
		if ($raw === null) {
			return null;
		}

		$version = is_string($raw['version'] ?? null) ? $this->versionOrNothing($raw['version']) : '';
		$companion = $raw['companion'] ?? null;

		return [
			'version' => $version !== '' ? $version : null,
			'ready' => ($raw['ready'] ?? null) === true,
			'companion' => is_string($companion) && in_array($companion, self::COMPANION_VALUES, true) ? $companion : null,
			'busy' => ($raw['busy'] ?? null) === true,
			'lastChild' => self::lastChild($raw['lastChild'] ?? null),
			'sandbox' => self::sandbox($raw['sandbox'] ?? null),
		];
	}

	/**
	 * The layers that are missing, as fixed words out of SANDBOX_LAYERS: an
	 * empty list for full isolation, null when the protection state is unknown.
	 *
	 * @param array{seccomp:string,landlock:string,landlockAbi:int,jail:string}|null $sandbox
	 * @return list<string>|null
	 */
	public static function degradedLayers(?array $sandbox): ?array {
		if ($sandbox === null) {
			return null;
		}

		$missing = [];
		if ($sandbox['seccomp'] !== 'active') {
			$missing[] = 'seccomp';
		}
		if ($sandbox['landlock'] !== 'active') {
			$missing[] = 'landlock';
		} elseif ($sandbox['landlockAbi'] < self::MIN_SCOPE_ABI) {
			// One statement per state: a Landlock that is missing says so, a
			// Landlock that is only old says that instead, never both.
			$missing[] = 'landlock_scope';
		}
		if ($sandbox['jail'] !== 'ok') {
			$missing[] = 'jail';
		}

		return $missing;
	}

	/**
	 * Page $n of a job as PNG bytes, or null. The body is read up to one byte
	 * past the ceiling, so a container that sends more is refused without
	 * holding all of it.
	 */
	public function page(int $jobId, int $n, string $uid): ?string {
		if ($jobId <= 0 || $n <= 0) {
			return null;
		}
		$response = $this->proxyRequest("/jobs/{$jobId}/pages/{$n}.png", $uid, 'GET', [], self::PAGE_TIMEOUT_SECONDS);
		if (!$response instanceof IResponse) {
			$this->logger->warning('PII Redaction: page image not delivered', ['jobId' => $jobId]);
			return null;
		}
		if ($response->getStatusCode() !== 200) {
			$this->logger->info('PII Redaction: page image refused by the backend', ['jobId' => $jobId, 'status' => $response->getStatusCode()]);
			return null;
		}

		$bytes = self::boundedBody($response->getBody(), self::MAX_PAGE_BYTES);
		if ($bytes === null || !str_starts_with($bytes, self::PNG_MAGIC)) {
			$this->logger->warning('PII Redaction: page image is not a bounded PNG', ['jobId' => $jobId]);
			return null;
		}

		return $bytes;
	}

	/**
	 * The finished copy of a job as a stream response, or null when it did not
	 * come. A 4xx is no last word either: a proxy in between answers 403 or
	 * 404 as well while it restarts. The caller (PublishService) checks size
	 * and sha256 against what the container reported in its ack.
	 */
	public function output(int $jobId, string $uid): ?IResponse {
		if ($jobId <= 0) {
			return null;
		}
		try {
			$response = $this->proxyRequest(
				"/jobs/{$jobId}/output",
				$uid,
				'GET',
				[],
				self::OUTPUT_TIMEOUT_SECONDS,
				['stream' => true],
			);
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: output not delivered', ['jobId' => $jobId, 'class' => $e::class]);
			return null;
		}
		if (!$response instanceof IResponse) {
			$this->logger->warning('PII Redaction: output not delivered', ['jobId' => $jobId]);
			return null;
		}
		$status = $response->getStatusCode();
		if ($status !== 200) {
			$this->logger->info('PII Redaction: output refused', ['jobId' => $jobId, 'status' => $status]);
			return null;
		}

		return $response;
	}

	// -- the state of the other half --------------------------------------------

	/**
	 * Whether a new job may start: the state is ok or only the patch differs.
	 * A container that reports this half as missing has a state of its own.
	 */
	public function startAllowed(): bool {
		$state = $this->backendState();

		return in_array($state['state'], self::STARTABLE_STATES, true);
	}

	/**
	 * The state of the other half. A verdict at most sixty seconds old is
	 * reused unless $fresh; otherwise it is determined under the first enabled
	 * admin (the answer is the same for every user) and remembered.
	 *
	 * @return array{state:string,ownVersion:string,backendVersion:?string,checkedAt:int,companion:?string,sandboxDegraded:?list<string>}
	 */
	public function backendState(bool $fresh = false): array {
		if (!$fresh) {
			$remembered = $this->rememberedState();
			if ($remembered !== null) {
				return $remembered;
			}
		}

		$result = $this->determineState($this->firstAdmin());
		$encoded = json_encode($result);
		if (is_string($encoded)) {
			$this->appConfig->setValueString(Application::APP_ID, self::KEY_BACKEND_STATE, $encoded);
		}

		return $result;
	}

	/**
	 * What AppAPI knows about the backend: an array with appid, version, name
	 * and enabled, null when it is not registered, false when the public
	 * functions of AppAPI cannot be resolved. Protected for the unit suite.
	 *
	 * @return array<mixed>|false|null
	 */
	protected function exAppInfo(string $uid): array|false|null {
		$appApi = $this->publicFunctions($uid);
		if ($appApi === null) {
			return false;
		}

		$info = $appApi->getExApp(Application::BACKEND_APP_ID);

		return is_array($info) ? $info : null;
	}

	/** @return array{state:string,ownVersion:string,backendVersion:?string,checkedAt:int,companion:?string,sandboxDegraded:?list<string>} */
	private function determineState(?string $uid): array {
		$own = $this->ownVersion();
		$result = [
			'state' => self::STATE_NO_APP_API,
			'ownVersion' => $own,
			'backendVersion' => null,
			'checkedAt' => $this->timeFactory->getTime(),
			'companion' => null,
			'sandboxDegraded' => null,
		];

		if ($uid === null || !$this->appApiEnabledFor($uid)) {
			return $result;
		}

		try {
			$info = $this->exAppInfo($uid);
		} catch (\Throwable $e) {
			$this->logger->warning('PII Redaction: the registration of the backend could not be read', ['class' => $e::class]);
			$result['state'] = self::STATE_BACKEND_UNREACHABLE;
			return $result;
		}

		if ($info === false) {
			return $result;
		}
		if ($info === null) {
			$result['state'] = self::STATE_BACKEND_MISSING;
			return $result;
		}

		$registered = is_string($info['version'] ?? null) ? $this->versionOrNothing($info['version']) : '';
		if ($registered !== '') {
			$result['backendVersion'] = $registered;
			$this->rememberBackendVersion($registered);
		}

		if (!self::isEnabledFlag($info['enabled'] ?? null)) {
			$result['state'] = self::STATE_BACKEND_DISABLED;
			return $result;
		}

		// A container of the wrong version is never asked anything.
		if ($this->drifts($own, $registered)) {
			$result['state'] = self::STATE_VERSION_DRIFT;
			return $result;
		}

		$status = $this->status($uid);
		if ($status === null) {
			$result['state'] = self::STATE_BACKEND_UNREACHABLE;
			return $result;
		}

		// The version the running container reports wins over the registration.
		if ($status['version'] !== null) {
			$result['backendVersion'] = $status['version'];
			$this->rememberBackendVersion($status['version']);
		}
		$result['companion'] = $status['companion'];
		// Asked anew with every determination: a jail that failed in operation
		// (exit 71 of a child) shows on the next check, nothing holds the old word.
		$result['sandboxDegraded'] = self::degradedLayers($status['sandbox']);

		$backend = $result['backendVersion'] ?? '';
		if ($this->drifts($own, $backend)) {
			$result['state'] = self::STATE_VERSION_DRIFT;
			return $result;
		}

		// Only the word missing: right after its start the container says unknown
		// until AppAPI has enabled it, and that ends by itself.
		// Not ready means that the runner has ended: then nothing asks this app
		// for a job either, and the reason is in the log of the backend.
		if ($result['companion'] === 'missing' || !$status['ready']) {
			$result['state'] = self::STATE_COMPANION_MISSING;
			return $result;
		}

		// An unknown version on either side is a hint and never ok.
		$result['state'] = $own !== '' && $own === $backend ? self::STATE_OK : self::STATE_VERSION_PATCH_DIFFERS;

		return $result;
	}

	/** @return array{state:string,ownVersion:string,backendVersion:?string,checkedAt:int,companion:?string,sandboxDegraded:?list<string>}|null */
	private function rememberedState(): ?array {
		$raw = $this->appConfig->getValueString(Application::APP_ID, self::KEY_BACKEND_STATE, '');
		$decoded = $raw === '' ? null : json_decode($raw, true);
		if (!is_array($decoded)) {
			return null;
		}

		$state = $decoded['state'] ?? null;
		$checkedAt = $decoded['checkedAt'] ?? null;
		if (!is_string($state) || !in_array($state, self::STATES, true) || !is_int($checkedAt)) {
			return null;
		}
		$age = $this->timeFactory->getTime() - $checkedAt;
		if ($age < 0 || $age > self::STATE_MAX_AGE_SECONDS) {
			return null;
		}

		$backend = is_string($decoded['backendVersion'] ?? null) ? $this->versionOrNothing($decoded['backendVersion']) : '';
		$companion = $decoded['companion'] ?? null;

		return [
			'state' => $state,
			'ownVersion' => $this->ownVersion(),
			'backendVersion' => $backend !== '' ? $backend : null,
			'checkedAt' => $checkedAt,
			'companion' => is_string($companion) && in_array($companion, self::COMPANION_VALUES, true) ? $companion : null,
			'sandboxDegraded' => self::layerList($decoded['sandboxDegraded'] ?? null),
		];
	}

	/** True when both versions are known and differ in major or minor. */
	private function drifts(string $own, string $other): bool {
		return $own !== '' && $other !== '' && $this->majorMinor($own) !== $this->majorMinor($other);
	}

	/** The enabled flag of AppAPI: a boolean, or 0 and 1 out of the database. */
	private static function isEnabledFlag(mixed $flag): bool {
		return $flag === true || $flag === 1 || $flag === '1';
	}

	/** A real user with app_api enabled, without resolving AppAPI itself. */
	private function appApiEnabledFor(string $uid): bool {
		$user = $this->userManager->get($uid);

		return $user !== null && $this->appManager->isEnabledForUser('app_api', $user);
	}

	/** The uid of the first enabled member of the admin group, or null. */
	public function firstAdmin(): ?string {
		$group = $this->groupManager->get('admin');
		if ($group === null) {
			return null;
		}

		foreach ($group->getUsers() as $user) {
			if ($user->isEnabled()) {
				return $user->getUID();
			}
		}

		return null;
	}

	/** The version of this half, or an empty string when it has no shape. */
	public function ownVersion(): string {
		return $this->versionOrNothing($this->appManager->getAppVersion(Application::APP_ID));
	}

	/** Major and minor of a version as one string, or null for a non version. */
	public function majorMinor(string $version): ?string {
		$candidate = $this->versionOrNothing($version);
		if ($candidate === '') {
			return null;
		}

		$parts = explode('.', $candidate);

		return $parts[0] . '.' . $parts[1];
	}

	private function versionOrNothing(string $version): string {
		$candidate = trim($version);

		return preg_match(self::VERSION_PATTERN, $candidate) === 1 ? $candidate : '';
	}

	/** Remember the version of the other half, and only when it changed. */
	private function rememberBackendVersion(string $version): void {
		if ($version === $this->appConfig->getValueString(Application::APP_ID, self::KEY_BACKEND_VERSION, '')) {
			return;
		}

		$this->appConfig->setValueString(Application::APP_ID, self::KEY_BACKEND_VERSION, $version);
	}

	/** @return array{kind:string,rssKb:int,ms:int}|null */
	private static function lastChild(mixed $raw): ?array {
		if (!is_array($raw)) {
			return null;
		}
		$kind = $raw['kind'] ?? null;
		$rssKb = $raw['rssKb'] ?? null;
		$ms = $raw['ms'] ?? null;
		if (!is_string($kind) || !in_array($kind, self::CHILD_KINDS, true) || !is_int($rssKb) || !is_int($ms) || $rssKb < 0 || $ms < 0) {
			return null;
		}

		return ['kind' => $kind, 'rssKb' => $rssKb, 'ms' => $ms];
	}

	/**
	 * The protection state of /status, only as the fixed words and a number
	 * from 0 to 64; any other shape is null, so nothing else reaches the page.
	 *
	 * @return array{seccomp:string,landlock:string,landlockAbi:int,jail:string}|null
	 */
	private static function sandbox(mixed $raw): ?array {
		if (!is_array($raw)) {
			return null;
		}
		$seccomp = $raw['seccomp'] ?? null;
		$landlock = $raw['landlock'] ?? null;
		$abi = $raw['landlockAbi'] ?? null;
		$jail = $raw['jail'] ?? null;
		if (!is_string($seccomp) || !in_array($seccomp, self::SANDBOX_LAYER_VALUES, true)
			|| !is_string($landlock) || !in_array($landlock, self::SANDBOX_LAYER_VALUES, true)
			|| !is_int($abi) || $abi < 0 || $abi > self::MAX_LANDLOCK_ABI
			|| !is_string($jail) || !in_array($jail, self::SANDBOX_JAIL_VALUES, true)) {
			return null;
		}

		return ['seccomp' => $seccomp, 'landlock' => $landlock, 'landlockAbi' => $abi, 'jail' => $jail];
	}

	/**
	 * A remembered list of missing layers: each word out of SANDBOX_LAYERS at
	 * most once, otherwise null.
	 *
	 * @return list<string>|null
	 */
	private static function layerList(mixed $raw): ?array {
		if (!is_array($raw) || !array_is_list($raw)) {
			return null;
		}
		foreach ($raw as $layer) {
			if (!is_string($layer) || !in_array($layer, self::SANDBOX_LAYERS, true)) {
				return null;
			}
		}
		if (count(array_unique($raw)) !== count($raw)) {
			return null;
		}

		return $raw;
	}

	// -- transport ----------------------------------------------------------------

	/**
	 * The single outbound call of this app, through AppAPI. Protected rather
	 * than private as the one concession to the unit suite.
	 *
	 * @param array<string,mixed> $params
	 * @param array<string,mixed> $options extra Guzzle options, e.g. stream
	 * @return array<mixed>|IResponse|null null when the pre-flight refused, an
	 *                                     array when AppAPI turned a transport
	 *                                     failure into one, a response otherwise
	 */
	protected function proxyRequest(string $route, string $userId, string $method, array $params, float $timeout, array $options = []): array|IResponse|null {
		$appApi = $this->publicFunctions($userId);
		if ($appApi === null) {
			return null;
		}

		return $appApi->exAppRequest(
			Application::BACKEND_APP_ID,
			$route,
			$userId,
			$method,
			$params,
			['timeout' => $timeout] + $options,
		);
	}

	/**
	 * The pre-flight: a real user, app_api enabled for them, and the public
	 * functions of AppAPI resolvable.
	 */
	private function publicFunctions(string $userId): ?\OCA\AppAPI\PublicFunctions {
		$user = $this->userManager->get($userId);
		if ($user === null || !$this->appManager->isEnabledForUser('app_api', $user)) {
			$this->logger->info('PII Redaction: no AppAPI for this request, no call to the backend');
			return null;
		}

		try {
			return \OCP\Server::get(\OCA\AppAPI\PublicFunctions::class);
		} catch (ContainerExceptionInterface|NotFoundExceptionInterface) {
			$this->logger->info('PII Redaction: AppAPI public functions unavailable');
			return null;
		}
	}

	/**
	 * A JSON call: an array from AppAPI (transport failure), a status of 400
	 * and above, a body that is not bounded, a body that is not a JSON object
	 * all end in null, none of them throws.
	 *
	 * @return array<mixed>|null
	 */
	private function call(string $route, string $userId, float $timeout): ?array {
		$response = $this->proxyRequest($route, $userId, 'GET', [], $timeout);
		if (!$response instanceof IResponse) {
			if ($response !== null) {
				$this->logger->warning('PII Redaction: backend unreachable');
			}
			return null;
		}
		if ($response->getStatusCode() >= 400) {
			$this->logger->warning('PII Redaction: backend returned an error', ['status' => $response->getStatusCode()]);
			return null;
		}

		$body = self::boundedBody($response->getBody(), self::MAX_BODY_BYTES);
		$decoded = $body === null ? null : json_decode($body, true);
		if (!is_array($decoded) || ($decoded !== [] && array_is_list($decoded))) {
			$this->logger->warning('PII Redaction: malformed backend response');
			return null;
		}

		return $decoded;
	}

	/**
	 * A response body as a string of at most $max bytes, or null. A stream is
	 * read up to one byte past the ceiling and no further.
	 *
	 * @param string|resource|mixed $body
	 */
	private static function boundedBody(mixed $body, int $max): ?string {
		if (is_resource($body)) {
			$body = stream_get_contents($body, $max + 1);
		}
		if (!is_string($body) || strlen($body) > $max) {
			return null;
		}

		return $body;
	}
}
