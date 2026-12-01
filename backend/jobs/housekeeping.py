"""Deleting a job with its stored objects, the expiry sweep and the stuck-job watchdog.

Orchestrator spec input, requirements 7 and 9, and two safeguards from the code review of 2026-11-20: demo
jobs are deleted after 24 hours, and a job that stops moving in a running state ends as `failed`.
"""

import logging
from datetime import datetime, timedelta
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import storage
from .models import RUNNING_STATES, Job, State

logger = logging.getLogger(__name__)

# The raw video lives this long after its upload (the consent screen promises it), and so does a demo job.
KEEP_FOR = timedelta(hours=24)


def delete_job(job: Job) -> None:
    """Remove every object under the job's prefix, then the job and its artifacts (requirement 7).

    Objects go first: when storage fails, the job is still there and the delete can be tried again.
    """
    storage.delete_prefix(storage.job_prefix(job.id))
    job.delete()


def sweep_expired(now: datetime | None = None) -> dict[str, int]:
    """Delete raw videos past their `delete_after`, demo jobs older than 24 hours, and orphaned objects.

    A storage error on one job is logged and that job is tried again at the next sweep; it does not stop the
    other jobs or the other passes.
    """
    now = now or timezone.now()
    videos = 0
    for job_id in Job.objects.filter(delete_after__lte=now).values_list("id", flat=True):
        try:
            storage.delete(storage.video_key(job_id))
        except storage.ERRORS:
            logger.exception("sweep: could not delete the video of job %s", job_id)
            continue
        Job.objects.filter(pk=job_id).update(delete_after=None)
        videos += 1
    demo_jobs = 0
    for job in Job.objects.filter(replay=True, created_at__lte=now - KEEP_FOR):
        try:
            delete_job(job)
        except storage.ERRORS:
            logger.exception("sweep: could not delete demo job %s", job.id)
            continue
        demo_jobs += 1
    orphans = delete_orphans()
    counts = {"videos": videos, "demo_jobs": demo_jobs, "orphans": orphans}
    logger.info("sweep: %s", counts)
    return counts


def delete_orphans() -> int:
    """Delete the objects of every job id that has no job row, such as a stage's late writes to a deleted job.

    The listing comes before the database read: a job row always exists before its first object, so a job
    created in between cannot be taken for an orphan. Returns how many orphaned jobs were cleared.
    """
    listed: dict[UUID, str] = {}
    try:
        names = storage.job_ids()
    except storage.ERRORS:
        logger.exception("sweep: could not list the stored jobs")
        return 0
    for name in names:
        try:
            listed[UUID(name)] = name
        except ValueError:
            continue  # not a prefix this code wrote
    known = set(Job.objects.filter(pk__in=listed).values_list("id", flat=True))
    cleared = 0
    for job_id in sorted(set(listed) - known):
        try:
            storage.delete_prefix(storage.job_prefix(listed[job_id]))
        except storage.ERRORS:
            logger.exception("sweep: could not delete the objects of the missing job %s", job_id)
            continue
        cleared += 1
    return cleared


def stuck_error(status: str, minutes: int) -> str:
    if status == State.UPLOADED:
        return f"The video upload did not finish within {minutes} minutes. Record the device again."
    return f"The job stopped: no progress for {minutes} minutes while {status}. Try again."


def _started(job: Job) -> datetime | None:
    """When the oldest running stage began, or None when no stage is running (the job waits in a queue)."""
    stamps = []
    for entry in job.stages.values():
        if entry.get("status") != "running":
            continue
        try:
            stamps.append(datetime.fromisoformat(entry["started_at"]))
        except (KeyError, TypeError, ValueError):
            stamps.append(job.updated_at)  # no usable start: the last save is all there is to go by
    return min(stamps, default=None)


def stuck_minutes(job: Job, now: datetime) -> int | None:
    """The limit `job` has passed, in minutes, or None while it is within its limit.

    A running stage has STUCK_JOB_MINUTES from its own start. A job that waits in a queue has made no
    progress, but nothing is wrong with it yet: it has QUEUED_JOB_MINUTES from its last update. An upload
    that never finished (`uploaded`) is not queued behind a worker, so it keeps the shorter limit.
    """
    started = _started(job)
    if started is not None or job.status == State.UPLOADED:
        minutes, since = settings.STUCK_JOB_MINUTES, started or job.updated_at
    else:
        minutes, since = settings.QUEUED_JOB_MINUTES, job.updated_at
    return minutes if since < now - timedelta(minutes=minutes) else None


def fail_stuck_jobs(now: datetime | None = None) -> list[str]:
    """Move every job that has passed its limit in a running state to `failed`; return their ids.

    A stage that is still running for such a job cannot bring it back: Job refuses a save over a state that
    changed under it (ConcurrentTransitionMixin), and the next stage of the chain sees `failed` and stops.
    """
    now = now or timezone.now()
    running = Job.objects.filter(status__in=RUNNING_STATES)
    failed = []
    for job_id in running.values_list("id", flat=True):
        with transaction.atomic():
            # Locked and checked again: the job may have moved since the list was read.
            job = running.select_for_update().filter(pk=job_id).first()
            minutes = stuck_minutes(job, now) if job else None
            if job is None or minutes is None:
                continue
            for name, entry in job.stages.items():
                if entry.get("status") == "running":
                    job.mark_stage(name, "failed")
            job.to_failed(error=stuck_error(job.status, minutes))
            job.save()
        logger.warning("job %s: no progress for %s minutes, moved to failed", job_id, minutes)
        failed.append(str(job_id))
    return failed
