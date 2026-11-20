"""The fields of the status document, and what a refused pause request says (orchestrator: 5, 6)."""

from datetime import datetime

import pytest
from rest_framework.test import APIClient

from jobs import demo
from jobs.models import Job, Kind, State

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def api() -> APIClient:
    return APIClient()


def offered(kind: str, template_category: str | None, *options: str) -> dict:
    return {
        "candidate_index": 0,
        "category": "some device",
        "match": kind,
        "template_category": template_category,
        "options": [{"category": name, "label": name} for name in options],
    }


def test_the_status_document_of_a_demo_job_at_its_first_pause__orchestrator_5(api):
    doc = api.post("/api/jobs/demo", {}, format="json").json()
    assert doc["template_matches"] == [
        {
            "candidate_index": 0,
            "category": "3.5in SATA hard drive",
            "match": "unique",
            "template_category": "hdd_35",
            "options": [],
        }
    ]
    assert [stage["status"] for stage in doc["stages"]] == ["done"] * 3 + ["pending"] * 6
    assert doc["stages"][3] == {"name": "teardown", "status": "pending"}
    assert set(doc["artifacts"]) == {"detection_result", "verified_product"}
    assert datetime.fromisoformat(doc["created_at"]) <= datetime.fromisoformat(doc["updated_at"])
    assert "files" not in doc


@pytest.mark.parametrize(
    ("matches", "body", "error"),
    [
        (
            [offered("unique", "hdd_35")],
            {"candidate_index": 5},
            "candidate_index must be the index of one of the offered candidates",
        ),
        (
            [offered("unique", "hdd_35")],
            {"candidate_index": 0, "template_category": "pc_fan"},
            "this candidate matches the template hdd_35",
        ),
        (
            [offered("tie", None, "power_bank", "usb_charger")],
            {"candidate_index": 0},
            "template_category must be one of ['none', 'power_bank', 'usb_charger']",
        ),
    ],
)
def test_confirm_says_what_is_wrong_with_the_body__orchestrator_6(api, matches, body, error):
    job = Job.objects.create(status=State.AWAITING_PRODUCT_CONFIRM, template_matches=matches)
    response = api.post(f"/api/jobs/{job.id}/confirm", body, format="json")
    assert (response.status_code, response.json()) == (400, {"error": error})


@pytest.mark.parametrize("has_ideas", [True, False])
def test_choose_says_the_idea_is_not_on_offer__orchestrator_6(api, has_ideas):
    job = Job.objects.create(status=State.AWAITING_BUILD_CHOICE)
    if has_ideas:
        job.add_artifact(Kind.BUILD_IDEAS, demo.recorded_output(Kind.BUILD_IDEAS))
    response = api.post(f"/api/jobs/{job.id}/choose", {"idea_id": "idea_99"}, format="json")
    assert (response.status_code, response.json()) == (
        400,
        {"error": "idea_id must name one of the ideas of the latest round"},
    )


def test_a_body_that_is_not_an_object_is_refused__orchestrator_6(api):
    job = Job.objects.create(status=State.AWAITING_PRODUCT_CONFIRM)
    response = api.post(f"/api/jobs/{job.id}/inventory", ["Torx T8"], format="json")
    assert (response.status_code, response.json()) == (400, {"error": "the body must be a JSON object"})


def test_a_template_category_that_is_not_text_is_refused__orchestrator_6(api):
    matches = [offered("tie", None, "power_bank", "usb_charger")]
    job = Job.objects.create(status=State.AWAITING_PRODUCT_CONFIRM, template_matches=matches)
    body = {"candidate_index": 0, "template_category": ["power_bank"]}
    response = api.post(f"/api/jobs/{job.id}/confirm", body, format="json")
    assert (response.status_code, response.json()) == (400, {"error": "template_category must be a string"})
