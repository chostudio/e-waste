"""The safety stage inside the pipeline (safety-gate spec input, requirements 1 and 4; orchestrator 4): what
run(job, inputs) returns, and where a job ends once the real stage has run on its PartsList."""

import copy

import pytest

from agents.safety import run as stage
from jobs import pipeline, tasks
from jobs.models import Job, Kind, State
from jobs.validation import validate

from .helpers import as_set, example, part, parts_list

# The stand-ins of a deployment that runs the real safety stage.
WITHOUT_SAFETY = frozenset({"researcher", "ideator"})


def run(listed: dict, zip_code: str = "") -> dict:
    return stage.run(Job(zip=zip_code), {Kind.PARTS_LIST: listed})


# run(job, inputs)


def test_the_swollen_power_bank_is_blocked_and_gets_its_card__safety_4_2():
    written = example("swollen_power_bank", "safety_report")
    outputs = run(example("swollen_power_bank", "parts_list"), "97331")
    assert set(outputs) == {Kind.SAFETY_REPORT, Kind.DISPOSAL_HANDOFF}
    report, card = outputs[Kind.SAFETY_REPORT], outputs[Kind.DISPOSAL_HANDOFF]
    validate(Kind.SAFETY_REPORT, report)
    validate(Kind.DISPOSAL_HANDOFF, card)
    assert report["job_outcome"] == "blocked"
    assert report["findings"] == written["findings"]
    assert report["forbidden_parts"] == written["forbidden_parts"]
    assert report["disposal"] == card
    assert card["zip"] == "97331"
    assert "Lithium-ion cell pack" in card["reason"]


def test_a_blocked_job_without_a_zip_still_gets_a_card__safety_7_3():
    card = run(example("swollen_power_bank", "parts_list"))[Kind.DISPOSAL_HANDOFF]
    validate(Kind.DISPOSAL_HANDOFF, card)
    assert "zip" not in card


def test_the_demo_drive_proceeds_with_no_card__safety_9_1():
    written = example("hdd_demo", "safety_report")
    outputs = run(example("hdd_demo", "parts_list"), "97331")
    assert set(outputs) == {Kind.SAFETY_REPORT}
    report = outputs[Kind.SAFETY_REPORT]
    validate(Kind.SAFETY_REPORT, report)
    assert as_set(report["findings"]) == as_set(written["findings"])
    assert (report["job_outcome"], report["forbidden_parts"]) == ("proceed", [])
    assert "disposal" not in report


def test_the_hazards_come_from_the_template_the_parts_list_names__safety_8_1():
    # The speaker's own template makes the battery a lithium cell; the fan's template knows no such part.
    listed = example("bluetooth_speaker", "parts_list")
    assert "battery" in run(listed)[Kind.SAFETY_REPORT]["forbidden_parts"]
    other = copy.deepcopy(listed)
    next(s for s in other["sources"] if s["kind"] == "template")["ref"] = "templates/categories/pc_fan.json"
    other["hazards"] = []
    for entry in other["parts"]:
        entry["name"] = entry["id"]
    assert run(other)[Kind.SAFETY_REPORT]["findings"] == []


def test_a_parts_list_with_no_template_is_judged_by_names_and_kinds__safety_8_2():
    outputs = run(parts_list(part("tube", "CRT picture tube"), part("rear_cover", "Rear cover")))
    assert outputs[Kind.SAFETY_REPORT]["job_outcome"] == "blocked"
    assert "CRT picture tube" in outputs[Kind.DISPOSAL_HANDOFF]["reason"]


@pytest.mark.parametrize(
    "ref",
    [
        None,
        "templates/categories/no_such_device.json",
        "templates/categories/../dimensions/hdd_35.json",
        "schemas/examples/hdd_demo/parts_list.json",
        "/etc/hosts",
    ],
)
def test_a_template_that_cannot_be_read_stops_the_stage__safety_8_3(ref):
    """Going on without the template's hazards would pass a device the template calls dangerous."""
    listed = example("bluetooth_speaker", "parts_list")
    source = next(s for s in listed["sources"] if s["kind"] == "template")
    if ref is None:
        del source["ref"]
    else:
        source["ref"] = ref
    with pytest.raises(stage.TemplateError):
        run(listed)


def test_a_report_that_fails_the_schema_stops_the_stage__safety_8_4(monkeypatch):
    bad = {"job_outcome": "maybe", "findings": [], "forbidden_parts": []}
    monkeypatch.setattr(stage.rules, "evaluate", lambda *_: bad)
    with pytest.raises(Exception, match="maybe"):
        run(example("hdd_demo", "parts_list"))


def test_the_safety_stage_is_not_a_default_stand_in__safety_8_5():
    from config import settings as project_settings

    assert "safety" not in project_settings.DEFAULT_STANDINS.split(",")


# The stage in a job


def job_with(listed: dict, **fields) -> Job:
    job = Job.objects.create(status=State.TEARING_DOWN, **fields)
    job.add_artifact(Kind.PARTS_LIST, listed)
    return job


@pytest.mark.django_db
def test_a_job_with_the_swollen_power_bank_ends_blocked_with_a_card__safety_4_9(settings):
    settings.STAGE_STANDINS = WITHOUT_SAFETY
    job = job_with(example("swollen_power_bank", "parts_list"), zip="97331", template_category="power_bank")
    pipeline.run_stage(str(job.id), "safety")
    job.refresh_from_db()
    assert (job.status, job.error) == (State.BLOCKED, "")
    assert job.stages["safety"] == {**job.stages["safety"], "status": "done", "standin": False}
    card, report = job.latest(Kind.DISPOSAL_HANDOFF), job.latest(Kind.SAFETY_REPORT)
    assert card is not None and report is not None
    validate(Kind.DISPOSAL_HANDOFF, card.payload)
    assert card.payload["zip"] == "97331"
    assert report.payload["disposal"] == card.payload
    assert report.payload["findings"] == example("swollen_power_bank", "safety_report")["findings"]


@pytest.mark.django_db
def test_a_blocked_job_never_reaches_the_ideator__safety_4_9(settings, monkeypatch):
    settings.STAGE_STANDINS = WITHOUT_SAFETY
    real = pipeline.runner_for
    swollen = {Kind.PARTS_LIST: example("swollen_power_bank", "parts_list")}

    def runner_for(entry: pipeline.Stage):
        return (lambda job, inputs: swollen) if entry.name == "teardown" else real(entry)

    monkeypatch.setattr(pipeline, "runner_for", runner_for)
    job = Job.objects.create(status=State.TEARING_DOWN, template_category="power_bank")
    job.add_artifact(Kind.VERIFIED_PRODUCT, example("swollen_power_bank", "verified_product"))
    job.add_artifact(Kind.USER_INVENTORY, example("hdd_demo", "user_inventory"))
    tasks.start_segment(str(job.id), 2)
    job.refresh_from_db()
    assert job.status == State.BLOCKED
    assert job.latest(Kind.DISPOSAL_HANDOFF) is not None
    assert "ideator" not in job.stages and job.latest(Kind.BUILD_IDEAS) is None


@pytest.mark.django_db
def test_a_job_with_the_demo_drive_goes_on_to_the_ideator__safety_8_5(settings):
    settings.STAGE_STANDINS = WITHOUT_SAFETY
    job = job_with(example("hdd_demo", "parts_list"), replay=True, template_category="hdd_35")
    pipeline.run_stage(str(job.id), "safety")
    job.refresh_from_db()
    assert (job.status, job.error) == (State.SAFETY_REVIEW, "")
    assert job.latest(Kind.DISPOSAL_HANDOFF) is None
    report = job.latest(Kind.SAFETY_REPORT)
    assert report is not None
    assert as_set(report.payload["findings"]) == as_set(example("hdd_demo", "safety_report")["findings"])
