"""manage.py record_stage: the only way to record a stage, and its refusals (llm-replay 6 and 11)."""

import pytest
from django.core.management import CommandError, call_command

from agents import llm
from jobs.management.commands import record_stage
from jobs.models import Job, State

pytestmark = pytest.mark.django_db


@pytest.fixture
def job() -> Job:
    return Job.objects.create(status=State.DETECTING)


@pytest.fixture
def seen(monkeypatch) -> list[bool]:
    """What run_stage saw: whether recording was on while it ran."""
    calls: list[bool] = []
    monkeypatch.setattr(
        record_stage, "run_stage", lambda job_id, stage: calls.append(llm.recording_enabled())
    )
    return calls


def arm(settings, *, record: bool = True, provider: str = "anthropic") -> None:
    settings.LLM_RECORD, settings.LLM_PROVIDER = record, provider


def test_the_stage_runs_inside_the_recording_context__llm_replay_6(settings, job, seen):
    arm(settings)
    call_command("record_stage", str(job.pk), "detector")
    assert seen == [True]
    assert not llm.recording_enabled()


def test_it_refuses_a_replay_job__llm_replay_11(settings, seen):
    arm(settings)
    replay = Job.objects.create(status=State.DETECTING, replay=True)
    with pytest.raises(CommandError, match="replay job"):
        call_command("record_stage", str(replay.pk), "detector")
    assert seen == []


def test_it_refuses_without_LLM_RECORD__llm_replay_6(settings, job, seen):
    arm(settings, record=False)
    with pytest.raises(CommandError, match="LLM_RECORD=1"):
        call_command("record_stage", str(job.pk), "detector")
    assert seen == []


@pytest.mark.parametrize("provider", ["replay", "nonsense"])
def test_it_refuses_without_a_live_provider__llm_replay_6(settings, job, seen, provider):
    arm(settings, provider=provider)
    with pytest.raises(CommandError, match="live provider"):
        call_command("record_stage", str(job.pk), "detector")
    assert seen == []


def test_it_refuses_a_missing_job_and_a_stage_without_a_model(settings, job, seen):
    arm(settings)
    with pytest.raises(CommandError, match="no job"):
        call_command("record_stage", "not-an-id", "detector")
    with pytest.raises(CommandError, match="not a stage that calls a model"):
        call_command("record_stage", str(job.pk), "media")
    assert seen == []


def test_run_stage_on_its_own_never_records__llm_replay_6_11(settings, job, monkeypatch):
    """The pipeline task path: a job in the app runs the stage without the recording context."""
    from jobs import pipeline

    arm(settings)
    flags: list[bool] = []
    monkeypatch.setattr(
        pipeline,
        "runner_for",
        lambda stage: lambda job, inputs: [flags.append(llm.recording_enabled()), {}][1],
    )
    pipeline.run_stage(str(job.pk), "detector")
    assert flags == [False]
