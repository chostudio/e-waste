"""`files` in the status document: where the client fetches what the job's ModelManifest names.

The demo job's files ship with the app and come from `GET /api/demo/model/<name>`. A model the bpy worker
stage stored lies under the job's prefix in the bucket, and each file gets a presigned GET URL
(docs/kiro-inputs/bpy-worker.md, "Runner contract"; orchestrator requirements 5 and 7).
"""

import subprocess
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
from botocore.exceptions import NoCredentialsError
from rest_framework.test import APIClient

from agents.tools.model_files import CONTENT_TYPES
from jobs import demo, storage
from jobs.models import Job, Kind, State

pytestmark = pytest.mark.django_db(transaction=True)

FIELDS = ("glb_key", "exploded_glb_key", "usdz_key", "thumbnail_key")


@pytest.fixture
def api() -> APIClient:
    return APIClient()


def stored_model(job: Job, *, without: tuple[str, ...] = ()) -> dict[str, Any]:
    """A manifest as the bpy worker stage stores it, with its files in the bucket under the job's prefix."""
    manifest = demo.recorded_output(Kind.MODEL_MANIFEST)
    folder = f"jobs/{job.id}/model/"
    for field in FIELDS:
        name = manifest[field]
        if field in without:
            manifest[field] = None
            continue
        content_type = CONTENT_TYPES["." + name.rsplit(".", 1)[1]]
        storage.put(folder + name, (demo.model_dir() / name).read_bytes(), content_type)
        manifest[field] = folder + name
    job.add_artifact(Kind.MODEL_MANIFEST, manifest)
    return manifest


def files_of(api: APIClient, job: Job) -> dict[str, str]:
    return api.get(f"/api/jobs/{job.id}").json()["files"]


def test_the_files_of_a_stored_model_are_presigned_urls_a_browser_can_get__runner_contract(api):
    job = Job.objects.create(status=State.READY)
    manifest = stored_model(job)
    files = files_of(api, job)
    assert set(files) == {manifest[field] for field in FIELDS}
    types = {}
    for key, url in files.items():
        address = urlsplit(url)
        assert address.scheme == "https" and address.path == f"/{key}"
        assert parse_qs(address.query)["X-Amz-Expires"] == ["3600"]
        answer = requests.get(url, timeout=10)
        assert answer.status_code == 200
        assert answer.content == (demo.model_dir() / key.rsplit("/", 1)[1]).read_bytes()
        types[key.rsplit(".", 1)[1]] = answer.headers["Content-Type"]
    assert types == {"glb": "model/gltf-binary", "usdz": "model/vnd.usdz+zip", "png": "image/png"}


def test_the_model_urls_are_signed_for_the_endpoint_the_browser_reaches__runner_contract(api, settings):
    settings.S3_ENDPOINT_URL = "http://s3:8333"
    settings.S3_PUBLIC_ENDPOINT_URL = "http://127.0.0.1:8333"
    settings.MODEL_URL_SECONDS = 120
    job = Job.objects.create(status=State.READY)
    key = f"jobs/{job.id}/model/model.glb"
    job.add_artifact(Kind.MODEL_MANIFEST, demo.recorded_output(Kind.MODEL_MANIFEST) | {"glb_key": key})
    url = files_of(api, job)[key]
    assert url.startswith(f"http://127.0.0.1:8333/{settings.S3_BUCKET}/{key}?")
    assert parse_qs(urlsplit(url).query)["X-Amz-Expires"] == ["120"]


def test_a_file_the_manifest_does_not_name_has_no_url__bpy_worker_6_7(api):
    job = Job.objects.create(status=State.READY)
    manifest = stored_model(job, without=("exploded_glb_key", "usdz_key", "thumbnail_key"))
    assert set(files_of(api, job)) == {manifest["glb_key"]}


def test_only_keys_under_the_jobs_own_model_folder_are_signed__orchestrator_7(api):
    """A manifest is data: a key of another job, or of anything else in the bucket, gets no URL."""
    other = Job.objects.create(status=State.READY)
    theirs = stored_model(other)
    job = Job.objects.create(status=State.READY)
    strays = {
        "glb_key": theirs["glb_key"],
        "exploded_glb_key": f"jobs/{job.id}/model/../../{other.id}/video",
        "usdz_key": f"jobs/{job.id}/video",
        "thumbnail_key": f"jobs/{job.id}/model/thumbnail.png",
    }
    job.add_artifact(Kind.MODEL_MANIFEST, demo.recorded_output(Kind.MODEL_MANIFEST) | strays)
    assert set(files_of(api, job)) == {f"jobs/{job.id}/model/thumbnail.png"}


def test_the_status_document_is_served_when_the_urls_cannot_be_signed__orchestrator_5(api, monkeypatch):
    def no_credentials(key: str, seconds: int) -> str:
        raise NoCredentialsError()

    monkeypatch.setattr(storage, "download_url", no_credentials)
    job = Job.objects.create(status=State.READY)
    stored_model(job)
    response = api.get(f"/api/jobs/{job.id}")
    assert response.status_code == 200
    assert "files" not in response.json() and "model_manifest" in response.json()["artifacts"]


def test_a_replay_jobs_files_come_from_the_demo_route_and_skip_unset_keys__slice_s1(api, monkeypatch):
    monkeypatch.setattr(storage, "client", None)  # nothing is signed for the demo
    job = Job.objects.create(status=State.READY, replay=True)
    job.add_artifact(Kind.MODEL_MANIFEST, demo.recorded_output(Kind.MODEL_MANIFEST) | {"thumbnail_key": None})
    assert files_of(api, job) == {
        "model.glb": "/api/demo/model/model.glb",
        "model_exploded.glb": "/api/demo/model/model_exploded.glb",
        "model_exploded.usdz": "/api/demo/model/model_exploded.usdz",
    }


def test_a_job_without_a_model_has_no_files(api):
    job = Job.objects.create(status=State.MODELING)
    assert "files" not in api.get(f"/api/jobs/{job.id}").json()


def test_the_demo_job_reaches_ready_with_no_storage_and_no_blender__modeler_5(api, monkeypatch, settings):
    """The staging copy has neither: the bpy worker stage must replay the baked model there."""

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the demo job reached for storage or started a process")

    assert "bpy_worker" not in settings.STAGE_STANDINS  # the real stage runs, not a stand-in
    settings.BLENDER_RUNNER = "none"
    monkeypatch.setattr(storage, "client", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)
    doc = api.post("/api/jobs/demo", {}, format="json").json()
    for entry in doc["recorded_inputs"]:
        doc = api.post(f"/api/jobs/{doc['id']}{entry['endpoint']}", entry["body"], format="json").json()
    assert doc["status"] == "ready", doc.get("error")
    bpy_worker = doc["stages"][-1]
    assert (bpy_worker["name"], bpy_worker["status"], bpy_worker["standin"]) == ("bpy_worker", "done", False)
    assert doc["artifacts"]["model_manifest"]["payload"] == demo.recorded_output(Kind.MODEL_MANIFEST)
    assert doc["files"]["model.glb"] == "/api/demo/model/model.glb"
