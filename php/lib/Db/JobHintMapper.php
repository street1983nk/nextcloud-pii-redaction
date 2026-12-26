<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Db;

use OCP\AppFramework\Db\QBMapper;
use OCP\DB\QueryBuilder\IQueryBuilder;
use OCP\IDBConnection;
use Psr\Log\LoggerInterface;

/**
 * The hints of a job (plan 03-08, DOC-03): what the container reported with
 * ack(review) about content the page does not show, as HintType words and
 * numbers.
 *
 * A job has exactly one current list. A new analysis of the same job
 * replaces it as a whole (insertForJob), it never appends; created_at tells
 * JobService::hintsAcknowledged which acknowledgment belongs to which list.
 * The rows live as long as the job, like its events: rows go away only in a
 * method whose name ends with ForJob.
 *
 * @template-extends QBMapper<JobHint>
 */
final class JobHintMapper extends QBMapper {
	public const TABLE_NAME = 'pii_job_hints';

	public function __construct(
		IDBConnection $db,
		private LoggerInterface $logger,
	) {
		parent::__construct($db, self::TABLE_NAME, JobHint::class);
	}

	/**
	 * Replaces every hint of the job by $hints, stamped with $now, in one
	 * transaction: a reader sees the old list or the new one, never a mix.
	 * An empty list leaves the job without hints. Inside the transaction of a
	 * caller it is part of that one, and a lock there is for the caller to try
	 * again: MariaDB ends the whole transaction on a deadlock.
	 *
	 * @param list<array{type: string, page: ?int, rect: ?list<int>, count: int}> $hints
	 */
	public function insertForJob(int $jobId, array $hints, int $now): void {
		// Built before the transaction, so a wrong word throws before any write.
		$rows = array_map(static fn (array $hint): JobHint => JobHint::fromChecked($jobId, $hint, $now), $hints);
		$replace = function () use ($jobId, $rows): void {
			$qb = $this->db->getQueryBuilder();
			$qb->delete(self::TABLE_NAME)
				->where($qb->expr()->eq('job_id', $qb->createNamedParameter($jobId, IQueryBuilder::PARAM_INT)))
				->executeStatement();
			foreach ($rows as $row) {
				// A copy per attempt: a retried attempt must not carry the id
				// of an insert that was rolled back.
				$this->insert(self::fresh($row));
			}
		};
		if ($this->db->inTransaction()) {
			$replace();
			return;
		}
		(new RetriedTransaction($this->db, $this->logger))->run($replace);
	}

	/**
	 * The current hints of the job in the order they came, in the form of
	 * the ack.
	 *
	 * @return list<array{type: string, page: ?int, rect: ?list<int>, count: int}>
	 */
	public function findForJob(int $jobId): array {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('job_id', $qb->createNamedParameter($jobId, IQueryBuilder::PARAM_INT)))
			->orderBy('id', 'ASC');
		return array_values(array_map(static fn (JobHint $row): array => $row->toAnswer(), $this->findEntities($qb)));
	}

	public function countForJob(int $jobId): int {
		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('*', 'total'))
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('job_id', $qb->createNamedParameter($jobId, IQueryBuilder::PARAM_INT)));
		$result = $qb->executeQuery();
		$total = (int)$result->fetchOne();
		$result->closeCursor();
		return $total;
	}

	/**
	 * When the current list of the job was stored, or null when the job has
	 * no hints.
	 */
	public function latestCreatedAt(int $jobId): ?int {
		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->max('created_at'))
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('job_id', $qb->createNamedParameter($jobId, IQueryBuilder::PARAM_INT)));
		$result = $qb->executeQuery();
		$latest = $result->fetchOne();
		$result->closeCursor();
		return ($latest === null || $latest === false) ? null : (int)$latest;
	}

	/** A copy of $row without an id, so insert() can run on it again. */
	private static function fresh(JobHint $row): JobHint {
		$copy = new JobHint();
		$copy->setJobId($row->getJobId());
		$copy->setHintType($row->getHintType());
		$copy->setPage($row->getPage());
		$copy->setX0($row->getX0());
		$copy->setY0($row->getY0());
		$copy->setX1($row->getX1());
		$copy->setY1($row->getY1());
		$copy->setHits($row->getHits());
		$copy->setCreatedAt($row->getCreatedAt());
		return $copy;
	}
}
