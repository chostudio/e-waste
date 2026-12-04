"""Models, the state machine and the stage runner (orchestrator spec input; SLICE.md, S1)."""

import json

import pytest
from django.conf import settings
from django_fsm import FSMFieldMixin, TransitionNotAllowed
from hypothesis import HealthCheck, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from jobs import demo, pipeline, tasks
from jobs.models import PAUSE_STATES, RUNNING_STATES, TERMINAL_STATES, Artifact, Job, Kind, State
from jobs.validation import ContractError

pytestmark = pytest.mark.django_db

# The demo records no typed answer: it takes only its recorded inputs, and /identify is not one of them.
DEMO_KINDS = sorted(set(Kind.values) - {Kind.DISPOSAL_HANDOFF, Kind.USER_IDENTIFICATION})
SWOLLEN = settings.DATA_ROOT / "schemas" / "examples" / "swollen_power_bank"


def stored(job: Job, kind: str) -> Artifact:
    artifact = job.latest(kind)
    assert artifact is not None, f"the job has no {kind} artifact"
    return artifact


def swollen(kind: str) -> dict:
    return json.loads((SWOLLEN / f"{kind}.json").read_text())


def replace_runner(monkeypatch, stage_name: str, outputs: dict) -> None:
    """Make one stage return `outputs`; every other stage keeps its stand-in."""
    real = pipeline.runner_for

    def runner_for(stage: pipeline.Stage):
        return (lambda job, inputs: outputs) if stage.name == stage_name else real(stage)

    monkeypatch.setattr(pipeline, "runner_for", runner_for)


def paused_demo_job() -> Job:
    """A demo job at the product-confirm pause, the way segment 1 leaves it."""
    job = Job.objects.create(replay=True)
    tasks.start_segment(str(job.id), 1)
    job.refresh_from_db()
    assert job.status == State.AWAITING_PRODUCT_CONFIRM
    return job


def confirm(job: Job) -> None:
    """What POST /confirm does to the job, without the HTTP layer."""
    job.template_category = "hdd_35"
    job.add_artifact(Kind.USER_INVENTORY, demo.recorded_output(Kind.USER_INVENTORY))
    job.to_tearing_down()
    job.save()
    tasks.start_segment(str(job.id), 2)
    job.refresh_from_db()


# Artifacts


@hypothesis_settings(
    max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(kinds=st.lists(st.sampled_from(DEMO_KINDS), min_size=1, max_size=12))
def test_versions_of_one_kind_count_up_from_one__orchestrator_models(kinds):
    job = Job.objects.create()
    for kind in kinds:
        job.add_artifact(kind, demo.recorded_output(kind))
    for kind in set(kinds):
        versions = job.artifacts.filter(kind=kind).order_by("id").values_list("version", flat=True)
        assert list(versions) == list(range(1, kinds.count(kind) + 1))
        assert stored(job, kind).version == kinds.count(kind)


def test_an_artifact_cannot_be_changed_after_it_is_stored__orchestrator_models():
    job = Job.objects.create()
    artifact = job.add_artifact(Kind.USER_INVENTORY, {"extras": [], "tools": [], "constraints": []})
    artifact.payload = {"extras": [], "tools": ["hammer"], "constraints": []}
    with pytest.raises(TypeError, match="append-only"):
        artifact.save()
    assert stored(job, Kind.USER_INVENTORY).payload["tools"] == []


def test_a_payload_that_breaks_its_schema_is_not_stored__orchestrator_2():
    job = Job.objects.create()
    with pytest.raises(ContractError, match="user_inventory does not match its schema"):
        job.add_artifact(Kind.USER_INVENTORY, {"extras": "a drawer full"})
    assert not Artifact.objects.exists()


# The state machine


def transitions() -> set[tuple[str, str]]:
    field = Job._meta.get_field("status")
    assert isinstance(field, FSMFieldMixin)
    return {(str(t.source), str(t.target)) for t in field.get_all_transitions(Job)}


def test_every_run_of_automatic_transitions_ends_in_a_pause_or_a_final_state__orchestrator_states():
    """No cycle among the running states, and none of them is a dead end."""
    edges = transitions()
    resting = PAUSE_STATES | TERMINAL_STATES
    longest_walk = len(RUNNING_STATES)
    for start in RUNNING_STATES:
        frontier = {start}
        for _ in range(longest_walk):
            assert all(any(source == state for source, _ in edges) for state in frontier)
            frontier = {target for source, target in edges if source in frontier and target not in resting}
        assert not frontier, f"a walk from {start} is still running after {longest_walk} steps"


def test_final_states_have_no_way_out__orchestrator_states():
    assert not {source for source, _ in transitions()} & TERMINAL_STATES


@pytest.mark.parametrize("category", ["hdd_35", "none"])
def test_teardown_starts_once_a_template_category_is_settled__orchestrator_6(category):
    job = Job.objects.create(status=State.AWAITING_PRODUCT_CONFIRM, template_category=category)
    job.to_tearing_down()
    assert job.status == State.TEARING_DOWN


def test_no_job_enters_teardown_without_a_template_category__orchestrator_6():
    job = Job.objects.create(status=State.AWAITING_PRODUCT_CONFIRM)
    with pytest.raises(TransitionNotAllowed):
        job.to_tearing_down()
    assert job.status == State.AWAITING_PRODUCT_CONFIRM


@pytest.mark.parametrize("state", sorted(PAUSE_STATES | TERMINAL_STATES))
@pytest.mark.parametrize("stage_name", list(pipeline.STAGES))
def test_no_task_moves_a_waiting_or_finished_job__orchestrator_6(state, stage_name):
    job = Job.objects.create(status=state, replay=True, template_category="hdd_35")
    pipeline.run_stage(str(job.id), stage_name)
    for segment in pipeline.SEGMENTS:
        pipeline.finish_segment(str(job.id), segment)
    job.refresh_from_db()
    assert job.status == state
    assert job.stages == {}
    assert not job.artifacts.exists()


# Stages


def test_segment_one_stores_the_recorded_outputs_and_pauses__slice_s1():
    job = paused_demo_job()
    assert {kind: a.payload for kind, a in job.latest_artifacts().items()} == {
        Kind.DETECTION_RESULT: demo.recorded_output(Kind.DETECTION_RESULT),
        Kind.VERIFIED_PRODUCT: demo.recorded_output(Kind.VERIFIED_PRODUCT),
    }
    assert [job.stages[name]["status"] for name in ("media", "detector", "researcher")] == ["done"] * 3
    assert {name for name in job.stages if job.stages[name]["standin"]} == settings.STAGE_STANDINS & set(
        job.stages
    )
    assert job.stages["media"]["standin"] is False


def test_the_demo_drive_gets_its_template_match_at_the_confirm_pause__orchestrator_5():
    assert paused_demo_job().template_matches == [
        {
            "candidate_index": 0,
            "category": "3.5in SATA hard drive",
            "match": "unique",
            "template_category": "hdd_35",
            "options": [],
        }
    ]


def test_a_stand_in_stage_fails_a_job_that_is_not_the_demo__slice_s1(monkeypatch):
    # No stage is a stand-in by default since 2026-12-03, so the test names one.
    # The job has what the stage reads.
    monkeypatch.setattr(settings, "STAGE_STANDINS", frozenset({"ideator"}))
    job = Job.objects.create(status=State.SAFETY_REVIEW)
    for kind in (Kind.PARTS_LIST, Kind.SAFETY_REPORT, Kind.USER_INVENTORY):
        job.add_artifact(kind, demo.recorded_output(kind))
    pipeline.run_stage(str(job.id), "ideator")
    job.refresh_from_db()
    assert (job.status, job.error) == (State.FAILED, "stage ideator is not built yet")
    assert job.stages["ideator"] == job.stages["ideator"] | {"status": "failed", "standin": True}
    assert job.latest(Kind.BUILD_IDEAS) is None


def test_an_output_that_breaks_its_schema_fails_the_job__orchestrator_2(monkeypatch):
    replace_runner(monkeypatch, "detector", {Kind.DETECTION_RESULT: {"candidates": "a hard drive, probably"}})
    job = Job.objects.create(replay=True)
    tasks.start_segment(str(job.id), 1)
    job.refresh_from_db()
    assert job.status == State.FAILED
    assert job.error.startswith("detection_result does not match its schema")
    assert job.stages["detector"]["status"] == "failed"
    assert not job.artifacts.exists()


def test_a_stage_that_skips_its_artifact_fails_the_job__orchestrator_2(monkeypatch):
    replace_runner(monkeypatch, "researcher", {})
    job = Job.objects.create(replay=True)
    tasks.start_segment(str(job.id), 1)
    job.refresh_from_db()
    assert job.status == State.FAILED
    assert (
        job.error
        == "stage researcher must write verified_product; missing verified_product, unexpected nothing"
    )


def test_a_blocked_safety_report_ends_the_job_with_a_disposal_handoff__orchestrator_4(monkeypatch):
    outputs = {
        Kind.SAFETY_REPORT: swollen(Kind.SAFETY_REPORT),
        Kind.DISPOSAL_HANDOFF: swollen(Kind.DISPOSAL_HANDOFF),
    }
    replace_runner(monkeypatch, "safety", outputs)
    job = paused_demo_job()
    confirm(job)
    assert job.status == State.BLOCKED
    assert stored(job, Kind.DISPOSAL_HANDOFF).payload == swollen(Kind.DISPOSAL_HANDOFF)
    assert job.latest(Kind.BUILD_IDEAS) is None
    assert "ideator" not in job.stages


def test_a_blocked_report_without_a_handoff_fails_the_job__orchestrator_4(monkeypatch):
    replace_runner(monkeypatch, "safety", {Kind.SAFETY_REPORT: swollen(Kind.SAFETY_REPORT)})
    job = paused_demo_job()
    confirm(job)
    assert job.status == State.FAILED
    assert job.error == "a DisposalHandoff comes with a blocked SafetyReport, and only with one"
    assert job.latest(Kind.SAFETY_REPORT) is None


def test_a_stage_whose_input_is_missing_fails_the_job__orchestrator_2():
    job = Job.objects.create(status=State.TEARING_DOWN, replay=True, template_category="hdd_35")
    pipeline.run_stage(str(job.id), "teardown")
    job.refresh_from_db()
    assert (job.status, job.error) == (
        State.FAILED,
        "stage teardown needs a verified_product artifact, and the job has none",
    )
