"""The expiry sweep and the stuck-job watchdog (orchestrator spec input 7 and 9; the review of 2026-11-20)."""

from datetime import timedelta

import pytest
from botocore.exceptions import EndpointConnectionError
from celery.exceptions import SoftTimeLimitExceeded
from celery.schedules import crontab
from django.utils import timezone

from config.celery import app
from jobs import demo, housekeeping, pipeline, storage, tasks
from jobs.models import Job, Kind, State
from jobs.tests.s3 import keys_under

pytestmark = pytest.mark.django_db

HOUR = timedelta(hours=1)
MINUTE = timedelta(minutes=1)


def stored(job: Job, *names: str) -> list[str]:
    """Put an object at each name under the job's prefix ("video" is the raw video's key)."""
    keys = [storage.job_prefix(job.id) + name for name in names]
    for key in keys:
        storage.put(key, b"bytes", "application/octet-stream")
    return keys


def aged(job: Job, **fields) -> Job:
    """Set timestamps in the past; QuerySet.update leaves auto_now alone."""
    Job.objects.filter(pk=job.pk).update(**fields)
    job.refresh_from_db()
    return job


# The sweep


def test_a_raw_video_past_its_24_hours_is_deleted_and_the_rest_kept__orchestrator_9():
    now = timezone.now()
    due = Job.objects.create(status=State.FAILED, delete_after=now - HOUR)
    video, frame = stored(due, "video", "media/frame_000.jpg")
    assert video == storage.video_key(due.id)
    later = Job.objects.create(status=State.FAILED, delete_after=now + HOUR)
    (later_video,) = stored(later, "video")

    assert housekeeping.sweep_expired(now)["videos"] == 1

    assert keys_under(storage.job_prefix(due.id)) == [frame]
    assert keys_under(storage.job_prefix(later.id)) == [later_video]
    due.refresh_from_db()
    assert due.delete_after is None


def test_demo_jobs_older_than_24_hours_are_deleted_with_their_objects__review_demo_cleanup():
    now = timezone.now()
    old_demo = aged(Job.objects.create(replay=True, status=State.READY), created_at=now - 25 * HOUR)
    stored(old_demo, "media/media_index.json")
    young_demo = aged(Job.objects.create(replay=True, status=State.READY), created_at=now - 23 * HOUR)
    old_own = aged(Job.objects.create(status=State.READY), created_at=now - 25 * HOUR)

    assert housekeeping.sweep_expired(now)["demo_jobs"] == 1

    assert set(Job.objects.values_list("id", flat=True)) == {young_demo.id, old_own.id}
    assert keys_under(storage.job_prefix(old_demo.id)) == []


def test_objects_of_a_job_that_no_longer_exists_are_deleted__orchestrator_7():
    kept = Job.objects.create(status=State.READY)
    (kept_key,) = stored(kept, "media/frame_000.jpg")
    gone = Job.objects.create(status=State.READY)
    stored(gone, "media/frame_000.jpg", "media/media_index.json")
    Job.objects.filter(pk=gone.pk).delete()  # as a stage's late write after DELETE would leave it
    storage.put("jobs/not-a-job-id/file", b"bytes", "text/plain")

    assert housekeeping.sweep_expired()["orphans"] == 1

    assert keys_under(storage.job_prefix(gone.id)) == []
    assert keys_under(storage.job_prefix(kept.id)) == [kept_key]
    assert keys_under("jobs/not-a-job-id/") == ["jobs/not-a-job-id/file"]


# The watchdog


def test_a_job_that_stopped_moving_in_a_running_state_ends_as_failed__review_watchdog(settings):
    settings.STUCK_JOB_MINUTES = 15
    now = timezone.now()
    stuck = Job.objects.create(status=State.DETECTING, stages={"detector": {"status": "running"}})
    stuck = aged(stuck, updated_at=now - timedelta(minutes=16))
    moving = aged(Job.objects.create(status=State.DETECTING), updated_at=now - timedelta(minutes=14))
    waiting = [
        aged(Job.objects.create(status=state, template_category="hdd_35"), updated_at=now - 10 * HOUR)
        for state in (State.AWAITING_PRODUCT_CONFIRM, State.AWAITING_BUILD_CHOICE, State.READY, State.FAILED)
    ]

    assert housekeeping.fail_stuck_jobs(now) == [str(stuck.id)]

    stuck.refresh_from_db()
    assert (stuck.status, stuck.error) == (
        State.FAILED,
        "The job stopped: no progress for 15 minutes while detecting. Try again.",
    )
    assert stuck.stages["detector"]["status"] == "failed"
    assert Job.objects.get(pk=moving.pk).status == State.DETECTING
    assert [Job.objects.get(pk=job.pk).status for job in waiting] == [job.status for job in waiting]


def test_an_upload_that_never_finished_ends_as_failed__review_watchdog(settings):
    settings.STUCK_JOB_MINUTES = 15
    job = aged(Job.objects.create(), updated_at=timezone.now() - timedelta(minutes=20))
    housekeeping.fail_stuck_jobs()
    job.refresh_from_db()
    assert (job.status, job.error) == (
        State.FAILED,
        "The video upload did not finish within 15 minutes. Record the device again.",
    )


# transaction=True: the refused save must leave the connection usable, as it does outside a test.
@pytest.mark.django_db(transaction=True)
def test_a_stage_that_finishes_after_the_watchdog_cannot_revive_the_job__review_watchdog(monkeypatch):
    def slow_detector(job: Job, inputs: dict) -> dict:
        # The worker took so long that the watchdog ran in the meantime.
        assert housekeeping.fail_stuck_jobs(timezone.now() + HOUR) == [str(job.id)]
        return {Kind.DETECTION_RESULT: demo.recorded_output(Kind.DETECTION_RESULT)}

    real = pipeline.runner_for
    monkeypatch.setattr(
        pipeline, "runner_for", lambda stage: slow_detector if stage.name == "detector" else real(stage)
    )
    job = Job.objects.create(replay=True)
    tasks.start_segment(str(job.id), 1)
    job.refresh_from_db()
    assert job.status == State.FAILED
    assert job.error.startswith("The job stopped: no progress")
    assert job.stages["detector"]["status"] == "failed"
    assert "researcher" not in job.stages


def test_beat_runs_the_sweep_and_the_watchdog__orchestrator_9():
    schedule = app.conf.beat_schedule
    assert {entry["task"] for entry in schedule.values()} == {
        tasks.sweep_expired.name,
        tasks.fail_stuck_jobs.name,
    }
    assert all(entry["task"] in app.tasks for entry in schedule.values())
    # Once an hour at a fixed minute, so a raw video is gone within 25 hours of its upload. A crontab entry
    # fires even when the worker restarts more often than hourly; an interval kept in /tmp would not.
    sweep = next(entry for entry in schedule.values() if entry["task"] == tasks.sweep_expired.name)
    assert isinstance(sweep["schedule"], crontab)
    assert len(sweep["schedule"].minute) == 1 and len(sweep["schedule"].hour) == 24
    watchdog = next(entry for entry in schedule.values() if entry["task"] == tasks.fail_stuck_jobs.name)
    assert watchdog["schedule"] == 60.0


def test_the_housekeeping_tasks_have_a_queue_of_their_own__review_queues():
    for task in (tasks.sweep_expired, tasks.fail_stuck_jobs):
        assert app.amqp.router.route({}, task.name)["queue"].name == "housekeeping"
    assert app.amqp.router.route({}, tasks.run_stage.name)["queue"].name == "default"


def test_no_task_may_run_as_long_as_the_watchdog_waits__review_queues(settings):
    limit = app.conf.task_time_limit
    assert 0 < limit < settings.STUCK_JOB_MINUTES * 60
    assert 0 < app.conf.task_soft_time_limit < limit
    assert app.conf.worker_prefetch_multiplier == 1


def test_a_stage_that_hits_the_soft_time_limit_fails_the_job_with_a_reason__review_queues(monkeypatch):
    def too_slow(job: Job, inputs: dict) -> dict:
        raise SoftTimeLimitExceeded()

    real = pipeline.runner_for
    monkeypatch.setattr(
        pipeline, "runner_for", lambda stage: too_slow if stage.name == "detector" else real(stage)
    )
    job = Job.objects.create(replay=True)
    pipeline.run_stage(str(job.id), "media")
    job.refresh_from_db()
    pipeline.run_stage(str(job.id), "detector")
    job.refresh_from_db()
    assert (job.status, job.error) == (State.FAILED, "The stage ran out of time. Try again.")


# The watchdog measures a running stage from its own start, and a queued job by the longer limit


def test_a_running_stage_is_stuck_by_its_own_start_not_by_the_last_save__review_watchdog(settings):
    settings.STUCK_JOB_MINUTES, settings.QUEUED_JOB_MINUTES = 15, 60
    now = timezone.now()
    started = (now - timedelta(minutes=20)).isoformat()
    stages = {"detector": {"status": "running", "started_at": started}}
    job = Job.objects.create(status=State.DETECTING, stages=stages)
    aged(job, updated_at=now - timedelta(minutes=1))  # something saved the job a minute ago
    assert housekeeping.fail_stuck_jobs(now) == [str(job.id)]


def test_a_queued_job_is_given_the_longer_limit__review_watchdog(settings):
    settings.STUCK_JOB_MINUTES, settings.QUEUED_JOB_MINUTES = 15, 60
    now = timezone.now()
    done = {"media": {"status": "done"}}
    waiting = aged(Job.objects.create(status=State.DETECTING, stages=done), updated_at=now - 40 * MINUTE)
    forgotten = aged(Job.objects.create(status=State.DETECTING, stages=done), updated_at=now - 61 * MINUTE)
    assert housekeeping.fail_stuck_jobs(now) == [str(forgotten.id)]
    assert Job.objects.get(pk=waiting.pk).status == State.DETECTING
    forgotten.refresh_from_db()
    assert forgotten.error == "The job stopped: no progress for 60 minutes while detecting. Try again."


# One storage error does not stop the sweep


def test_a_storage_error_on_one_job_does_not_stop_the_other_passes__review_sweep(monkeypatch):
    now = timezone.now()
    first = Job.objects.create(status=State.FAILED, delete_after=now - HOUR)
    second = Job.objects.create(status=State.FAILED, delete_after=now - HOUR)
    (second_video,) = stored(second, "video")
    old_demo = aged(Job.objects.create(replay=True, status=State.READY), created_at=now - 25 * HOUR)
    (demo_key,) = stored(old_demo, "media/media_index.json")
    gone = Job.objects.create(status=State.READY)
    (orphan_key,) = stored(gone, "media/frame_000.jpg")
    Job.objects.filter(pk=gone.pk).delete()

    real_delete, real_delete_prefix = storage.delete, storage.delete_prefix

    def flaky_delete(key: str) -> None:
        if key == storage.video_key(first.id):
            raise EndpointConnectionError(endpoint_url="http://s3.invalid")
        real_delete(key)

    def flaky_prefix(prefix: str) -> int:
        if prefix == storage.job_prefix(old_demo.id):
            raise EndpointConnectionError(endpoint_url="http://s3.invalid")
        return real_delete_prefix(prefix)

    monkeypatch.setattr(storage, "delete", flaky_delete)
    monkeypatch.setattr(storage, "delete_prefix", flaky_prefix)

    assert housekeeping.sweep_expired(now) == {"videos": 1, "demo_jobs": 0, "orphans": 1}

    assert keys_under(storage.job_prefix(second.id)) == []  # its video went, though the first failed
    assert second_video not in keys_under(storage.job_prefix(second.id))
    assert Job.objects.get(pk=first.pk).delete_after is not None  # tried again next time
    assert keys_under(storage.job_prefix(old_demo.id)) == [demo_key]
    assert keys_under(storage.job_prefix(gone.id)) == []
    assert orphan_key not in keys_under(storage.job_prefix(gone.id))


def test_a_storage_error_while_listing_the_stored_jobs_is_logged_not_raised__review_sweep(monkeypatch):
    def unreachable() -> list[str]:
        raise EndpointConnectionError(endpoint_url="http://s3.invalid")

    monkeypatch.setattr(storage, "job_ids", unreachable)
    assert housekeeping.sweep_expired()["orphans"] == 0
