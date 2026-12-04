"""What a stage is handed, what the job records about it, and where it is queued (orchestrator spec input)."""

import sys
from datetime import datetime
from types import SimpleNamespace

import pytest
from botocore.exceptions import EndpointConnectionError

from jobs import demo, pipeline, storage, tasks
from jobs.models import Job, Kind, State
from jobs.tests.s3 import keys_under
from jobs.tests.test_pipeline import confirm, paused_demo_job, stored

pytestmark = pytest.mark.django_db

EMPTY_INVENTORY = {"extras": [], "tools": [], "constraints": []}


def test_a_stage_gets_the_latest_payload_of_each_kind_it_reads__orchestrator_2(monkeypatch):
    seen = {}

    def ideator(job: Job, inputs: dict) -> dict:
        seen["inputs"] = inputs
        seen["status"] = Job.objects.get(pk=job.pk).stages["ideator"]["status"]
        return {Kind.BUILD_IDEAS: demo.recorded_output(Kind.BUILD_IDEAS)}

    real = pipeline.runner_for
    monkeypatch.setattr(
        pipeline, "runner_for", lambda stage: ideator if stage.name == "ideator" else real(stage)
    )
    job = paused_demo_job()
    job.add_artifact(Kind.USER_INVENTORY, EMPTY_INVENTORY)  # version 1; confirm() stores version 2
    confirm(job)
    assert seen["inputs"] == {
        "parts_list": demo.recorded_output(Kind.PARTS_LIST),
        "safety_report": demo.recorded_output(Kind.SAFETY_REPORT),
        "user_inventory": demo.recorded_output(Kind.USER_INVENTORY),
    }
    assert seen["status"] == "running"


def test_each_stage_records_when_it_started_and_finished__orchestrator_5():
    job = paused_demo_job()
    previous = job.created_at
    for name in ("media", "detector", "researcher"):
        entry = job.stages[name]
        assert set(entry) - {"fixtures"} == {"status", "standin", "started_at", "finished_at"}
        started, finished = (datetime.fromisoformat(entry[key]) for key in ("started_at", "finished_at"))
        assert previous <= started <= finished
        previous = finished


def test_a_failed_stage_records_when_it_stopped__orchestrator_5():
    job = Job.objects.create()
    tasks.start_segment(str(job.id), 1)
    job.refresh_from_db()
    entry = job.stages["media"]
    assert datetime.fromisoformat(entry["started_at"]) <= datetime.fromisoformat(entry["finished_at"])


def test_a_stage_taken_off_the_stand_in_list_runs_its_own_code__slice_s1(monkeypatch, settings):
    # The changed detection has no Researcher fixture, so the Researcher stays a stand-in here.
    settings.STAGE_STANDINS = (settings.STAGE_STANDINS - {"detector"}) | {"researcher"}
    detection = demo.recorded_output(Kind.DETECTION_RESULT) | {
        "visible_condition": "Written by the real stage."
    }
    real_stage = SimpleNamespace(run=lambda job, inputs: {Kind.DETECTION_RESULT: detection})
    monkeypatch.setitem(sys.modules, "agents.detector.run", real_stage)
    job = paused_demo_job()
    assert stored(job, Kind.DETECTION_RESULT).payload == detection
    assert (job.stages["detector"]["standin"], job.stages["researcher"]["standin"]) == (False, True)


def test_each_stage_is_queued_on_its_own_queue__orchestrator_1_8(monkeypatch):
    queued = []

    class Chain:
        def __init__(self, *steps):
            queued.append(steps)

        def apply_async(self):
            pass

    monkeypatch.setattr(tasks, "chain", Chain)
    for segment in pipeline.SEGMENTS:
        tasks.start_segment("some-job", segment)
    assert [[(step.task.rsplit(".", 1)[1], *step.args[1:]) for step in steps] for steps in queued] == [
        [
            ("run_stage", "media"),
            ("run_stage", "detector"),
            ("run_stage", "researcher"),
            ("finish_segment", 1),
        ],
        [("run_stage", "teardown"), ("run_stage", "safety"), ("run_stage", "ideator"), ("finish_segment", 2)],
        [
            ("run_stage", "manual"),
            ("run_stage", "modeler"),
            ("run_stage", "bpy_worker"),
            ("finish_segment", 3),
        ],
        # POST /identify: the Researcher alone, back to the pause.
        [("run_stage", "researcher"), ("finish_segment", 4)],
    ]
    assert all(step.args[0] == "some-job" for steps in queued for step in steps)
    queues = {step.args[1]: step.options["queue"] for steps in queued for step in steps[:-1]}
    assert {name for name, queue in queues.items() if queue != "default"} == {"researcher", "bpy_worker"}
    assert (queues["researcher"], queues["bpy_worker"]) == ("research", "modeling")


def test_a_tie_and_a_miss_offer_templates_by_label__orchestrator_5(monkeypatch):
    templates = [
        {"category": "speaker", "label": "Bluetooth speaker", "aliases": ["speaker"]},
        {"category": "charger", "label": "USB charger", "aliases": ["charger"]},
    ]
    monkeypatch.setattr(pipeline, "load_templates", lambda directory: templates)
    detection = demo.recorded_output(Kind.DETECTION_RESULT)
    first = detection["candidates"][0]
    categories = ["Portable Speaker", "speaker charger", "toaster"]
    detection["candidates"] = [first | {"category": category} for category in categories]
    job = Job.objects.create(status=State.RESEARCHING)
    job.add_artifact(Kind.DETECTION_RESULT, detection)
    pipeline.finish_segment(str(job.id), 1)
    job.refresh_from_db()
    both = [
        {"category": "charger", "label": "USB charger"},
        {"category": "speaker", "label": "Bluetooth speaker"},
    ]
    assert job.template_matches == [
        {
            "candidate_index": 0,
            "category": "Portable Speaker",
            "match": "unique",
            "template_category": "speaker",
            "options": [],
        },
        {
            "candidate_index": 1,
            "category": "speaker charger",
            "match": "tie",
            "template_category": None,
            "options": both,
        },
        {
            "candidate_index": 2,
            "category": "toaster",
            "match": "none",
            "template_category": None,
            "options": both,
        },
    ]


def test_a_job_with_no_detection_result_offers_no_candidates__orchestrator_5():
    job = Job.objects.create(status=State.RESEARCHING)
    pipeline.finish_segment(str(job.id), 1)
    job.refresh_from_db()
    assert (job.status, job.template_matches) == (State.AWAITING_PRODUCT_CONFIRM, [])


# transaction=True: the failed insert must roll back for real, as it does outside a test.
@pytest.mark.django_db(transaction=True)
def test_a_job_deleted_while_its_stage_runs_stays_deleted__orchestrator_7(monkeypatch):
    def detector(job: Job, inputs: dict) -> dict:
        Job.objects.filter(pk=job.pk).delete()
        return {Kind.DETECTION_RESULT: demo.recorded_output(Kind.DETECTION_RESULT)}

    real = pipeline.runner_for
    monkeypatch.setattr(
        pipeline, "runner_for", lambda stage: detector if stage.name == "detector" else real(stage)
    )
    job = Job.objects.create(replay=True)
    tasks.start_segment(str(job.id), 1)
    assert not Job.objects.filter(pk=job.pk).exists()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("storage_up", [True, False])
def test_the_objects_a_stage_wrote_for_a_job_deleted_meanwhile_are_removed_at_once__orchestrator_7(
    monkeypatch, storage_up
):
    job = Job.objects.create(replay=True)
    prefix = storage.job_prefix(job.id)

    def detector(job: Job, inputs: dict) -> dict:
        storage.put(prefix + "media/late.jpg", b"late write", "image/jpeg")
        Job.objects.filter(pk=job.pk).delete()
        return {Kind.DETECTION_RESULT: demo.recorded_output(Kind.DETECTION_RESULT)}

    real = pipeline.runner_for
    monkeypatch.setattr(
        pipeline, "runner_for", lambda stage: detector if stage.name == "detector" else real(stage)
    )
    if not storage_up:

        def unreachable(prefix: str) -> int:
            raise EndpointConnectionError(endpoint_url="http://s3.invalid")

        monkeypatch.setattr(storage, "delete_prefix", unreachable)
    tasks.start_segment(str(job.id), 1)  # a storage error here must not fail the task
    assert not Job.objects.filter(pk=job.pk).exists()
    assert keys_under(prefix) == ([] if storage_up else [prefix + "media/late.jpg"])
