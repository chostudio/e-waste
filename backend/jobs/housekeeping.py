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
    """Delete raw videos past their `delete_after`, demo jobs older than 24 hours, and orphaned objects."""
    now = now or timezone.now()
    videos = 0
    for job_id in Job.objects.filter(delete_after__lte=now).values_list("id", flat=True):
        storage.delete(storage.video_key(job_id))
        Job.objects.filter(pk=job_id).update(delete_after=None)
        videos += 1
    demo_jobs = 0
    for job in Job.objects.filter(replay=True, created_at__lte=now - KEEP_FOR):
        delete_job(job)
        demo_jobs += 1
    orphans = delete_orphans()
    counts = {"videos": videos, "demo_jobs": demo_jobs, "orphans": orphans}
    logger.info("sweep: %s", counts)
    return counts


def delete_orphans() -> int:
    """Delete the objects of every job id that has no job row, such as a stage's late writes to a deleted job.

    The listing comes before the database read: a job row always exists before its first object, so a job
    created in between cannot be taken for an orphan.
    """
    listed: dict[UUID, str] = {}
    for name in storage.job_ids():
        try:
            listed[UUID(name)] = name
        except ValueError:
            continue  # not a prefix this code wrote
    known = set(Job.objects.filter(pk__in=listed).values_list("id", flat=True))
    for job_id in sorted(set(listed) - known):
        storage.delete_prefix(storage.job_prefix(listed[job_id]))
    return len(set(listed) - known)


def stuck_error(status: str, minutes: int) -> str:
    if status == State.UPLOADED:
        return f"The video upload did not finish within {minutes} minutes. Record the device again."
    return f"The job stopped: no progress for {minutes} minutes while {status}. Try again."


def fail_stuck_jobs(now: datetime | None = None) -> list[str]:
    """Move every job that has sat in a running state for STUCK_JOB_MINUTES to `failed`; return their ids.

    A stage that is still running for such a job cannot bring it back: Job refuses a save over a state that
    changed under it (ConcurrentTransitionMixin), and the next stage of the chain sees `failed` and stops.
    """
    minutes = settings.STUCK_JOB_MINUTES
    cutoff = (now or timezone.now()) - timedelta(minutes=minutes)
    stuck = Job.objects.filter(status__in=RUNNING_STATES, updated_at__lt=cutoff)
    failed = []
    for job_id in stuck.values_list("id", flat=True):
        with transaction.atomic():
            # Locked and checked again: the job may have moved since the list was read.
            job = stuck.select_for_update().filter(pk=job_id).first()
            if job is None:
                continue
            for name, entry in job.stages.items():
                if entry.get("status") == "running":
                    job.mark_stage(name, "failed")
            job.to_failed(error=stuck_error(job.status, minutes))
            job.save()
        logger.warning("job %s: no progress for %s minutes, moved to failed", job_id, minutes)
        failed.append(str(job_id))
    return failed
