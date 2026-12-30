<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Db;

use OCA\PiiRedaction\Model\Lang;
use OCA\PiiRedaction\Model\Mode;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Stage;
use OCA\PiiRedaction\Model\Status;
use OCA\PiiRedaction\Model\Task;
use OCP\AppFramework\Db\QBMapper;
use OCP\AppFramework\Utility\ITimeFactory;
use OCP\DB\Exception as DbException;
use OCP\DB\QueryBuilder\ICompositeExpression;
use OCP\DB\QueryBuilder\IParameter;
use OCP\DB\QueryBuilder\IQueryBuilder;
use OCP\IDBConnection;

/**
 * The job table and the pull queue on top of it (Findling QueueMapper,
 * reduced to one job at a time).
 *
 * The container asks for work; nobody pushes anything into it. A claim is a
 * conditional UPDATE that repeats the "free" condition in its WHERE and sets
 * a random token; whoever reads that token back has won. The claim takes no
 * row lock beforehand and needs no self-referencing subquery (MySQL refuses
 * those in an UPDATE, error 1093), so the same code holds on SQLite,
 * MySQL/MariaDB and PostgreSQL. Only hold() locks a row, for the notification.
 *
 * "One analyze or apply job at a time" is the single row of pii_slot: the
 * first UPDATE of a claim takes the slot only where its lease has run out.
 * Purge jobs only delete container state and do not take the slot.
 *
 * The only clock is ITimeFactory::getTime(), so tests can move it.
 *
 * @template-extends QBMapper<Job>
 */
final class JobMapper extends QBMapper {
	public const TABLE_NAME = 'pii_jobs';
	public const SLOT_TABLE = 'pii_slot';
	public const SLOT_ID = 1;

	// Lease lengths in seconds and the attempt cap: provisional, phase 8 sets
	// the values after measuring (pages times seconds per page plus cold start).
	public const LEASE_ANALYZE = 120;
	public const LEASE_APPLY = 300;
	public const LEASE_PURGE = 60;
	/** Hand-outs of a task, and new attempts for a finished copy (CleanupJob). */
	public const MAX_ATTEMPTS = 3;
	/**
	 * How long an unfinished job may stand without a change, in seconds: 14
	 * days (owner decision 26.12.2026). The container keeps its files for 45
	 * days, longer than three such stretches in a row (review, hints confirmed,
	 * approved), so a new value changes that too. The attempts to place a
	 * verified copy are not covered: each begins a stretch of its own, and with
	 * a cron that runs only every two weeks the container may have deleted the
	 * copy before the last one. The job then ends as repeatedly_stuck.
	 */
	public const RETENTION = 14 * 86400;

	/** Upper bound of candidates one claim looks at before it gives up. */
	private const MAX_CANDIDATES = 50;

	public function __construct(
		IDBConnection $db,
		private ITimeFactory $time,
	) {
		parent::__construct($db, self::TABLE_NAME, Job::class);
	}

	public function find(int $id): Job {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('id', $qb->createNamedParameter($id, IQueryBuilder::PARAM_INT)));
		return $this->findEntity($qb);
	}

	public function enqueue(int $fileId, string $uid, string $etag, Mode $mode, Lang $lang): Job {
		$now = $this->time->getTime();
		$job = new Job();
		$job->setFileId($fileId);
		$job->setInitiatorUid($uid);
		$job->setFileEtag($etag);
		$job->setMode($mode->value);
		$job->setLang($lang->value);
		$job->setStatus(Status::Queued->value);
		$job->setTask(Task::Analyze->value);
		$job->setStage(Stage::Waiting->value);
		$job->setAttempts(0);
		$job->setLeaseUntil(0);
		$job->setCreatedAt($now);
		$job->setUpdatedAt($now);
		// 0: the job ends RETENTION after its last change. Any other value is
		// the moment it ends instead; today only a finished copy that waits
		// for cron gets one, once (postpone, CleanupJob). When a job ends is
		// decided in due() alone. 0 equals the entity default, so the INSERT
		// skips it and the database default 0 of the migration fills it.
		$job->setExpiresAt(0);
		return $this->insert($job);
	}

	/**
	 * Stores the changes of $job, but only while the stored state is still one
	 * of $from: the WHERE decides between two processes that both read the job
	 * before, so an ended job never comes back. False when the job has moved
	 * on; nothing is stored then.
	 *
	 * The lease is left alone: it belongs to the claim, and the claim may be a
	 * newer one than $job knows. release() takes it away, and giveUp() after
	 * the last attempt.
	 *
	 * With $due the stored job also has to be due at this moment, in the same
	 * WHERE: a claim of the container and a click of the user move updated_at,
	 * so whoever ends an old job loses against both.
	 *
	 * With $held the claim $job was read with also has to be the current one,
	 * in the same WHERE: the state alone does not tell a hand-out from the
	 * next one of the same job, and what a container reports belongs to its own.
	 *
	 * Without a change there is nothing to store (an UPDATE without SET is an
	 * error), and only the question for the state is left: a setter of the
	 * entity that gets the old value marks no change.
	 *
	 * @param list<string> $from
	 */
	public function updateFrom(Job $job, array $from, bool $due = false, bool $held = false): bool {
		$changed = array_diff(array_keys($job->getUpdatedFields()), ['id', 'claimToken', 'leaseUntil']);
		$qb = $this->db->getQueryBuilder();
		if ($changed === []) {
			$qb->select($qb->func()->count('id'))->from(self::TABLE_NAME);
		} else {
			$qb->update(self::TABLE_NAME);
		}
		foreach ($changed as $property) {
			$value = $job->{'get' . ucfirst($property)}();
			$qb->set($job->propertyToColumn($property), $qb->createNamedParameter($value, $this->getParameterTypeForProperty($job, $property)));
		}
		$qb->where($qb->expr()->eq('id', $qb->createNamedParameter($job->getId(), IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->in('status', $qb->createNamedParameter($from, IQueryBuilder::PARAM_STR_ARRAY)));
		if ($due) {
			$qb->andWhere($this->due($qb));
		}
		if ($held) {
			$token = $job->getClaimToken();
			$qb->andWhere($token === null ? $qb->expr()->isNull('claim_token') : $qb->expr()->eq('claim_token', $qb->createNamedParameter($token)));
		}
		return ($changed === [] ? $this->countFrom($qb) : $qb->executeStatement()) === 1;
	}

	/**
	 * The unfinished jobs that are due, a page in id order behind $afterId.
	 * Every state that is not an end counts, also one a later phase adds.
	 *
	 * @return list<Job>
	 */
	public function findDue(int $afterId, int $limit): array {
		$unfinished = array_filter(Status::cases(), static fn (Status $status): bool => !$status->isTerminal());
		$values = array_values(array_map(static fn (Status $status): string => $status->value, $unfinished));
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')
			->from(self::TABLE_NAME)
			->where($qb->expr()->gt('id', $qb->createNamedParameter($afterId, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->in('status', $qb->createNamedParameter($values, IQueryBuilder::PARAM_STR_ARRAY)))
			->andWhere($this->due($qb))
			->orderBy('id', 'ASC')
			->setMaxResults($limit);
		return $this->findEntities($qb);
	}

	/**
	 * Lets a finished copy end at $until instead, once: only while the job is
	 * still verified and has no such moment yet. updated_at stays, the job did
	 * not change.
	 */
	public function postpone(Job $job, int $until): bool {
		$qb = $this->db->getQueryBuilder();
		$qb->update(self::TABLE_NAME)
			->set('expires_at', $qb->createNamedParameter($until, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($job->getId(), IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('status', $qb->createNamedParameter(Status::Verified->value)))
			->andWhere($qb->expr()->eq('expires_at', $qb->createNamedParameter(0, IQueryBuilder::PARAM_INT)));
		return $qb->executeStatement() === 1;
	}

	/**
	 * The finished copies nothing has happened to since $before, a page in id
	 * order behind $afterId: their background job waits, or it is lost.
	 *
	 * @return list<Job>
	 */
	public function findIdleCopies(int $before, int $afterId, int $limit): array {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')
			->from(self::TABLE_NAME)
			->where($qb->expr()->gt('id', $qb->createNamedParameter($afterId, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('status', $qb->createNamedParameter(Status::Verified->value)))
			->andWhere($qb->expr()->lte('updated_at', $qb->createNamedParameter($before, IQueryBuilder::PARAM_INT)))
			->orderBy('id', 'ASC')
			->setMaxResults($limit);
		return $this->findEntities($qb);
	}

	/**
	 * The background job of a copy starts: a change of the job, so neither the
	 * retention nor another attempt can overtake it, both ask for the age in
	 * the statement or while they hold the row. Both columns are written
	 * whatever they were. False when the job is no longer verified.
	 */
	public function startCopy(int $id): bool {
		$qb = $this->db->getQueryBuilder();
		$qb->update(self::TABLE_NAME)
			->set('updated_at', $qb->createNamedParameter($this->time->getTime(), IQueryBuilder::PARAM_INT))
			->set('expires_at', $qb->createNamedParameter(0, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($id, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('status', $qb->createNamedParameter(Status::Verified->value)));
		return $qb->executeStatement() === 1;
	}

	/** Whether any job has this file as its copy, whatever its state and user. */
	public function isOutput(int $fileId): bool {
		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('id'))
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('output_file_id', $qb->createNamedParameter($fileId, IQueryBuilder::PARAM_INT)));
		return $this->countFrom($qb) > 0;
	}

	/**
	 * When a job is due, the one definition for reading and for ending it:
	 * RETENTION after its last change, or at expires_at when that is set. A
	 * task with a live lease is running and never due.
	 */
	private function due(IQueryBuilder $qb): ICompositeExpression {
		$now = $this->time->getTime();
		$value = static fn (int $number): IParameter => $qb->createNamedParameter($number, IQueryBuilder::PARAM_INT);
		return $qb->expr()->andX(
			$qb->expr()->lte('lease_until', $value($now)),
			$qb->expr()->orX(
				$qb->expr()->andX(
					$qb->expr()->eq('expires_at', $value(0)),
					$qb->expr()->lte('updated_at', $value($now - self::RETENTION)),
				),
				$qb->expr()->andX(
					$qb->expr()->gt('expires_at', $value(0)),
					$qb->expr()->lte('expires_at', $value($now)),
				),
			),
		);
	}

	/**
	 * The stored job, held for the caller until its transaction ends: every
	 * other process that changes or holds this job waits. The UPDATE changes
	 * nothing; it takes the row lock on MySQL/MariaDB and PostgreSQL and the
	 * write lock on SQLite, which has no SELECT FOR UPDATE. It has to be the
	 * first statement of the transaction, SQLite waits only then. The read
	 * comes after it, so it sees what the process before stored.
	 */
	public function hold(int $id): Job {
		$qb = $this->db->getQueryBuilder();
		$qb->update(self::TABLE_NAME)
			->set('attempts', $qb->createFunction('attempts'))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($id, IQueryBuilder::PARAM_INT)));
		$qb->executeStatement();
		return $this->find($id);
	}

	/**
	 * The open job of this user on this file and this etag, if any: a second
	 * start returns it instead of creating a twin (RESEARCH Pitfall K).
	 */
	public function findOpenFor(int $fileId, string $uid, string $etag): ?Job {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('file_id', $qb->createNamedParameter($fileId, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('initiator_uid', $qb->createNamedParameter($uid)))
			->andWhere($qb->expr()->eq('file_etag', $qb->createNamedParameter($etag)))
			->andWhere($qb->expr()->in('status', $qb->createNamedParameter(Status::openValues(), IQueryBuilder::PARAM_STR_ARRAY)))
			->orderBy('id', 'ASC')
			->setMaxResults(1);
		$jobs = $this->findEntities($qb);
		return $jobs[0] ?? null;
	}

	/**
	 * Every open job on a file, of any user: the file listener marks them
	 * stale or cancelled when the file is written or deleted.
	 *
	 * @return list<Job>
	 */
	public function findOpenByFile(int $fileId): array {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('file_id', $qb->createNamedParameter($fileId, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->in('status', $qb->createNamedParameter(Status::openValues(), IQueryBuilder::PARAM_STR_ARRAY)))
			->orderBy('id', 'ASC');
		return $this->findEntities($qb);
	}

	/**
	 * The files that have an open job, each once: a deleted folder is asked
	 * for these instead of being walked. One query, almost always empty.
	 *
	 * @return list<int>
	 */
	public function openFileIds(): array {
		$qb = $this->db->getQueryBuilder();
		$qb->selectDistinct('file_id')
			->from(self::TABLE_NAME)
			->where($qb->expr()->in('status', $qb->createNamedParameter(Status::openValues(), IQueryBuilder::PARAM_STR_ARRAY)));
		$result = $qb->executeQuery();
		$ids = array_map(static fn (mixed $id): int => (int)$id, $result->fetchAll(\PDO::FETCH_COLUMN));
		$result->closeCursor();
		return array_values($ids);
	}

	/**
	 * The token of the claim stored for this job, or null. A caller that has
	 * just updated the row in its transaction reads a token no other process
	 * can replace before that transaction ends.
	 */
	public function storedToken(int $id): ?string {
		$token = $this->find($id)->getClaimToken();
		return $token === '' ? null : $token;
	}

	/**
	 * Inserts the one slot row. A second insert violates the primary key and
	 * is swallowed, so this is safe to call before every claim.
	 */
	public function ensureSlot(): void {
		// Look first: on PostgreSQL a failed statement inside a caller's
		// transaction would abort that transaction, so the insert is the
		// exception, not the rule.
		$probe = $this->db->getQueryBuilder();
		$probe->select($probe->func()->count('id'))
			->from(self::SLOT_TABLE)
			->where($probe->expr()->eq('id', $probe->createNamedParameter(self::SLOT_ID, IQueryBuilder::PARAM_INT)));
		if ($this->countFrom($probe) > 0) {
			return;
		}

		$qb = $this->db->getQueryBuilder();
		$qb->insert(self::SLOT_TABLE)
			->values([
				'id' => $qb->createNamedParameter(self::SLOT_ID, IQueryBuilder::PARAM_INT),
				'lease_until' => $qb->createNamedParameter(0, IQueryBuilder::PARAM_INT),
			]);
		try {
			$qb->executeStatement();
		} catch (DbException $e) {
			if ($e->getReason() !== DbException::REASON_UNIQUE_CONSTRAINT_VIOLATION) {
				throw $e;
			}
		}
	}

	/**
	 * Hands out at most one task: purge first (beside the slot), then apply
	 * before analyze, then jobs whose lease ran out, each in id order.
	 *
	 * @return array{job: Job, token: string, lease: int}|null
	 */
	public function claimNext(): ?array {
		$now = $this->time->getTime();
		$token = self::newToken();

		$purge = $this->claimPurge($now, $token);
		if ($purge !== null) {
			return $purge;
		}

		// Read before any write: the container asks every one to ten
		// seconds, and an empty queue must cost reads only (on SQLite every
		// write competes with the logins of the instance). A candidate that
		// a parallel caller takes meanwhile is handled below as before.
		if ($this->nextCandidate($now) === null) {
			return null;
		}

		$this->ensureSlot();
		if (!$this->takeSlot($now, $token)) {
			return null;
		}

		for ($round = 0; $round < self::MAX_CANDIDATES; $round++) {
			$candidate = $this->nextCandidate($now);
			if ($candidate === null) {
				break;
			}
			if ($candidate->getAttempts() >= self::MAX_ATTEMPTS) {
				$this->giveUp($candidate, $now);
				continue;
			}
			$claimed = $this->claimJob($candidate, $now, $token);
			if ($claimed !== null) {
				return $claimed;
			}
			// Another process was faster on the job row. If it ended the job
			// with our token already in it, the slot went back with the job
			// (release), so no further job may start under this token. The
			// container asks again within seconds.
			break;
		}

		$this->freeSlot($token);
		return null;
	}

	/**
	 * Hands out a purge or nothing: for a container that has no memory left
	 * for any other task. A purge does not take the slot, and without one
	 * waiting this only reads.
	 *
	 * @return array{job: Job, token: string, lease: int}|null
	 */
	public function claimPurgeOnly(): ?array {
		return $this->claimPurge($this->time->getTime(), self::newToken());
	}

	/**
	 * Extends the lease of a running task, only with the token of the claim
	 * and only while the lease is still alive. An expired lease stays expired:
	 * the job may already belong to the next claim.
	 */
	public function extendLease(Job $job, string $token): bool {
		$now = $this->time->getTime();
		$until = $now + self::leaseFor($job->getTaskEnum());

		$qb = $this->db->getQueryBuilder();
		$qb->update(self::TABLE_NAME)
			->set('lease_until', $qb->createNamedParameter($until, IQueryBuilder::PARAM_INT))
			->set('updated_at', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($job->getId(), IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('claim_token', $qb->createNamedParameter($token)))
			->andWhere($qb->expr()->gt('lease_until', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT)));
		if ($qb->executeStatement() !== 1) {
			return false;
		}

		$slot = $this->db->getQueryBuilder();
		$slot->update(self::SLOT_TABLE)
			->set('lease_until', $slot->createNamedParameter($until, IQueryBuilder::PARAM_INT))
			->where($slot->expr()->eq('id', $slot->createNamedParameter(self::SLOT_ID, IQueryBuilder::PARAM_INT)))
			->andWhere($slot->expr()->eq('claim_token', $slot->createNamedParameter($token)))
			->andWhere($slot->expr()->gt('lease_until', $slot->createNamedParameter($now, IQueryBuilder::PARAM_INT)));
		// A purge task holds no slot, so zero rows here is no failure.
		$slot->executeStatement();

		$job->setLeaseUntil($until);
		return true;
	}

	/**
	 * Gives the slot and the job row back, only with the token of the claim:
	 * a foreign token changes nothing.
	 */
	public function release(Job $job, string $token): void {
		$this->freeSlot($token);

		$qb = $this->db->getQueryBuilder();
		$qb->update(self::TABLE_NAME)
			->set('claim_token', $qb->createNamedParameter(null, IQueryBuilder::PARAM_NULL))
			->set('lease_until', $qb->createNamedParameter(0, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($job->getId(), IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('claim_token', $qb->createNamedParameter($token)));
		if ($qb->executeStatement() === 1) {
			$job->setClaimToken(null);
			$job->setLeaseUntil(0);
		}
	}

	/**
	 * The real position in the queue: waiting analyze jobs with a smaller id,
	 * plus one when another job holds a live lease on the slot.
	 */
	public function ahead(Job $job): int {
		$now = $this->time->getTime();

		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('id'))
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('status', $qb->createNamedParameter(Status::Queued->value)))
			->andWhere($qb->expr()->eq('task', $qb->createNamedParameter(Task::Analyze->value)))
			->andWhere($qb->expr()->lt('id', $qb->createNamedParameter($job->getId(), IQueryBuilder::PARAM_INT)));
		$count = $this->countFrom($qb);

		$slot = $this->db->getQueryBuilder();
		$slot->select($slot->func()->count('id'))
			->from(self::SLOT_TABLE)
			->where($slot->expr()->eq('id', $slot->createNamedParameter(self::SLOT_ID, IQueryBuilder::PARAM_INT)))
			->andWhere($slot->expr()->gt('lease_until', $slot->createNamedParameter($now, IQueryBuilder::PARAM_INT)))
			->andWhere($slot->expr()->isNotNull('job_id'))
			->andWhere($slot->expr()->neq('job_id', $slot->createNamedParameter($job->getId(), IQueryBuilder::PARAM_INT)));

		return $count + ($this->countFrom($slot) > 0 ? 1 : 0);
	}

	/**
	 * How many open analyze jobs (queued or analyzing) the user holds, for
	 * the limit per user (L-02-11). These two states claim work of the
	 * single worker right now, so they count without an age; confirm waits
	 * on the user and does not count, apply and purge never reach soffice.
	 * No format filter: the format is not stored in pii_jobs (the container
	 * reads it from the file at claim time), and a node lookup per row would
	 * be expensive and belongs to FileAccess only (gate rule 4).
	 */
	public function countOpenAnalyze(string $uid): int {
		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('id'))
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('initiator_uid', $qb->createNamedParameter($uid)))
			->andWhere($qb->expr()->eq('task', $qb->createNamedParameter(Task::Analyze->value)))
			->andWhere($qb->expr()->in('status', $qb->createNamedParameter(
				[Status::Queued->value, Status::Analyzing->value],
				IQueryBuilder::PARAM_STR_ARRAY,
			)));
		return $this->countFrom($qb);
	}

	/**
	 * How many jobs of the user ended as failed/render_timeout since $since,
	 * for the limit per user (L-02-11). Such a job occupied the single worker
	 * for about 120 s. The rows stay in pii_jobs (toPurged only ends the
	 * task, nothing is deleted), so counting over updated_at holds; the
	 * caller passes $since, no clock runs here (gate rule 20).
	 */
	public function countRecentTimeouts(string $uid, int $since): int {
		$qb = $this->db->getQueryBuilder();
		$qb->select($qb->func()->count('id'))
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('initiator_uid', $qb->createNamedParameter($uid)))
			->andWhere($qb->expr()->eq('status', $qb->createNamedParameter(Status::Failed->value)))
			->andWhere($qb->expr()->eq('reason', $qb->createNamedParameter(Reason::RenderTimeout->value)))
			->andWhere($qb->expr()->gte('updated_at', $qb->createNamedParameter($since, IQueryBuilder::PARAM_INT)));
		return $this->countFrom($qb);
	}

	/**
	 * The one that waits longest first. By id alone, a purge whose report never
	 * arrives would come back after its lease before all the others.
	 *
	 * @return array{job: Job, token: string, lease: int}|null
	 */
	private function claimPurge(int $now, string $token): ?array {
		for ($round = 0; $round < self::MAX_CANDIDATES; $round++) {
			$qb = $this->db->getQueryBuilder();
			$qb->select('*')
				->from(self::TABLE_NAME)
				->where($qb->expr()->eq('task', $qb->createNamedParameter(Task::Purge->value)))
				->andWhere($qb->expr()->lte('lease_until', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT)))
				->orderBy('lease_until', 'ASC')
				->addOrderBy('id', 'ASC')
				->setMaxResults(1);
			$candidates = $this->findEntities($qb);
			if ($candidates === []) {
				return null;
			}
			$candidate = $candidates[0];

			$claim = $this->db->getQueryBuilder();
			$claim->update(self::TABLE_NAME)
				->set('claim_token', $claim->createNamedParameter($token))
				->set('lease_until', $claim->createNamedParameter($now + self::LEASE_PURGE, IQueryBuilder::PARAM_INT))
				->set('updated_at', $claim->createNamedParameter($now, IQueryBuilder::PARAM_INT))
				->where($claim->expr()->eq('id', $claim->createNamedParameter($candidate->getId(), IQueryBuilder::PARAM_INT)))
				->andWhere($claim->expr()->eq('task', $claim->createNamedParameter(Task::Purge->value)))
				->andWhere($claim->expr()->lte('lease_until', $claim->createNamedParameter($now, IQueryBuilder::PARAM_INT)));
			if ($claim->executeStatement() !== 1) {
				continue;
			}
			$won = $this->readBack($candidate->getId(), $token);
			if ($won !== null) {
				return ['job' => $won, 'token' => $token, 'lease' => self::LEASE_PURGE];
			}
		}
		return null;
	}

	/**
	 * The one conditional UPDATE that decides "one at a time".
	 */
	private function takeSlot(int $now, string $token): bool {
		$qb = $this->db->getQueryBuilder();
		$qb->update('pii_slot')
			->set('job_id', $qb->createNamedParameter(null, IQueryBuilder::PARAM_NULL))
			->set('claim_token', $qb->createNamedParameter($token))
			->set('lease_until', $qb->createNamedParameter($now + self::LEASE_APPLY, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter(self::SLOT_ID, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->lte('lease_until', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT)));
		return $qb->executeStatement() === 1;
	}

	private function freeSlot(string $token): void {
		$qb = $this->db->getQueryBuilder();
		$qb->update(self::SLOT_TABLE)
			->set('job_id', $qb->createNamedParameter(null, IQueryBuilder::PARAM_NULL))
			->set('claim_token', $qb->createNamedParameter(null, IQueryBuilder::PARAM_NULL))
			->set('lease_until', $qb->createNamedParameter(0, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter(self::SLOT_ID, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('claim_token', $qb->createNamedParameter($token)));
		$qb->executeStatement();
	}

	/**
	 * apply (approved) before analyze (queued), then expired leases of
	 * running jobs; first in id order within each group.
	 */
	private function nextCandidate(int $now): ?Job {
		$groups = [
			[[Task::Apply->value], [Status::Approved->value]],
			[[Task::Analyze->value], [Status::Queued->value]],
			[[Task::Analyze->value, Task::Apply->value], [Status::Analyzing->value, Status::Applying->value]],
		];
		foreach ($groups as [$tasks, $states]) {
			$qb = $this->db->getQueryBuilder();
			$qb->select('*')
				->from(self::TABLE_NAME)
				->where($qb->expr()->in('task', $qb->createNamedParameter($tasks, IQueryBuilder::PARAM_STR_ARRAY)))
				->andWhere($qb->expr()->in('status', $qb->createNamedParameter($states, IQueryBuilder::PARAM_STR_ARRAY)))
				->andWhere($qb->expr()->lte('lease_until', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT)))
				->orderBy('id', 'ASC')
				->setMaxResults(1);
			$jobs = $this->findEntities($qb);
			if ($jobs !== []) {
				return $jobs[0];
			}
		}
		return null;
	}

	/**
	 * @return array{job: Job, token: string, lease: int}|null
	 */
	private function claimJob(Job $candidate, int $now, string $token): ?array {
		$task = $candidate->getTaskEnum();
		$running = $task === Task::Apply ? Status::Applying : Status::Analyzing;
		$lease = self::leaseFor($task);

		$qb = $this->db->getQueryBuilder();
		$qb->update(self::TABLE_NAME)
			->set('claim_token', $qb->createNamedParameter($token))
			->set('lease_until', $qb->createNamedParameter($now + $lease, IQueryBuilder::PARAM_INT))
			->set('attempts', $qb->createFunction('attempts + 1'))
			->set('status', $qb->createNamedParameter($running->value))
			->set('stage', $qb->createNamedParameter(Stage::Waiting->value))
			->set('updated_at', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($candidate->getId(), IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('status', $qb->createNamedParameter($candidate->getStatus())))
			->andWhere($qb->expr()->lte('lease_until', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT)));
		if ($qb->executeStatement() !== 1) {
			return null;
		}

		$won = $this->readBack($candidate->getId(), $token);
		if ($won === null) {
			return null;
		}

		$slot = $this->db->getQueryBuilder();
		$slot->update(self::SLOT_TABLE)
			->set('job_id', $slot->createNamedParameter($won->getId(), IQueryBuilder::PARAM_INT))
			->set('lease_until', $slot->createNamedParameter($now + $lease, IQueryBuilder::PARAM_INT))
			->where($slot->expr()->eq('id', $slot->createNamedParameter(self::SLOT_ID, IQueryBuilder::PARAM_INT)))
			->andWhere($slot->expr()->eq('claim_token', $slot->createNamedParameter($token)));
		if ($slot->executeStatement() !== 1) {
			// The job ended after we read it back, and the slot is free again.
			return null;
		}

		return ['job' => $won, 'token' => $token, 'lease' => $lease];
	}

	/**
	 * Three hand-outs without an ack: the job fails as repeatedly_stuck and
	 * goes to purge. The conditions repeat the candidate state, so a job a
	 * parallel caller just claimed is left alone.
	 */
	private function giveUp(Job $candidate, int $now): void {
		$qb = $this->db->getQueryBuilder();
		$qb->update(self::TABLE_NAME)
			->set('status', $qb->createNamedParameter(Status::Failed->value))
			->set('reason', $qb->createNamedParameter(Reason::RepeatedlyStuck->value))
			->set('task', $qb->createNamedParameter(Task::Purge->value))
			->set('claim_token', $qb->createNamedParameter(null, IQueryBuilder::PARAM_NULL))
			->set('lease_until', $qb->createNamedParameter(0, IQueryBuilder::PARAM_INT))
			->set('updated_at', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT))
			->where($qb->expr()->eq('id', $qb->createNamedParameter($candidate->getId(), IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('status', $qb->createNamedParameter($candidate->getStatus())))
			->andWhere($qb->expr()->lte('lease_until', $qb->createNamedParameter($now, IQueryBuilder::PARAM_INT)));
		$qb->executeStatement();
	}

	private function readBack(int $id, string $token): ?Job {
		$qb = $this->db->getQueryBuilder();
		$qb->select('*')
			->from(self::TABLE_NAME)
			->where($qb->expr()->eq('id', $qb->createNamedParameter($id, IQueryBuilder::PARAM_INT)))
			->andWhere($qb->expr()->eq('claim_token', $qb->createNamedParameter($token)));
		$jobs = $this->findEntities($qb);
		return $jobs[0] ?? null;
	}

	private static function leaseFor(?Task $task): int {
		return match ($task) {
			Task::Apply => self::LEASE_APPLY,
			Task::Purge => self::LEASE_PURGE,
			default => self::LEASE_ANALYZE,
		};
	}

	/** 128 random bits as hex: the claim token of job row and slot. */
	private static function newToken(): string {
		return bin2hex(random_bytes(16));
	}

	private function countFrom(IQueryBuilder $qb): int {
		$result = $qb->executeQuery();
		$count = $result->fetchOne();
		$result->closeCursor();
		return is_numeric($count) ? (int)$count : 0;
	}
}
