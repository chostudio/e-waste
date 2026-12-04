"""The demo job on the real Detector: seeded fixtures, the seeded count, replay (llm-replay; SLICE.md S2)."""

import json
import shutil
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command
from rest_framework.test import APIClient

from agents import llm
from agents.llm import providers
from agents.llm.tests.helpers import blocked_network
from jobs import demo
from jobs.models import Job

# transaction=True: a pause endpoint starts the next segment when its transaction commits.
pytestmark = pytest.mark.django_db(transaction=True)

EXAMPLE = demo.recorded_output("detection_result")
COMMITTED = settings.FIXTURES_ROOT


@pytest.fixture
def api() -> APIClient:
    return APIClient()


@pytest.fixture(autouse=True)
def no_network():
    with blocked_network():
        yield


def run_demo(api: APIClient) -> tuple[dict, dict]:
    """The status document at the first pause, and at the end of the recorded path."""
    first = api.post("/api/jobs/demo", {}, format="json").json()
    for entry in first.get("recorded_inputs", []):
        api.post(f"/api/jobs/{first['id']}{entry['endpoint']}", entry["body"], format="json")
    return first, api.get(f"/api/jobs/{first['id']}").json()


def stage(doc: dict, name: str) -> dict:
    return next(entry for entry in doc["stages"] if entry["name"] == name)


def demo_key() -> str:
    return llm.call_key(demo.model_request("detector"))


def test_the_demo_job_runs_the_real_detector_on_its_seeded_fixture__slice_s2(api):
    first, final = run_demo(api)
    assert first["status"] == "awaiting_product_confirm"
    assert final["status"] == "ready"
    assert stage(final, "detector")["standin"] is False
    assert final["artifacts"]["detection_result"] == {"version": 1, "payload": EXAMPLE}
    # The status says which answers are seeded: the Detector's and the Researcher's at the pause; the
    # Teardown's, the Ideator's, the Manual's and the Modeler's too at the end.
    assert first["fixtures"] == {"replayed": 2, "seeded": 2}
    assert final["fixtures"] == {"replayed": 6, "seeded": 6}


def test_a_demo_job_counts_a_recorded_answer_as_not_seeded__slice_s2(api, settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    recorded = {"stage": "detector", "key": demo_key(), "response": EXAMPLE, "model_id": "claude-sonnet-5-5"}
    (tmp_path / "detector").mkdir()
    (tmp_path / "detector" / f"{demo_key()}.json").write_text(json.dumps(recorded))
    first = api.post("/api/jobs/demo", {}, format="json").json()
    assert first["fixtures"] == {"replayed": 1, "seeded": 0}


def test_a_job_that_is_not_the_demo_shows_no_fixture_count__slice_s2(api):

    job = Job.objects.create()
    assert "fixtures" not in api.get(f"/api/jobs/{job.id}").json()


def test_a_missing_fixture_fails_the_demo_job_naming_the_stage_and_key__llm_replay_5(api, settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    doc = api.post("/api/jobs/demo", {}, format="json").json()
    assert (doc["status"], stage(doc, "detector")["status"]) == ("failed", "failed")
    assert "stage detector" in doc["error"] and demo_key() in doc["error"]
    assert doc["fixtures"] == {"replayed": 0, "seeded": 0}


@pytest.mark.parametrize("provider", ["bedrock", "anthropic", "replay", "something else"])
def test_the_demo_job_never_reaches_a_provider_and_never_records__llm_replay_11(
    api, settings, monkeypatch, provider
):
    def reached(*args, **kwargs):
        raise AssertionError("the demo job reached a provider")

    monkeypatch.setattr(providers, "make_client", reached)
    monkeypatch.setattr(providers, "call_model", reached)
    settings.LLM_PROVIDER, settings.LLM_RECORD = provider, True
    before = {path: path.read_bytes() for path in Path(COMMITTED).rglob("*.json")}
    first, final = run_demo(api)
    assert final["status"] == "ready"
    assert final["artifacts"]["detection_result"]["payload"] == EXAMPLE
    assert {path: path.read_bytes() for path in Path(COMMITTED).rglob("*.json")} == before


# seed_fixture


def test_seed_fixture_stores_the_example_under_the_demo_request_key__slice_s2(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    call_command("seed_fixture", "detector")
    (path,) = tmp_path.rglob("*.json")
    assert path == tmp_path / "detector" / f"{demo_key()}.json"
    fixture = json.loads(path.read_text())
    assert (fixture["seeded"], fixture["response"], fixture["model_id"]) == (True, EXAMPLE, None)
    # The committed fixture is the one the command writes today: rerun it after a prompt or schema change.
    assert path.read_bytes() == (Path(COMMITTED) / "detector" / path.name).read_bytes()


def test_seed_fixture_never_replaces_a_recorded_fixture__slice_s2(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    path = tmp_path / "detector" / f"{demo_key()}.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"response": EXAMPLE, "model_id": "claude-sonnet-5-5"}))
    before = path.read_bytes()
    with pytest.raises(CommandError, match="recorded from a live call"):
        call_command("seed_fixture", "detector")
    assert path.read_bytes() == before


@pytest.mark.parametrize("name", ["media", "no_such_stage"])
def test_seed_fixture_takes_only_a_stage_that_calls_a_model__slice_s2(settings, tmp_path, name):
    settings.FIXTURES_ROOT = tmp_path
    with pytest.raises(CommandError, match="not a stage that calls a model; those are: detector"):
        call_command("seed_fixture", name)
    assert not list(tmp_path.rglob("*.json"))


# The seeded count is stored when the stage runs, not recomputed at poll time (SLICE.md, S2)


def test_each_stage_stores_how_many_of_its_replayed_answers_were_seeded__slice_s2(api):
    first, final = run_demo(api)
    stored = Job.objects.get(pk=final["id"]).stages
    assert stored["detector"]["fixtures"] == {"replayed": 1, "seeded": 1}
    assert stored["researcher"]["fixtures"] == {"replayed": 1, "seeded": 1}
    assert stored["ideator"]["fixtures"] == {"replayed": 1, "seeded": 1}
    assert "fixtures" not in stored["media"]  # it calls no model
    assert sum(entry.get("fixtures", {}).get("replayed", 0) for entry in stored.values()) == 6


def test_a_poll_does_not_recompute_the_demo_request__slice_s2(api, monkeypatch):
    """After a prompt or fixture change the demo request has another key and no fixture; a job that already
    replayed a seeded answer still says so, instead of presenting it as the model's."""
    first, final = run_demo(api)

    def changed(stage_name):
        raise AssertionError("the status document recomputed a request")

    monkeypatch.setattr(demo, "model_request", changed)
    again = api.get(f"/api/jobs/{final['id']}").json()
    assert again["fixtures"] == final["fixtures"] == {"replayed": 6, "seeded": 6}


def test_a_seeded_answer_stays_seeded_when_its_fixture_file_is_gone_later__slice_s2(api, settings, tmp_path):
    shutil.copytree(COMMITTED, tmp_path / "fixtures")
    settings.FIXTURES_ROOT = tmp_path / "fixtures"
    first, final = run_demo(api)
    shutil.rmtree(tmp_path / "fixtures" / "detector")
    assert api.get(f"/api/jobs/{final['id']}").json()["fixtures"] == {"replayed": 6, "seeded": 6}
