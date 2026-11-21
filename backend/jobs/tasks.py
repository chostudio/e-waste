"""Celery tasks: one chain per automatic segment (orchestrator spec input, requirement 1), and the two
housekeeping tasks that Celery beat runs (settings.CELERY_BEAT_SCHEDULE)."""

from celery import chain, shared_task

from . import housekeeping, pipeline


@shared_task
def run_stage(job_id: str, stage_name: str) -> None:
    pipeline.run_stage(job_id, stage_name)


@shared_task
def finish_segment(job_id: str, segment: int) -> None:
    pipeline.finish_segment(job_id, segment)


def start_segment(job_id: str, segment: int) -> None:
    """Queue the stages of `segment` as one chain, each on its stage's queue."""
    names, _ = pipeline.SEGMENTS[segment]
    steps = [run_stage.si(job_id, name).set(queue=pipeline.STAGES[name].queue) for name in names]
    chain(*steps, finish_segment.si(job_id, segment)).apply_async()


@shared_task
def sweep_expired() -> dict[str, int]:
    """Hourly: raw videos past 24 hours, demo jobs past 24 hours, objects of deleted jobs (requirement 9)."""
    return housekeeping.sweep_expired()


@shared_task
def fail_stuck_jobs() -> list[str]:
    """Every minute: end jobs that stopped moving in a running state."""
    return housekeeping.fail_stuck_jobs()
