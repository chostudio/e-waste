"""The bpy worker stage as the orchestrator runs it, and its files as the API hands them out.

A job that is not the demo cannot get past the stand-in stages before this one yet, so each test starts from
a job the Modeler would leave: at `modeling`, holding the artifacts the stage reads. Blender is the fake
worker (conftest.py).
"""

import json

import pytest
import requests
from django.conf import settings as django_settings
from rest_framework.test import APIClient

from agents.bpy_worker.tests.conftest import Fake, modeling_job
from jobs import demo, pipeline, storage
from jobs.models import Kind, State
from jobs.tests.s3 import keys_under

pytestmark = pytest.mark.django_db(transaction=True)

HDD_TABLE = django_settings.DATA_ROOT / "templates" / "dimensions" / "hdd_35.json"


def test_a_job_of_the_users_own_gets_its_model_and_deleting_the_job_removes_it__orchestrator_7(fake: Fake):
    job = modeling_job()
    pipeline.run_stage(str(job.id), "bpy_worker")
    pipeline.finish_segment(str(job.id), 3)
    api = APIClient()
    doc = api.get(f"/api/jobs/{job.id}").json()
    assert (doc["status"], doc["replay"], doc.get("error")) == ("ready", False, None)
    entry = next(stage for stage in doc["stages"] if stage["name"] == "bpy_worker")
    assert (entry["status"], entry["standin"]) == ("done", False)
    # The orchestrator handed the stage the PartsList too: that is where the dimension table comes from.
    assert fake.record()["inputs"]["dimensions.json"] == json.loads(HDD_TABLE.read_text())

    manifest = doc["artifacts"]["model_manifest"]["payload"]
    folder = f"jobs/{job.id}/model/"
    names = ["model.glb", "model_exploded.glb", "model_exploded.usdz", "thumbnail.png"]
    assert [manifest[k] for k in ("glb_key", "exploded_glb_key", "usdz_key", "thumbnail_key")] == [
        folder + name for name in names
    ]
    assert sorted(doc["files"]) == [folder + name for name in names]
    for key, url in doc["files"].items():
        answer = requests.get(url, timeout=10)
        assert answer.status_code == 200
        assert answer.content == (demo.model_dir() / key.removeprefix(folder)).read_bytes()

    assert api.delete(f"/api/jobs/{job.id}").status_code == 204
    assert keys_under(storage.job_prefix(job.id)) == []
    assert requests.get(doc["files"][folder + "model.glb"], timeout=10).status_code == 404
    assert fake.left_behind() == []


def test_with_no_runner_the_job_fails_and_its_error_says_why__runner_contract(settings):
    settings.BLENDER_RUNNER = "none"
    job = modeling_job()
    pipeline.run_stage(str(job.id), "bpy_worker")
    job.refresh_from_db()
    assert job.status == State.FAILED
    assert job.error == (
        "No Blender runner is configured (BLENDER_RUNNER is none), so this job cannot get a 3D model."
    )
    assert job.stages["bpy_worker"] == job.stages["bpy_worker"] | {"status": "failed", "standin": False}
    assert job.latest(Kind.MODEL_MANIFEST) is None
    assert keys_under(storage.job_prefix(job.id)) == []


def test_a_refused_plan_fails_the_job_with_the_workers_text_and_part__bpy_worker_8(fake: Fake):
    fake.mode("plan_error")
    job = modeling_job()
    pipeline.run_stage(str(job.id), "bpy_worker")
    job.refresh_from_db()
    assert job.status == State.FAILED
    assert job.error == (
        "The 3D model could not be built: part 'lid' reaches 14.2 mm past the envelope on z (part lid)"
    )
    assert job.latest(Kind.MODEL_MANIFEST) is None
