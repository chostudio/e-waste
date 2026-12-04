"""The HTTP API, driven the way the web client and the VM's daily check drive it (orchestrator spec input)."""

import json

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from jobs import demo
from jobs.models import Artifact, Job, Kind, State

# transaction=True: a pause endpoint starts the next segment when its transaction commits.
pytestmark = pytest.mark.django_db(transaction=True)

EMPTY_INVENTORY = {"extras": [], "tools": [], "constraints": []}
HDD = settings.DATA_ROOT / "schemas" / "examples" / "hdd_demo"
INVENTORY, CONFIRM, CHOOSE = demo.recorded_inputs()


@pytest.fixture
def api() -> APIClient:
    return APIClient()


def post(api: APIClient, job_id: str, entry: dict):
    return api.post(f"/api/jobs/{job_id}{entry['endpoint']}", entry["body"], format="json")


def start_demo(api: APIClient) -> dict:
    response = api.post("/api/jobs/demo", {}, format="json")
    assert response.status_code == 201
    return response.json()


def waiting_job(**fields) -> Job:
    """A job that is not the demo, resting at the product-confirm pause."""
    return Job.objects.create(status=State.AWAITING_PRODUCT_CONFIRM, **fields)


def match(kind: str, template_category: str | None, *options: str) -> dict:
    return {
        "candidate_index": 0,
        "category": "some device",
        "match": kind,
        "template_category": template_category,
        "options": [{"category": name, "label": name} for name in options],
    }


# The demo-drive job


def test_the_demo_job_reaches_ready_on_its_recorded_inputs__orchestrator_11_14(api):
    doc = start_demo(api)
    assert (doc["status"], doc["replay"]) == ("awaiting_product_confirm", True)
    assert [entry["endpoint"] for entry in doc["recorded_inputs"]] == ["/inventory", "/confirm", "/choose"]

    seen = []
    for entry in doc["recorded_inputs"]:
        response = post(api, doc["id"], entry)
        assert response.status_code == 200, response.json()
        seen.append(response.json()["status"])
    # Each answer already shows the state after the transition, and after the segment in eager mode.
    assert seen == ["awaiting_product_confirm", "awaiting_build_choice", "ready"]

    final = api.get(f"/api/jobs/{doc['id']}").json()
    # The demo takes no typed model, so it has no UserIdentification.
    assert set(final["artifacts"]) == set(Kind.values) - {Kind.DISPOSAL_HANDOFF, Kind.USER_IDENTIFICATION}
    assert [stage["name"] for stage in final["stages"]] == [
        "media",
        "detector",
        "researcher",
        "teardown",
        "safety",
        "ideator",
        "manual",
        "modeler",
        "bpy_worker",
    ]
    assert all(stage["status"] == "done" for stage in final["stages"])
    assert {s["name"] for s in final["stages"] if s["standin"]} == settings.STAGE_STANDINS
    assert "error" not in final and "template_matches" not in final
    assert Job.objects.get(pk=doc["id"]).template_category == "hdd_35"


def test_choosing_an_idea_stores_the_chosen_build_of_the_example_chain__orchestrator_6(api):
    doc = start_demo(api)
    for entry in doc["recorded_inputs"]:
        post(api, doc["id"], entry)
    artifacts = api.get(f"/api/jobs/{doc['id']}").json()["artifacts"]
    example = json.loads((HDD / "chosen_build.json").read_text())
    chosen = artifacts["chosen_build"]["payload"]
    assert (chosen["idea"], chosen["user_notes"]) == (example["idea"], example["user_notes"])
    assert chosen["chosen_in_round"] == artifacts["build_ideas"]["payload"]["round"]
    assert artifacts["user_inventory"] == {"version": 1, "payload": INVENTORY["body"]}


def test_the_status_says_where_to_fetch_each_model_file__slice_s1(api):
    doc = start_demo(api)
    for entry in doc["recorded_inputs"]:
        post(api, doc["id"], entry)
    final = api.get(f"/api/jobs/{doc['id']}").json()
    manifest = final["artifacts"]["model_manifest"]["payload"]
    assert set(final["files"]) == {
        manifest["glb_key"],
        manifest["exploded_glb_key"],
        manifest["usdz_key"],
        manifest["thumbnail_key"],
    }
    types = {}
    for key, url in final["files"].items():
        response = api.get(url)
        assert response.status_code == 200
        assert b"".join(response.streaming_content) == (demo.model_dir() / key).read_bytes()
        types[key.rsplit(".", 1)[1]] = response["Content-Type"]
    assert types == {"glb": "model/gltf-binary", "usdz": "model/vnd.usdz+zip", "png": "image/png"}


AR_FILES = [("model_exploded.usdz", "model/vnd.usdz+zip"), ("model_exploded.glb", "model/gltf-binary")]


@pytest.mark.parametrize(("name", "content_type"), AR_FILES)
def test_an_ar_model_file_answers_head_and_is_inline__slice_s1(api, name, content_type):
    response = api.head(f"/api/demo/model/{name}")
    assert response.status_code == 200
    assert response["Content-Type"] == content_type
    assert response["Content-Disposition"].startswith("inline")


@pytest.mark.parametrize("name", ["inputs.json", "..", "no_such.glb"])
def test_only_files_of_the_baked_model_are_served__slice_s1(api, name):
    assert api.get(f"/api/demo/model/{name}").status_code == 404


def test_the_demo_takes_only_its_recorded_inputs__orchestrator_11(api):
    doc = start_demo(api)
    # A body that a job of the user's own would accept, but not the recorded one.
    response = api.post(
        f"/api/jobs/{doc['id']}/confirm", {"candidate_index": 0, "template_category": "hdd_35"}, format="json"
    )
    assert response.status_code == 400
    assert "recorded path" in response.json()["error"]
    after = api.get(f"/api/jobs/{doc['id']}").json()
    assert after["status"] == "awaiting_product_confirm"
    assert "user_inventory" not in after["artifacts"]


def test_confirm_writes_an_empty_inventory_when_the_user_declared_nothing__orchestrator_13(api):
    doc = start_demo(api)
    response = post(api, doc["id"], CONFIRM)
    assert response.status_code == 200
    assert response.json()["artifacts"]["user_inventory"] == {"version": 1, "payload": EMPTY_INVENTORY}


def test_inventory_at_the_build_choice_pause_adds_a_version_and_keeps_the_state__orchestrator_13(api):
    doc = start_demo(api)
    post(api, doc["id"], INVENTORY)
    post(api, doc["id"], CONFIRM)
    before = api.get(f"/api/jobs/{doc['id']}").json()
    response = post(api, doc["id"], INVENTORY)
    assert response.status_code == 200
    after = response.json()
    assert (before["status"], after["status"]) == ("awaiting_build_choice", "awaiting_build_choice")
    assert after["artifacts"]["user_inventory"]["version"] == 2
    assert {k: v for k, v in after["artifacts"].items() if k != "user_inventory"} == {
        k: v for k, v in before["artifacts"].items() if k != "user_inventory"
    }


def test_a_job_takes_a_limited_number_of_inventory_versions__orchestrator_13(api, settings):
    assert settings.MAX_INVENTORY_VERSIONS == 20
    settings.MAX_INVENTORY_VERSIONS = 3
    job = Job.objects.create(status=State.AWAITING_BUILD_CHOICE)
    answers = [api.post(f"/api/jobs/{job.id}/inventory", EMPTY_INVENTORY, format="json") for _ in range(4)]
    assert [answer.status_code for answer in answers] == [200, 200, 200, 409]
    assert "at most 3 inventory versions" in answers[3].json()["error"]
    assert job.artifacts.filter(kind=Kind.USER_INVENTORY).count() == 3
    assert Job.objects.get(pk=job.pk).status == State.AWAITING_BUILD_CHOICE


@pytest.mark.parametrize("entry", [CHOOSE], ids=["choose"])
def test_a_pause_endpoint_is_refused_outside_its_pause__orchestrator_6(api, entry):
    doc = start_demo(api)
    response = post(api, doc["id"], entry)
    assert response.status_code == 409
    assert response.json() == {"error": "/choose is not accepted while the job is awaiting_product_confirm"}
    assert api.get(f"/api/jobs/{doc['id']}").json()["status"] == "awaiting_product_confirm"


def test_deleting_a_job_removes_it_and_its_artifacts__orchestrator_7(api):
    doc = start_demo(api)
    assert Artifact.objects.exists()
    assert api.delete(f"/api/jobs/{doc['id']}").status_code == 204
    assert api.get(f"/api/jobs/{doc['id']}").status_code == 404
    assert not Artifact.objects.exists()


# A job of the user's own


def test_a_unique_template_match_needs_no_pick__orchestrator_6(api):
    job = waiting_job(template_matches=[match("unique", "hdd_35")])
    response = api.post(f"/api/jobs/{job.id}/confirm", {"candidate_index": 0}, format="json")
    assert response.status_code == 200
    job.refresh_from_db()
    assert (job.template_category, job.confirmed_candidate) == ("hdd_35", 0)
    # Past the pause, teardown is the first stage tried. This job has nothing for it to read.
    assert (
        response.json()["error"] == "stage teardown needs a verified_product artifact, and the job has none"
    )


@pytest.mark.parametrize("picked", ["power_bank", "none"])
def test_a_tie_is_settled_by_the_users_pick__orchestrator_6(api, picked):
    job = waiting_job(template_matches=[match("tie", None, "power_bank", "usb_charger")])
    body = {"candidate_index": 0, "template_category": picked}
    assert api.post(f"/api/jobs/{job.id}/confirm", body, format="json").status_code == 200
    job.refresh_from_db()
    assert job.template_category == picked


@pytest.mark.parametrize(
    ("matches", "body"),
    [
        ([match("tie", None, "power_bank", "usb_charger")], {"candidate_index": 0}),
        (
            [match("tie", None, "power_bank", "usb_charger")],
            {"candidate_index": 0, "template_category": "hdd_35"},
        ),
        ([match("none", None, "hdd_35", "pc_fan")], {"candidate_index": 0}),
        ([match("unique", "hdd_35")], {"candidate_index": 0, "template_category": "pc_fan"}),
        ([match("unique", "hdd_35")], {"candidate_index": 1}),
        ([match("unique", "hdd_35")], {"candidate_index": True}),
        ([match("unique", "hdd_35")], {}),
    ],
)
def test_confirm_refuses_a_missing_or_wrong_pick_and_the_job_keeps_waiting__orchestrator_6(
    api, matches, body
):
    job = waiting_job(template_matches=matches)
    response = api.post(f"/api/jobs/{job.id}/confirm", body, format="json")
    assert response.status_code == 400
    job.refresh_from_db()
    assert (job.status, job.template_category) == (State.AWAITING_PRODUCT_CONFIRM, "")
    assert not job.artifacts.exists()


def test_an_inventory_that_breaks_its_schema_is_refused__orchestrator_13(api):
    job = waiting_job()
    response = api.post(f"/api/jobs/{job.id}/inventory", {"extras": "a drawer full"}, format="json")
    assert response.status_code == 400
    assert response.json()["error"].startswith("user_inventory does not match its schema")
    assert not job.artifacts.exists()


def test_choose_refuses_an_idea_that_is_not_in_the_latest_round__orchestrator_6(api):
    job = Job.objects.create(status=State.AWAITING_BUILD_CHOICE)
    job.add_artifact(Kind.BUILD_IDEAS, demo.recorded_output(Kind.BUILD_IDEAS))
    response = api.post(f"/api/jobs/{job.id}/choose", {"idea_id": "idea_99"}, format="json")
    assert response.status_code == 400
    job.refresh_from_db()
    assert job.status == State.AWAITING_BUILD_CHOICE
    assert job.latest(Kind.CHOSEN_BUILD) is None


def test_a_failed_job_shows_its_stored_error__orchestrator_5(api):
    job = Job.objects.create(status=State.FAILED, error="stage media is not built yet")
    doc = api.get(f"/api/jobs/{job.id}").json()
    assert (doc["status"], doc["error"], doc["replay"]) == ("failed", "stage media is not built yet", False)
    assert "recorded_inputs" not in doc


# Other routes


def test_health_answers_without_touching_the_database__orchestrator_10(api, django_assert_num_queries):
    with django_assert_num_queries(0):
        response = api.get("/api/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/jobs/00000000-0000-4000-8000-000000000000"),
        ("post", "/api/jobs/00000000-0000-4000-8000-000000000000/confirm"),
        ("post", "/api/jobs/00000000-0000-4000-8000-000000000000/reboot"),
    ],
)
def test_an_unknown_job_or_action_is_not_found(api, method, path):
    assert getattr(api, method)(path, {}, format="json").status_code == 404
