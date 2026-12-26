<?php

declare(strict_types=1);

/**
 * The second process of NotificationRaceTest, with its own connection:
 * php rival.php <action> <job id> <directory>. It reads the job, says
 * "loaded", waits for "go", says "started", acts and says "done". Each word
 * is an empty file in the directory.
 */

use OCA\PiiRedaction\Db\JobMapper;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;
use OCA\PiiRedaction\Tests\Race\EntryTableApp;
use OCA\PiiRedaction\Tests\Race\JobAction;
use OCP\App\IAppManager;
use OCP\Notification\IManager;
use OCP\Server;

define('OC_CONSOLE', 1);
$root = getenv('NEXTCLOUD_SERVER_ROOT');
require_once (is_string($root) && $root !== '' ? $root : dirname(__DIR__, 4)) . '/lib/base.php';
require_once dirname(__DIR__, 2) . '/vendor/autoload.php';

[, $action, $jobId, $dir] = $argv;
Server::get(IAppManager::class)->loadApp('pii_redaction');
Server::get(IManager::class)->registerApp(EntryTableApp::class);
$service = Server::get(JobService::class);
$sender = Server::get(NotificationSender::class);
$job = Server::get(JobMapper::class)->find((int)$jobId);

touch($dir . '/loaded');
$end = microtime(true) + 60;
while (!is_file($dir . '/go')) {
	if (microtime(true) > $end) {
		fwrite(STDERR, "nobody said go\n");
		exit(1);
	}
	usleep(2000);
}
touch($dir . '/started');
JobAction::from($action)->on($job, $service, $sender);
touch($dir . '/done');
