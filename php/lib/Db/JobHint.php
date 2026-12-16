<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Db;

use OCA\PiiRedaction\Model\HintType;
use OCP\AppFramework\Db\Entity;

/**
 * One row of pii_job_hints: a word from HintType and numbers, never a text of
 * the document (plan 03-08, D-03-01).
 *
 * @method int getJobId()
 * @method void setJobId(int $jobId)
 * @method string getHintType()
 * @method void setHintType(string $hintType)
 * @method ?int getPage()
 * @method void setPage(?int $page)
 * @method ?int getX0()
 * @method void setX0(?int $x0)
 * @method ?int getY0()
 * @method void setY0(?int $y0)
 * @method ?int getX1()
 * @method void setX1(?int $x1)
 * @method ?int getY1()
 * @method void setY1(?int $y1)
 * @method int getHits()
 * @method void setHits(int $hits)
 * @method int getCreatedAt()
 * @method void setCreatedAt(int $createdAt)
 */
final class JobHint extends Entity {
	protected int $jobId = 0;
	protected string $hintType = '';
	protected ?int $page = null;
	protected ?int $x0 = null;
	protected ?int $y0 = null;
	protected ?int $x1 = null;
	protected ?int $y1 = null;
	protected int $hits = 0;
	protected int $createdAt = 0;

	public function __construct() {
		$this->addType('jobId', 'integer');
		$this->addType('page', 'integer');
		$this->addType('x0', 'integer');
		$this->addType('y0', 'integer');
		$this->addType('x1', 'integer');
		$this->addType('y1', 'integer');
		$this->addType('hits', 'integer');
		$this->addType('createdAt', 'integer');
	}

	/**
	 * A row from one hint QueueController::ackReview has already checked:
	 * type is a HintType word, page null or a page number, rect null or four
	 * whole numbers, count a whole number. The type is checked here once
	 * more, so no other word can reach the column even through another
	 * caller.
	 *
	 * @param array{type: string, page: ?int, rect: ?list<int>, count: int} $hint
	 */
	public static function fromChecked(int $jobId, array $hint, int $now): self {
		$type = HintType::tryFrom($hint['type']);
		if ($type === null) {
			throw new \InvalidArgumentException('hint type outside the closed list');
		}
		$rect = $hint['rect'];
		if ($rect !== null && count($rect) !== 4) {
			throw new \InvalidArgumentException('hint rectangle is not four numbers');
		}
		$row = new self();
		$row->setJobId($jobId);
		$row->setHintType($type->value);
		$row->setPage($hint['page']);
		$row->setX0($rect === null ? null : $rect[0]);
		$row->setY0($rect === null ? null : $rect[1]);
		$row->setX1($rect === null ? null : $rect[2]);
		$row->setY1($rect === null ? null : $rect[3]);
		$row->setHits($hint['count']);
		$row->setCreatedAt($now);
		return $row;
	}

	/**
	 * The row in the form of the ack (Hint.to_answer() of the container).
	 *
	 * @return array{type: string, page: ?int, rect: ?list<int>, count: int}
	 */
	public function toAnswer(): array {
		$x0 = $this->getX0();
		$y0 = $this->getY0();
		$x1 = $this->getX1();
		$y1 = $this->getY1();
		$rect = ($x0 === null || $y0 === null || $x1 === null || $y1 === null) ? null : [$x0, $y0, $x1, $y1];
		return [
			'type' => $this->getHintType(),
			'page' => $this->getPage(),
			'rect' => $rect,
			'count' => $this->getHits(),
		];
	}
}
