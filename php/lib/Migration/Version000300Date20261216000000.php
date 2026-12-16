<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Migration;

use Closure;
use OCP\DB\ISchemaWrapper;
use OCP\DB\Types;
use OCP\Migration\IOutput;
use OCP\Migration\SimpleMigrationStep;

/**
 * The table of the hints of phase 3 (DOC-03, D-03-01, plan 03-08).
 *
 * pii_job_hints holds what the container reported with ack(review) about
 * content the page does not show: a word from OCA\PiiRedaction\Model\HintType,
 * an optional page, an optional rectangle on the 0 to 10000 scale of the page
 * and a count. Only words of that closed list and whole numbers, never a text
 * of the document; QueueController::ackReview refuses anything else before it
 * gets here. There is deliberately no column that could carry clear text, the
 * same rule as for the tables of the first migration
 * (backend/tests/test_php_schema.py reads every migration).
 *
 * created_at is the time the list was stored. A new analysis of the same job
 * replaces the whole list (JobHintMapper::insertForJob), so an acknowledgment
 * recorded before that time does not count for the new hints
 * (JobService::hintsAcknowledged). The rows live as long as the events of the
 * job.
 *
 * A new migration instead of a change to the first one: installations of
 * phase 1 and 2 already ran that one and would never see the table.
 *
 * The class name and the file name are identical to the character: Nextcloud
 * loads migrations by file name, a mismatch means the step silently never runs.
 */
final class Version000300Date20261216000000 extends SimpleMigrationStep {
	/**
	 * Guarded by hasTable(), so a replay after a failed upgrade is a no-op
	 * instead of an exception.
	 */
	public function changeSchema(IOutput $output, Closure $schemaClosure, array $options): ?ISchemaWrapper {
		/** @var ISchemaWrapper $schema */
		$schema = $schemaClosure();

		if ($schema->hasTable('pii_job_hints')) {
			return null;
		}

		$table = $schema->createTable('pii_job_hints');

		$table->addColumn('id', Types::BIGINT, ['autoincrement' => true, 'notnull' => true, 'length' => 64]);
		$table->addColumn('job_id', Types::BIGINT, ['notnull' => true, 'length' => 64]);
		// A word from HintType, the longest has 20 characters.
		$table->addColumn('hint_type', Types::STRING, ['notnull' => true, 'length' => 32]);
		// 1 to pagesTotal, or null for a hint about the whole document.
		$table->addColumn('page', Types::INTEGER, ['notnull' => false]);
		// The rectangle on the 0 to 10000 scale of the page, all four or none.
		$table->addColumn('x0', Types::SMALLINT, ['notnull' => false]);
		$table->addColumn('y0', Types::SMALLINT, ['notnull' => false]);
		$table->addColumn('x1', Types::SMALLINT, ['notnull' => false]);
		$table->addColumn('y1', Types::SMALLINT, ['notnull' => false]);
		// How many places the hint stands for, 1 to 10000000.
		$table->addColumn('hits', Types::INTEGER, ['notnull' => true]);
		$table->addColumn('created_at', Types::BIGINT, ['notnull' => true, 'length' => 64]);

		$table->setPrimaryKey(['id'], 'pii_hints_pk');
		$table->addIndex(['job_id'], 'pii_hints_job');

		return $schema;
	}
}
