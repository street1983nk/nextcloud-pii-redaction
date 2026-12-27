<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Unit;

use OCA\PiiRedaction\Service\ExAppService;
use OCA\PiiRedaction\Settings\Admin;
use OCA\PiiRedaction\Settings\Section;
use OCP\AppFramework\Http\TemplateResponse;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\IDateTimeFormatter;
use OCP\IL10N;
use OCP\IURLGenerator;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;

/**
 * The admin section: its section values, the form parameters, and the
 * template itself, rendered with a doubled URL generator. "Open Apps" sits in
 * the five error banners and in no other; the fallback route counts only where
 * the first one is unknown (orchestrator decision 3).
 */
#[CoversClass(Admin::class)]
#[CoversClass(Section::class)]
final class AdminSettingsTest extends TestCase {
	private const FIRST = '/index.php/apps/appstore';
	private const SECOND = '/index.php/settings/apps';
	private const ERROR_STATES = ['version_drift', 'backend_missing', 'backend_disabled', 'backend_unreachable', 'companion_missing', 'no_app_api'];

	/**
	 * The template as the settings page renders it, as a DOM.
	 */
	private function renderTemplate(string $state, string $first = self::FIRST, mixed $degraded = []): \DOMXPath {
		if (!function_exists('p')) {
			require_once \OC::$SERVERROOT . '/lib/private/Template/functions.php';
		}
		$urls = $this->createMock(IURLGenerator::class);
		$urls->method('linkToRoute')->willReturnCallback(
			static fn (string $route): string => match ($route) {
				'appstore.page.viewApps' => $first,
				'settings.AppSettings.viewApps' => self::SECOND,
				default => '',
			},
		);
		$l = $this->createMock(IL10N::class);
		$l->method('t')->willReturnCallback(
			static fn (string $text, array|string $parameters = []): string => vsprintf($text, (array)$parameters),
		);
		$_ = [
			'state' => $state,
			'ownVersion' => '0.1.0',
			'backendVersion' => '0.1.0',
			'checkedAtText' => '14:00:00',
			'checkedAtIso' => '2026-11-07T14:00:00Z',
			'sandboxDegraded' => $degraded,
			'urlGenerator' => $urls,
		];

		ob_start();
		try {
			include __DIR__ . '/../../templates/admin.php';
		} finally {
			$html = (string)ob_get_clean();
		}

		$document = new \DOMDocument();
		self::assertTrue($document->loadHTML('<?xml encoding="utf-8"?>' . $html, LIBXML_NOERROR | LIBXML_NOWARNING));
		return new \DOMXPath($document);
	}

	private static function actionOf(\DOMXPath $dom, string $state): ?string {
		$links = $dom->query("//div[@data-state='{$state}']//a[contains(@class, 'pii-banner__action')]");
		if ($links === false || $links->length === 0) {
			return null;
		}
		$link = $links->item(0);
		return $link instanceof \DOMElement ? $link->getAttribute('href') : null;
	}

	/**
	 * @return array<string, array{string}>
	 */
	public static function errorStates(): array {
		$cases = [];
		foreach (self::ERROR_STATES as $state) {
			$cases[$state] = [$state];
		}
		return $cases;
	}

	#[DataProvider('errorStates')]
	public function testEveryErrorBannerOffersTheAppManagement(string $state): void {
		$dom = $this->renderTemplate($state);
		self::assertSame(self::FIRST, self::actionOf($dom, $state));

		$visible = $dom->query("//div[@data-state='{$state}' and not(@hidden)]");
		self::assertNotFalse($visible);
		self::assertSame(1, $visible->length);
	}

	/** The banner of an unknown word is backend_unreachable, so every state needs its own. */
	public function testEveryStateOfTheServiceHasItsBanner(): void {
		foreach (ExAppService::STATES as $state) {
			$visible = $this->renderTemplate($state)->query("//div[@data-state='{$state}' and not(@hidden)]");
			self::assertNotFalse($visible);
			self::assertSame(1, $visible->length, $state);
		}
	}

	public function testTheCalmStatesOfferNoLink(): void {
		$dom = $this->renderTemplate('ok');
		self::assertNull(self::actionOf($dom, 'ok'));
		self::assertNull(self::actionOf($dom, 'version_patch_differs'));
	}

	public function testTheFallbackRouteCountsOnlyWhereTheFirstIsUnknown(): void {
		$dom = $this->renderTemplate('backend_missing', '');
		self::assertSame(self::SECOND, self::actionOf($dom, 'backend_missing'));
	}

	public function testOnlyTheCurrentBannerIsVisibleAndTheStateAreaIsAnnounced(): void {
		$dom = $this->renderTemplate('version_patch_differs');
		$visible = $dom->query('//div[@data-state and not(@hidden)]');
		self::assertNotFalse($visible);
		self::assertSame(1, $visible->length);

		$area = $dom->query("//div[@id='pii-backend-state' and @role='status' and @aria-live='polite' and @tabindex='-1']");
		self::assertNotFalse($area);
		self::assertSame(1, $area->length);
		$failed = $dom->query("//div[@id='pii-recheck-failed' and @hidden]");
		self::assertNotFalse($failed);
		self::assertSame(1, $failed->length);
		$button = $dom->query("//button[@id='pii-recheck']//span[@id='pii-recheck-label']");
		self::assertNotFalse($button);
		self::assertSame(1, $button->length);
	}

	public function testAnUnknownStateRendersAsUnreachable(): void {
		$dom = $this->renderTemplate('something_else');
		$visible = $dom->query("//div[@data-state='backend_unreachable' and not(@hidden)]");
		self::assertNotFalse($visible);
		self::assertSame(1, $visible->length);
	}

	/**
	 * The visible lines of the protection area, in document order.
	 *
	 * @return list<string>
	 */
	private static function visibleLayers(\DOMXPath $dom): array {
		$lines = $dom->query("//div[@id='pii-sandbox-state' and not(@hidden)]//div[@data-sandbox and not(@hidden)]//p[@data-layer and not(@hidden)]");
		self::assertNotFalse($lines);
		$found = [];
		foreach ($lines as $line) {
			if ($line instanceof \DOMElement) {
				$found[] = $line->getAttribute('data-layer');
			}
		}
		return $found;
	}

	public function testFullIsolationShowsNoProtectionNotice(): void {
		$dom = $this->renderTemplate('ok', self::FIRST, []);
		$area = $dom->query("//div[@id='pii-sandbox-state' and @hidden]");
		self::assertNotFalse($area);
		self::assertSame(1, $area->length);
		self::assertSame([], self::visibleLayers($dom));
	}

	/**
	 * @return iterable<string, array{mixed, list<string>}>
	 */
	public static function protectionCases(): iterable {
		yield 'no seccomp' => [['seccomp'], ['seccomp']];
		yield 'no landlock' => [['landlock'], ['landlock']];
		yield 'jail failed' => [['jail'], ['jail']];
		yield 'old landlock' => [['landlock_scope'], ['landlock_scope']];
		yield 'everything' => [['jail', 'seccomp', 'landlock'], ['seccomp', 'landlock', 'jail']];
		yield 'everything plus the old version' => [
			['jail', 'seccomp', 'landlock', 'landlock_scope'],
			['seccomp', 'landlock', 'landlock_scope', 'jail'],
		];
		yield 'unknown state' => [null, []];
		yield 'foreign words only' => [['<script>', 'net'], []];
	}

	/**
	 * @param list<string> $expected
	 */
	#[DataProvider('protectionCases')]
	public function testEveryMissingLayerShowsItsLine(mixed $degraded, array $expected): void {
		self::assertSame($expected, self::visibleLayers($this->renderTemplate('ok', self::FIRST, $degraded)));
	}

	public function testEachBannerCarriesItsRemedyAndNoForeignText(): void {
		$dom = $this->renderTemplate('ok', self::FIRST, ['landlock', 'landlock_scope', 'jail', '<b>x</b>']);
		$layers = $dom->query("//div[@data-sandbox='layers' and not(@hidden)]//p[contains(@class, 'pii-banner__remedy')]");
		$scope = $dom->query("//div[@data-sandbox='scope' and not(@hidden)]//p[contains(@class, 'pii-banner__remedy')]");
		$jail = $dom->query("//div[@data-sandbox='jail' and not(@hidden)]//p[contains(@class, 'pii-banner__remedy')]");
		self::assertNotFalse($layers);
		self::assertNotFalse($scope);
		self::assertNotFalse($jail);
		self::assertSame(1, $layers->length);
		self::assertSame(1, $scope->length);
		self::assertSame(1, $jail->length);
		self::assertStringContainsString('seccomp and Landlock enabled', (string)$layers->item(0)?->textContent);
		// L-02-03: the remedy of the old version names the ABI, the kernel
		// number only as orientation (owner 2026-12-13).
		self::assertSame(
			'Run the container on a Linux kernel with Landlock ABI 6 or newer (Linux 6.12 or newer).',
			$scope->item(0)?->textContent,
		);
		self::assertSame('Restart the backend container and check its log.', $jail->item(0)?->textContent);

		$html = $dom->document->saveHTML();
		self::assertIsString($html);
		self::assertStringNotContainsString('<b>x</b>', $html);
	}

	public function testTheOldLandlockVersionShowsOneLineInItsOwnBanner(): void {
		// L-02-03: the only visible line is landlock_scope, in the banner
		// data-sandbox="scope"; the lines of the other banners stay hidden and
		// their banners with them.
		$dom = $this->renderTemplate('ok', self::FIRST, ['landlock_scope']);
		self::assertSame(['landlock_scope'], self::visibleLayers($dom));

		$banners = $dom->query('//div[@id=\'pii-sandbox-state\' and not(@hidden)]//div[@data-sandbox and not(@hidden)]');
		self::assertNotFalse($banners);
		self::assertSame(1, $banners->length);
		$banner = $banners->item(0);
		self::assertInstanceOf(\DOMElement::class, $banner);
		self::assertSame('scope', $banner->getAttribute('data-sandbox'));
		self::assertStringContainsString('pii-banner--warning', $banner->getAttribute('class'));

		$line = $dom->query("//div[@data-sandbox='scope']//p[@data-layer='landlock_scope']");
		self::assertNotFalse($line);
		self::assertSame(
			'File access restriction for helper processes outdated (Landlock ABI below 6). Analyses run with reduced protection.',
			$line->item(0)?->textContent,
		);
	}

	public function testTheFormPassesCodesVersionsAndTimeOnly(): void {
		$exApp = $this->createMock(ExAppService::class);
		$exApp->method('backendState')->willReturn([
			'state' => 'ok',
			'ownVersion' => '0.1.0',
			'backendVersion' => '0.1.1',
			'checkedAt' => 1_800_000_000,
			'companion' => 'ok',
		]);
		$formatter = $this->createMock(IDateTimeFormatter::class);
		$formatter->method('formatTime')->willReturn('14:00:00');
		$urls = $this->createMock(IURLGenerator::class);

		$admin = new Admin($exApp, $formatter, $urls, $this->createMock(ITimeFactory::class), $this->createMock(LoggerInterface::class));
		$form = $admin->getForm();

		self::assertSame('admin', $form->getTemplateName());
		self::assertSame(TemplateResponse::RENDER_AS_BLANK, $form->getRenderAs());
		$parameters = $form->getParams();
		self::assertSame('ok', $parameters['state']);
		self::assertSame('0.1.1', $parameters['backendVersion']);
		self::assertSame('14:00:00', $parameters['checkedAtText']);
		self::assertSame($urls, $parameters['urlGenerator']);
		self::assertSame('pii_redaction', $admin->getSection());
		self::assertSame(50, $admin->getPriority());
	}

	public function testTheFormPassesTheMissingLayers(): void {
		$exApp = $this->createMock(ExAppService::class);
		$exApp->method('backendState')->willReturn([
			'state' => 'ok',
			'ownVersion' => '0.1.0',
			'backendVersion' => '0.1.0',
			'checkedAt' => 1_800_000_000,
			'companion' => 'ok',
			'sandboxDegraded' => ['seccomp', 'jail'],
		]);
		$admin = new Admin($exApp, $this->createMock(IDateTimeFormatter::class), $this->createMock(IURLGenerator::class), $this->createMock(ITimeFactory::class), $this->createMock(LoggerInterface::class));

		self::assertSame(['seccomp', 'jail'], $admin->getForm()->getParams()['sandboxDegraded']);
	}

	public function testAThrowingStateRendersAsUnreachable(): void {
		$exApp = $this->createMock(ExAppService::class);
		$exApp->method('backendState')->willThrowException(new \RuntimeException('down'));
		$exApp->method('ownVersion')->willReturn('0.1.0');
		$time = $this->createMock(ITimeFactory::class);
		$time->method('getTime')->willReturn(1_800_000_000);

		$admin = new Admin($exApp, $this->createMock(IDateTimeFormatter::class), $this->createMock(IURLGenerator::class), $time, $this->createMock(LoggerInterface::class));

		$parameters = $admin->getForm()->getParams();
		self::assertSame('backend_unreachable', $parameters['state']);
		self::assertArrayHasKey('sandboxDegraded', $parameters);
		self::assertNull($parameters['sandboxDegraded']);
	}

	public function testTheSectionValues(): void {
		$l = $this->createMock(IL10N::class);
		$l->method('t')->willReturnArgument(0);
		$urls = $this->createMock(IURLGenerator::class);
		$urls->method('imagePath')->with('pii_redaction', 'app-dark.svg')->willReturn('/apps/pii_redaction/img/app-dark.svg');

		$section = new Section($l, $urls);

		self::assertSame('pii_redaction', $section->getID());
		self::assertSame('PII Redaction', $section->getName());
		self::assertSame(75, $section->getPriority());
		self::assertSame('/apps/pii_redaction/img/app-dark.svg', $section->getIcon());
	}
}
