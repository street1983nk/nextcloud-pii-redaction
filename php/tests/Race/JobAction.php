<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Tests\Race;

use OCA\PiiRedaction\Db\Job;
use OCA\PiiRedaction\Model\Reason;
use OCA\PiiRedaction\Model\Subject;
use OCA\PiiRedaction\Service\JobService;
use OCA\PiiRedaction\Service\NotificationSender;

/** What one of the two processes of NotificationRaceTest does with the job. */
enum JobAction: string {
	case Review = 'review';
	case Stale = 'stale';
	case Cancel = 'cancel';
	case NotifyFailed = 'notify_failed';

	public function on(Job $job, JobService $service, NotificationSender $sender): void {
		match ($this) {
			self::Review => $service->toReview($job, 3, 992, 1403),
			self::Stale => $service->toStale($job),
			self::Cancel => $service->toCancelled($job, Reason::OriginalDeleted),
			self::NotifyFailed => $sender->notify($job, Subject::JobFailed),
		};
	}
}
