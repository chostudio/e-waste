"""A job of the user's own: presigned upload, the media stage, and deletion of everything it stored.

Orchestrator spec input 7 and 9, media spec input 1 and 10, web-client spec input 1, 2 and 13.
"""

import json
from datetime import timedelta

import numpy as np
import pytest
import requests
from botocore.exceptions import EndpointConnectionError, NoCredentialsError
from django.utils import timezone
from rest_framework.test import APIClient

from agents.media import run as media
from agents.media.index import INDEX_KEY, TextBox
from agents.media.tests.clips import ffmpeg_exe, make_clip
from jobs import housekeeping, pipeline, storage
from jobs.models import Job, State
from jobs.tests.s3 import keys_under

# transaction=True: /uploaded starts segment 1 when its transaction commits.
pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def api() -> APIClient:
    return APIClient()


@pytest.fixture
def ffmpeg(settings) -> str:
    exe = ffmpeg_exe()
    if exe is None:
        pytest.skip("ffmpeg is not installed")
    settings.FFMPEG_BIN = exe
    return exe


def one_label(image: np.ndarray) -> list[TextBox]:
    return [TextBox((10, 10, 60, 20), "WD40", 0.9)]


def create(api: APIClient, body: dict | None = None) -> dict:
    response = api.post("/api/jobs", body or {}, format="json")
    assert response.status_code == 201, response.json()
    return response.json()


def put_video(doc: dict, data: bytes) -> None:
    """What the client does with the upload URL: one plain PUT, outside the API."""
    assert doc["upload"]["method"] == "PUT"
    response = requests.put(doc["upload"]["url"], data=data, timeout=10)
    assert response.status_code == 200


def test_an_uploaded_video_passes_media_and_deleting_the_job_leaves_nothing__orchestrator_7(
    api, ffmpeg, tmp_path, monkeypatch
):
    monkeypatch.setattr(media, "ocr_engine", lambda: one_label)
    doc = create(api)
    assert (doc["status"], doc["replay"]) == ("uploaded", False)
    put_video(doc, make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=2).read_bytes())

    response = api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    assert response.status_code == 200, response.json()
    after = response.json()
    # Media is real, and so is the Detector: in replay mode it has no fixture for this video's request.
    assert after["status"] == "failed"
    assert after["error"].startswith("no fixture for stage detector, key ")
    media_entry, detector_entry = after["stages"][:2]
    assert (media_entry["status"], media_entry["standin"]) == ("done", False)
    assert (detector_entry["status"], detector_entry["standin"]) == ("failed", False)
    prefix = storage.job_prefix(doc["id"])
    index = json.loads(storage.get(prefix + INDEX_KEY))
    assert index["frames"] and index["crops"]
    assert len(keys_under(prefix)) > 2

    assert api.delete(f"/api/jobs/{doc['id']}").status_code == 204
    assert keys_under(prefix) == []
    assert not Job.objects.filter(pk=doc["id"]).exists()


def test_a_video_well_over_30_seconds_fails_the_job_with_a_reason__media_1(api, ffmpeg, tmp_path):
    doc = create(api)
    put_video(doc, make_clip(ffmpeg, tmp_path / "long.mp4", seconds=32, size="64x48", rate=1).read_bytes())
    after = api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json").json()
    assert after["status"] == "failed"
    assert after["error"].startswith("The video is 32.0 seconds long; the limit is 30 seconds.")
    assert after["stages"][0]["status"] == "failed"


def test_the_upload_url_is_for_the_job_s_own_video_key__orchestrator_7(api, settings):
    doc = create(api)
    assert f"/{storage.video_key(doc['id'])}?" in doc["upload"]["url"]
    assert doc["upload"]["expires_in"] == settings.UPLOAD_URL_SECONDS
    assert doc["upload"]["max_bytes"] == settings.UPLOAD_MAX_BYTES


def test_uploaded_before_the_video_arrived_is_refused_and_the_job_waits__web_client_2(api):
    doc = create(api)
    response = api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    assert response.status_code == 409
    assert response.json() == {"error": "no video has arrived at the upload URL yet"}
    job = Job.objects.get(pk=doc["id"])
    assert (job.status, job.stages) == (State.UPLOADED, {})


def test_uploaded_is_taken_once__orchestrator_1(api, monkeypatch):
    started = []
    monkeypatch.setattr("jobs.views.start_segment", lambda job_id, segment: started.append((job_id, segment)))
    doc = create(api)
    put_video(doc, b"a video")
    first = api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    second = api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    assert (first.status_code, first.json()["status"]) == (200, "extracting_frames")
    assert second.status_code == 409
    assert started == [(doc["id"], 1)]


@pytest.mark.parametrize(
    ("size", "error"),
    [
        (0, "The uploaded video is empty. Upload it again."),
        (3_000_000, "The video is 3 MB; the limit is 2 MB."),
    ],
)
def test_an_empty_or_too_large_video_is_refused_and_deleted__web_client_2(api, settings, size, error):
    settings.UPLOAD_MAX_BYTES = 2_000_000
    doc = create(api)
    put_video(doc, b"x" * size)
    response = api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    assert response.status_code == 400
    assert response.json()["error"].startswith(error)
    assert keys_under(storage.job_prefix(doc["id"])) == []
    assert Job.objects.get(pk=doc["id"]).status == State.UPLOADED


def test_the_demo_job_takes_no_upload__orchestrator_11(api):
    demo = api.post("/api/jobs/demo", {}, format="json").json()
    response = api.post(f"/api/jobs/{demo['id']}/uploaded", {}, format="json")
    assert response.status_code == 409


def test_the_raw_video_is_due_for_deletion_24_hours_after_its_upload__orchestrator_9(api, monkeypatch):
    monkeypatch.setattr("jobs.views.start_segment", lambda job_id, segment: None)
    doc = create(api)
    put_video(doc, b"a video")
    before = timezone.now()
    api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    due = Job.objects.get(pk=doc["id"]).delete_after
    assert due is not None
    assert before + timedelta(hours=24) <= due <= timezone.now() + timedelta(hours=24)


def test_a_video_that_is_never_confirmed_is_still_due_for_deletion__orchestrator_9(api):
    before = timezone.now()
    doc = create(api)
    due = Job.objects.get(pk=doc["id"]).delete_after
    assert due is not None and due >= before + housekeeping.KEEP_FOR


def test_no_job_is_left_when_the_upload_url_cannot_be_signed__web_client_2(api, monkeypatch):
    def no_credentials(key, seconds):
        raise NoCredentialsError()

    monkeypatch.setattr(storage, "upload_url", no_credentials)
    response = api.post("/api/jobs", {}, format="json")
    assert response.status_code == 503
    assert not Job.objects.exists()


def test_a_job_is_kept_when_its_files_cannot_be_deleted_yet__orchestrator_7(api, monkeypatch):
    doc = create(api)

    def unreachable(prefix):
        raise EndpointConnectionError(endpoint_url="http://s3.invalid")

    monkeypatch.setattr(storage, "delete_prefix", unreachable)
    response = api.delete(f"/api/jobs/{doc['id']}")
    assert response.status_code == 503
    assert "Try again" in response.json()["error"]
    assert Job.objects.filter(pk=doc["id"]).exists()


def test_uploaded_remembers_the_checked_object_and_a_swapped_one_fails_the_job__orchestrator_7(
    api, monkeypatch
):
    """A client may PUT again after /uploaded; the media stage must refuse anything but the checked object."""
    monkeypatch.setattr("jobs.views.start_segment", lambda job_id, segment: None)
    doc = create(api)
    put_video(doc, b"the video that was checked")
    api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    job = Job.objects.get(pk=doc["id"])
    stored = storage.stat(storage.video_key(job.id))
    assert stored is not None
    assert (job.upload_bytes, job.upload_etag) == (len(b"the video that was checked"), stored.etag)

    put_video(doc, b"a different, much larger object")
    pipeline.run_stage(doc["id"], "media")

    after = api.get(f"/api/jobs/{doc['id']}").json()
    assert after["status"] == "failed"
    assert after["error"] == "The video changed after it was uploaded. Upload it again."
    assert after["stages"][0]["status"] == "failed"


def test_a_host_without_live_uploads_refuses_an_upload_job__orchestrator_7(api, settings):
    # The web client's VITE_LIVE_UPLOADS only hides the button; the API must refuse on its own.
    settings.LIVE_UPLOADS = False
    response = api.post("/api/jobs", {}, format="json")
    assert response.status_code == 403
    assert "error" in response.json()
    assert not Job.objects.exists()


@pytest.mark.parametrize(("limit", "shown"), [(1_500_000, "1.5"), (2_500_000, "2.5"), (1_450_000, "1.4")])
def test_the_limit_in_the_refusal_is_cut_to_a_tenth_like_the_media_stage__media_1_4(
    api, settings, limit, shown
):
    settings.UPLOAD_MAX_BYTES = limit
    doc = create(api)
    put_video(doc, b"x" * (limit + 1))
    response = api.post(f"/api/jobs/{doc['id']}/uploaded", {}, format="json")
    assert response.status_code == 400
    assert f"the limit is {shown} MB." in response.json()["error"]
