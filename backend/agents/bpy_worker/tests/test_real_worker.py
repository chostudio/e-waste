"""The stage with the real blender/worker.py on the demo plan, through the `local` runner.

Skipped unless Blender's Python module `bpy` can be imported: by this interpreter, or by the Python 3.13 of
blender/README.md's command line (`uv run --no-project --python 3.13 --with bpy==5.2.3 python ...`), tried
with `--offline` so that these tests never download the wheel (245 to 403 MB). The backend's own Python is
3.12, for which bpy 5.2.3 has no wheel, so on a machine whose uv cache does not hold it yet both tests are
skipped. Everything else about the stage is tested with the fake worker (test_bpy_worker.py).
"""

import importlib.util
import shlex
import shutil
import subprocess
import sys

import pytest
from django.conf import settings as django_settings

from agents.bpy_worker.errors import WorkerFailed
from agents.bpy_worker.run import run
from agents.bpy_worker.tests.conftest import demo_inputs
from jobs import storage
from jobs.models import Job, Kind
from jobs.tests.s3 import BUCKET, keys_under
from jobs.validation import validate

pytestmark = pytest.mark.django_db

WORKER = django_settings.DATA_ROOT / "blender" / "worker.py"
UV_PYTHON = ["run", "--offline", "--no-project", "--python", "3.13", "--with", "bpy==5.2.3", "python"]
# name: (content type, the bytes every file of that kind starts with)
FILES = {
    "model.glb": ("model/gltf-binary", b"glTF"),
    "model_exploded.glb": ("model/gltf-binary", b"glTF"),
    "model_exploded.usdz": ("model/vnd.usdz+zip", b"PK"),
    "thumbnail.png": ("image/png", b"\x89PNG\r\n\x1a\n"),
}


def imports_bpy(python: list[str]) -> bool:
    try:
        probe = subprocess.run([*python, "-c", "import bpy"], capture_output=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return probe.returncode == 0


@pytest.fixture(scope="module")
def bpy_python() -> list[str]:
    """A command that starts a Python which can import bpy; the tests are skipped when there is none."""
    if importlib.util.find_spec("bpy") is not None:
        return [sys.executable]
    uv = shutil.which("uv")
    if uv is not None and imports_bpy([uv, *UV_PYTHON]):
        return [uv, *UV_PYTHON]
    pytest.skip("Blender's Python module (bpy) cannot be imported here; see blender/README.md")


@pytest.fixture
def real_worker(settings, bpy_python, tmp_path):
    """BLENDER_RUNNER=local with blender/worker.py itself; yields the folder the runs are made in."""
    settings.BLENDER_RUNNER = "local"
    settings.BLENDER_COMMAND = shlex.join([*bpy_python, str(WORKER), "--"])
    settings.BLENDER_WORK_DIR = str(tmp_path)
    settings.BLENDER_TIMEOUT_SECONDS = 600
    return tmp_path


def test_the_real_worker_builds_the_demo_plan_and_the_stage_stores_it__bpy_worker_3_6_7(real_worker):
    job = Job.objects.create()
    inputs = demo_inputs()

    manifest = run(job, inputs)["model_manifest"]

    folder = f"jobs/{job.id}/model/"
    assert (
        manifest["glb_key"],
        manifest["exploded_glb_key"],
        manifest["usdz_key"],
        manifest["thumbnail_key"],
    ) == tuple(folder + name for name in FILES)
    assert keys_under(storage.job_prefix(job.id)) == sorted(folder + name for name in FILES)
    for name, (content_type, magic) in FILES.items():
        assert storage.client().head_object(Bucket=BUCKET, Key=folder + name)["ContentType"] == content_type
        assert storage.get(folder + name).startswith(magic), name
    validate(Kind.MODEL_MANIFEST, manifest)
    for built, planned in (
        ("parts", inputs["scene_plan"]["parts"]),
        ("steps", inputs["step_graph"]["steps"]),
    ):
        assert [entry["id"] for entry in manifest[built]] == [entry["id"] for entry in planned]
    assert list(real_worker.iterdir()) == []


def test_a_part_the_real_worker_finds_outside_the_envelope_fails_the_stage_by_name__bpy_worker_8(real_worker):
    inputs = demo_inputs()
    plan = inputs["scene_plan"]
    plan["export"] = {"glb": True, "usdz_exploded": False, "thumbnail": False}
    lid = next(part for part in plan["parts"] if part["id"] == "lid")
    lid["position"] = [lid["position"][0], lid["position"][1], lid["position"][2] + 500]
    job = Job.objects.create()

    with pytest.raises(WorkerFailed, match="The 3D model could not be built: .*lid") as raised:
        run(job, inputs)

    assert raised.value.part == "lid"
    assert keys_under(storage.job_prefix(job.id)) == []
    assert list(real_worker.iterdir()) == []
