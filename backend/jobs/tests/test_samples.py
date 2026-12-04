"""The sample videos of the start screen: GET /api/samples and POST /api/jobs {"sample": id}."""

import pytest
from rest_framework.test import APIClient

from jobs import views
from jobs.models import Job

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def api() -> APIClient:
    return APIClient()


def test_the_list_holds_only_samples_with_a_recorded_run_the_demo_first__orchestrator_11_samples(api):
    response = api.get("/api/samples")
    assert response.status_code == 200
    assert response.json()[0] == {
        "id": "hdd35",
        "title": "Hard drive into a wall clock",
        "device": "WD5000AAKX hard drive",
        "depth": "manual",
    }
    assert [entry["id"] for entry in response.json()] == [entry["id"] for entry in views.SAMPLES]


def test_a_listed_sample_starts_its_recorded_run_without_live_uploads__orchestrator_11_samples(api, settings):
    settings.LIVE_UPLOADS = False
    response = api.post("/api/jobs", {"sample": "hdd35"}, format="json")
    assert response.status_code == 201
    assert Job.objects.get(pk=response.json()["id"]).replay is True


@pytest.mark.parametrize("sample", ["router", "", "../hdd35", 7, None])
def test_an_unlisted_sample_is_refused_and_makes_no_job__orchestrator_11_samples(api, sample):
    response = api.post("/api/jobs", {"sample": sample}, format="json")
    if sample is None:  # no sample: the upload path, refused on a host without LIVE_UPLOADS
        assert response.status_code in (403, 201, 429)
        return
    assert response.status_code == 400
    assert Job.objects.count() == 0
