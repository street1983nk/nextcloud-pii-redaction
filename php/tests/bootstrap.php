<?php

declare(strict_types=1);

/**
 * Bootstrap of the PHPUnit suite of the PHP app (taken over from Findling).
 *
 * The suite mocks OCP interfaces, so OCP has to exist before the first test
 * class loads. The one supported way: run inside a checkout of
 * nextcloud/server with this app in apps/pii_redaction, server bootstrap
 * first, then the composer autoloader of this app for OCA\PiiRedaction and
 * OCA\PiiRedaction\Tests.
 *
 * A missing server checkout would otherwise surface much later as "Class
 * OCP\Files\IRootFolder not found" inside a test, which reads like a broken
 * test and is really a broken path. So the path is checked here, once.
 *
 * Default layout: the CI job puts the server at the workspace root and MOVES
 * the php directory of this repository to apps/pii_redaction, so the
 * server root is three levels above this directory. NEXTCLOUD_SERVER_ROOT
 * overrides that for any other layout.
 */
$serverRoot = getenv('NEXTCLOUD_SERVER_ROOT');
if (!is_string($serverRoot) || $serverRoot === '') {
	$serverRoot = dirname(__DIR__, 3);
	$origin = 'the default layout, three levels above ' . __DIR__;
} else {
	$origin = 'the environment variable NEXTCLOUD_SERVER_ROOT';
}

$serverBootstrap = rtrim($serverRoot, '/\\') . '/tests/bootstrap.php';

if (!is_file($serverBootstrap)) {
	fwrite(STDERR, <<<MESSAGE

		PII Redaction test bootstrap: no nextcloud/server checkout at this path.

		  looked for : {$serverBootstrap}
		  taken from : {$origin}

		This suite mocks OCP interfaces, so it can only run inside a checkout of
		nextcloud/server with this app placed in apps/pii_redaction. Point
		NEXTCLOUD_SERVER_ROOT at the root of that checkout, or move the app into
		apps/pii_redaction of one. The job "phpunit" in
		.github/workflows/php.yml is the reference layout.


		MESSAGE);
	exit(1);
}

/**
 * The bootstrap of the server loads every app of its apps directory, also
 * those that were never installed. Their tables are missing, and the first
 * test that sets up the files of a real user ends in files_external. So only
 * the enabled apps are loaded, as on a running server.
 */
putenv('TEST_DONT_LOAD_APPS=1');
require_once $serverBootstrap;
\OCP\Server::get(\OCP\App\IAppManager::class)->loadApps();

/**
 * The autoloader of this app, second on purpose: it adds OCA\PiiRedaction
 * and OCA\PiiRedaction\Tests on top of the server's autoload space.
 */
$appAutoload = dirname(__DIR__) . '/vendor/autoload.php';

if (!is_file($appAutoload)) {
	fwrite(STDERR, <<<MESSAGE

		PII Redaction test bootstrap: no vendor/autoload.php next to this suite.

		  looked for : {$appAutoload}

		Run "composer install" in the php directory of this app first.


		MESSAGE);
	exit(1);
}

require_once $appAutoload;
