<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Race;

use OCP\DB\QueryBuilder\IQueryBuilder;
use OCP\IDBConnection;
use OCP\Notification\IDeferrableApp;
use OCP\Notification\INotification;

/**
 * Stands in for the notifications app, which nextcloud/server does not carry:
 * its entries live in a table and go through the connection of the server,
 * so a second process sees them exactly when the database lets it.
 * markProcessed takes every entry of the user and the object, notify adds one.
 */
final class EntryTableApp implements IDeferrableApp {
	public const TABLE = 'pii_test_entries';

	/** Runs before an entry is stored, so between the dismiss and the notify. */
	public static ?\Closure $beforeEntry = null;

	/** The manager cannot forget an app: without its table this one is silent. */
	private static bool $gone = false;

	public function __construct(
		private IDBConnection $db,
	) {
	}

	public static function createTable(IDBConnection $db): void {
		self::dropTable($db);
		$db->executeStatement('CREATE TABLE `*PREFIX*' . self::TABLE . '` (`entry` VARCHAR(32) NOT NULL PRIMARY KEY, `uid` VARCHAR(64) NOT NULL, `object` VARCHAR(64) NOT NULL, `subject` VARCHAR(64) NOT NULL)');
		self::$gone = false;
	}

	public static function dropTable(IDBConnection $db): void {
		self::$gone = true;
		$db->executeStatement('DROP TABLE IF EXISTS `*PREFIX*' . self::TABLE . '`');
	}

	public function notify(INotification $notification): void {
		$gap = self::$beforeEntry;
		self::$beforeEntry = null;
		if ($gap !== null) {
			$gap();
		}
		$qb = $this->db->getQueryBuilder();
		$qb->insert(self::TABLE)->values([
			'entry' => $qb->createNamedParameter(bin2hex(random_bytes(16))),
			'uid' => $qb->createNamedParameter($notification->getUser()),
			'object' => $qb->createNamedParameter($notification->getObjectId()),
			'subject' => $qb->createNamedParameter($notification->getSubject()),
		]);
		$qb->executeStatement();
	}

	public function markProcessed(INotification $notification): void {
		if (self::$gone) {
			return;
		}
		$qb = $this->db->getQueryBuilder();
		$qb->delete(self::TABLE)
			->where($qb->expr()->eq('uid', $qb->createNamedParameter($notification->getUser())))
			->andWhere($qb->expr()->eq('object', $qb->createNamedParameter($notification->getObjectId())));
		$qb->executeStatement();
	}

	public function getCount(INotification $notification): int {
		return count(self::subjects($this->db, (int)$notification->getObjectId()));
	}

	/** @return list<string> the subjects a user sees for the job, sorted */
	public static function subjects(IDBConnection $db, int $jobId): array {
		$qb = $db->getQueryBuilder();
		$qb->select('subject')->from(self::TABLE)
			->where($qb->expr()->eq('object', $qb->createNamedParameter((string)$jobId, IQueryBuilder::PARAM_STR)))
			->orderBy('subject', 'ASC');
		$result = $qb->executeQuery();
		$subjects = array_map('strval', $result->fetchAll(\PDO::FETCH_COLUMN));
		$result->closeCursor();
		return array_values($subjects);
	}

	public function defer(): void {
	}

	public function flush(): void {
	}
}
