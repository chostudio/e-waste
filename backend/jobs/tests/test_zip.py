"""POST /api/jobs/{id}/zip (orchestrator spec input, requirement 15: the storing half)."""

import pytest
from rest_framework.test import APIClient

from jobs import demo, pipeline, tasks
from jobs.models import Job, Kind, State

pytestmark = pytest.mark.django_db


@pytest.fixture
def api() -> APIClient:
    return APIClient()


@pytest.mark.parametrize("state", [State.UPLOADED, State.AWAITING_BUILD_CHOICE, State.BLOCKED, State.READY])
def test_a_zip_is_stored_at_any_state_and_shown_in_the_status__orchestrator_15(api, state):
    job = Job.objects.create(status=state)
    response = api.post(f"/api/jobs/{job.id}/zip", {"zip": "97331"}, format="json")
    assert (response.status_code, response.json()["zip"], response.json()["status"]) == (200, "97331", state)
    job.refresh_from_db()
    assert (job.zip, job.status) == ("97331", state)


@pytest.mark.parametrize(
    "code", ["٩٧٣٣١", "९७३३१", "９７３３１"], ids=["arabic-indic", "devanagari", "fullwidth"]
)
def test_a_zip_of_non_ascii_digits_is_refused__orchestrator_15(api, code):
    job = Job.objects.create()
    response = api.post(f"/api/jobs/{job.id}/zip", {"zip": code}, format="json")
    assert response.status_code == 400
    job.refresh_from_db()
    assert job.zip == ""


def test_an_empty_zip_clears_it_and_the_status_drops_the_field__orchestrator_15(api):
    job = Job.objects.create(zip="97331")
    response = api.post(f"/api/jobs/{job.id}/zip", {"zip": ""}, format="json")
    assert response.status_code == 200
    assert "zip" not in response.json()


@pytest.mark.parametrize(
    "body", [{"zip": "9733"}, {"zip": "973311"}, {"zip": "9733a"}, {"zip": 97331}, {}, ["97331"]]
)
def test_anything_but_five_digits_is_refused_and_nothing_changes__orchestrator_15(api, body):
    job = Job.objects.create(zip="10001")
    assert api.post(f"/api/jobs/{job.id}/zip", body, format="json").status_code == 400
    job.refresh_from_db()
    assert job.zip == "10001"


def test_a_zip_for_an_unknown_job_is_not_found__orchestrator_15(api):
    path = "/api/jobs/00000000-0000-4000-8000-000000000000/zip"
    assert api.post(path, {"zip": "97331"}, format="json").status_code == 404


def test_a_zip_set_while_a_stage_runs_survives_that_stage__orchestrator_15(monkeypatch):
    def researcher(job: Job, inputs: dict) -> dict:
        Job.objects.filter(pk=job.pk).update(zip="97331")  # what POST /zip does, in the middle of the stage
        return {Kind.VERIFIED_PRODUCT: demo.recorded_output(Kind.VERIFIED_PRODUCT)}

    real = pipeline.runner_for
    monkeypatch.setattr(
        pipeline, "runner_for", lambda stage: researcher if stage.name == "researcher" else real(stage)
    )
    job = Job.objects.create(replay=True)
    tasks.start_segment(str(job.id), 1)
    job.refresh_from_db()
    assert (job.status, job.zip) == (State.AWAITING_PRODUCT_CONFIRM, "97331")
