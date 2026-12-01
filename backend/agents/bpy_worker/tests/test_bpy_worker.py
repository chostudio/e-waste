"""The bpy worker stage with the `local` runner (docs/kiro-inputs/bpy-worker.md, "Runner contract").

Blender never runs here: the command is fake_worker.py, which takes the worker's command line and writes the
worker's files. Expected values come from the spec input, from blender/README.md (the file names, error.json)
and from the baked demo model in fixtures/demo/model/. The real worker is run by test_real_worker.py.
"""

import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import EndpointConnectionError
from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings as django_settings

from agents.bpy_worker.run import run
from agents.bpy_worker.runners import NoRunner, WorkerFailed
from agents.bpy_worker.tests.conftest import FAKE_WORKER, Fake, demo_inputs
from jobs import demo, storage
from jobs.models import Job, Kind
from jobs.tests.s3 import BUCKET, keys_under
from jobs.validation import ContractError, validate

pytestmark = pytest.mark.django_db

BAKED = demo.model_dir()
FILES = {
    "glb_key": ("model.glb", "model/gltf-binary"),
    "exploded_glb_key": ("model_exploded.glb", "model/gltf-binary"),
    "usdz_key": ("model_exploded.usdz", "model/vnd.usdz+zip"),
    "thumbnail_key": ("thumbnail.png", "image/png"),
}
HDD_TABLE = django_settings.DATA_ROOT / "templates" / "dimensions" / "hdd_35.json"


def own_job() -> Job:
    """A job that is not the demo. The stage reads its artifacts from `inputs`, not from the job."""
    return Job.objects.create()


def stored(job: Job) -> list[str]:
    return keys_under(storage.job_prefix(job.id))


def refuse(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("a replay job must start no process and reach no storage")


# The demo job


@pytest.mark.parametrize("runner", ["none", "local", "podman", "openshift-job", "no-such-runner"])
def test_a_replay_job_gets_the_baked_manifest_and_nothing_runs__modeler_5(runner, settings, monkeypatch):
    settings.BLENDER_RUNNER = runner
    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(storage, "client", refuse)
    job = Job.objects.create(replay=True)
    assert run(job, demo_inputs()) == {"model_manifest": json.loads((BAKED / "manifest.json").read_text())}


# Which runner


def test_with_no_runner_the_stage_says_so__runner_contract(settings):
    settings.BLENDER_RUNNER = "none"  # the default, which the settings test below checks
    job = own_job()
    with pytest.raises(NoRunner, match="No Blender runner is configured") as raised:
        run(job, demo_inputs())
    assert "BLENDER_RUNNER" in str(raised.value)
    assert stored(job) == []


def test_the_openshift_job_runner_is_refused_as_not_built__runner_contract(settings):
    settings.BLENDER_RUNNER = "openshift-job"
    with pytest.raises(NoRunner, match="openshift-job Blender runner is not built"):
        run(own_job(), demo_inputs())


def test_an_unknown_runner_is_refused_with_the_names_that_exist__runner_contract(settings, caplog):
    settings.BLENDER_RUNNER = "docker"
    with pytest.raises(NoRunner) as raised:
        run(own_job(), demo_inputs())
    # The setting is named; what the operator wrote into it goes to the log, not to the user.
    assert str(raised.value) == "BLENDER_RUNNER names no runner: it must be none, local or podman."
    assert "'docker'" in caplog.text


# What the worker is given


def test_the_worker_gets_the_three_artifacts_and_the_templates_dimension_table__bpy_worker_8(fake: Fake):
    inputs = demo_inputs()
    run(own_job(), inputs)
    record = fake.record()
    assert record["inputs"] == {
        "dimensions.json": json.loads(HDD_TABLE.read_text()),
        "scene_plan.json": inputs[Kind.SCENE_PLAN],
        "step_graph.json": inputs[Kind.STEP_GRAPH],
        "verified_product.json": inputs[Kind.VERIFIED_PRODUCT],
    }
    marker, in_dir, out_dir = record["argv"][-3:]
    assert marker == "--"
    assert (Path(in_dir).name, Path(out_dir).name) == ("in", "out")
    assert Path(in_dir).parent == Path(out_dir).parent
    assert Path(in_dir).parent.parent == fake.work_root


def test_a_parts_list_with_no_template_gives_the_worker_no_dimension_table__bpy_worker_8(fake: Fake):
    inputs = demo_inputs()
    parts_list = inputs[Kind.PARTS_LIST]
    parts_list["sources"] = [source for source in parts_list["sources"] if source["kind"] != "template"]
    run(own_job(), inputs)
    assert sorted(fake.record()["inputs"]) == ["scene_plan.json", "step_graph.json", "verified_product.json"]


# What the backend's own process holds and the worker must not: credentials, and everything else that is not
# on the short list (a secret under a name nobody thought of is held back with the rest).
HELD_BACK = (
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
    "DJANGO_SECRET_KEY",
    "DATABASE_URL",
    "REDIS_URL",
    "POSTGRES_PASSWORD",
    "TAVILY_API_KEY",
    "S3_ENDPOINT_URL",
    "CONTAINER_HOST",
    "PYTHONPATH",
    "XDG_CACHE_HOME",
    "SOMETHING_ELSE",
)


def test_the_worker_process_gets_a_short_list_of_variables_and_nothing_else__runner_contract(
    fake: Fake, monkeypatch, tmp_path
):
    """The spec input: the worker never holds S3 credentials. A subprocess would inherit them all."""
    passed_on = {name: os.environ[name] for name in ("PATH", "BLENDER_FAKE_MODEL", "BLENDER_FAKE_RECORD")} | {
        "HOME": str(tmp_path),
        "TMPDIR": str(tmp_path),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "UV_NO_PROGRESS": "1",
        "WORKER_ASSETS": "/somewhere/assets",
        "BLENDER_USER_RESOURCES": "/somewhere/blender-user",
    }
    for name in list(os.environ):
        monkeypatch.delenv(name)
    for name, value in (passed_on | dict.fromkeys(HELD_BACK, "a-value")).items():
        monkeypatch.setenv(name, value)
    run(own_job(), demo_inputs())
    # macOS puts this one into every process by itself.
    given = set(fake.record()["env"]) - {"__CF_USER_TEXT_ENCODING"}
    assert given == set(passed_on)


def test_the_default_command_is_the_specs_blender_line__runner_contract(monkeypatch):
    import importlib

    from config import settings as module

    for name in ("BLENDER_COMMAND", "BLENDER_RUNNER", "BLENDER_TIMEOUT_SECONDS", "STAGE_STANDINS"):
        monkeypatch.delenv(name, raising=False)
    fresh = importlib.reload(module)
    worker = fresh.DATA_ROOT / "blender" / "worker.py"
    assert shlex.split(fresh.BLENDER_COMMAND) == [
        "blender",
        "-b",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(worker),
        "--",
    ]
    assert worker.is_file()
    assert (fresh.BLENDER_RUNNER, fresh.BLENDER_TIMEOUT_SECONDS) == ("none", 600)
    assert "bpy_worker" not in fresh.STAGE_STANDINS
    monkeypatch.undo()
    importlib.reload(module)


def test_the_uv_form_of_the_command_reaches_the_worker_whole__blender_readme(fake: Fake, settings, tmp_path):
    """blender/README.md's line, with a script named `uv` standing in for uv itself."""
    uv = tmp_path / "bin with space" / "uv"
    uv.parent.mkdir()
    # The fake worker's code under the name `uv`, so it records the whole command line as it arrived.
    uv.write_text(f"#!{sys.executable}\n{FAKE_WORKER.read_text()}")
    uv.chmod(0o755)
    settings.BLENDER_COMMAND = (
        f"{shlex.quote(str(uv))} run --no-project --python 3.13 --with bpy==5.2.3 python blender/worker.py --"
    )
    job = own_job()
    run(job, demo_inputs())
    argv = fake.record()["argv"]
    assert argv[:-2] == [
        str(uv),
        "run",
        "--no-project",
        "--python",
        "3.13",
        "--with",
        "bpy==5.2.3",
        "python",
        "blender/worker.py",
        "--",
    ]
    assert len(stored(job)) == 4


# What the stage does with the worker's files


def test_the_model_files_are_stored_under_the_jobs_prefix_with_their_types__runner_contract(fake: Fake):
    job = own_job()
    manifest = run(job, demo_inputs())["model_manifest"]
    folder = f"jobs/{job.id}/model/"
    assert {field: manifest[field] for field in FILES} == {
        field: folder + name for field, (name, _) in FILES.items()
    }
    assert stored(job) == sorted(folder + name for name, _ in FILES.values())
    for name, content_type in FILES.values():
        head = storage.client().head_object(Bucket=BUCKET, Key=folder + name)
        assert head["ContentType"] == content_type
        assert storage.get(folder + name) == (BAKED / name).read_bytes()
    baked = json.loads((BAKED / "manifest.json").read_text())
    assert {k: v for k, v in manifest.items() if k not in FILES} == {
        k: v for k, v in baked.items() if k not in FILES
    }
    validate(Kind.MODEL_MANIFEST, manifest)


def test_files_the_plan_turns_off_are_neither_stored_nor_named__bpy_worker_6_7(fake: Fake):
    inputs = demo_inputs()
    inputs[Kind.SCENE_PLAN]["export"] = {"glb": True, "usdz_exploded": False, "thumbnail": False}
    job = own_job()
    manifest = run(job, inputs)["model_manifest"]
    assert {field: manifest[field] for field in FILES} == {
        "glb_key": f"jobs/{job.id}/model/model.glb",
        "exploded_glb_key": None,
        "usdz_key": None,
        "thumbnail_key": None,
    }
    assert stored(job) == [f"jobs/{job.id}/model/model.glb"]
    validate(Kind.MODEL_MANIFEST, manifest)


# When the worker fails


def test_a_plan_the_worker_refuses_fails_with_its_text_and_the_part__bpy_worker_8(fake: Fake):
    fake.mode("plan_error")
    job = own_job()
    with pytest.raises(WorkerFailed) as raised:
        run(job, demo_inputs())
    assert raised.value.part == "lid"
    assert str(raised.value) == (
        "The 3D model could not be built: part 'lid' reaches 14.2 mm past the envelope on z (part lid)"
    )
    assert stored(job) == []


def test_a_worker_that_dies_with_no_report_fails_with_its_exit_code__runner_contract(fake: Fake):
    fake.mode("crash")
    with pytest.raises(WorkerFailed, match="exit code 3") as raised:
        run(own_job(), demo_inputs())
    assert raised.value.part is None


def test_a_worker_that_overruns_is_stopped_with_everything_it_started__runner_contract(fake: Fake, settings):
    settings.BLENDER_TIMEOUT_SECONDS = 2
    fake.mode("sleep")
    started = time.monotonic()
    with pytest.raises(WorkerFailed, match="did not finish in 2 seconds"):
        run(own_job(), demo_inputs())
    assert time.monotonic() - started < 30
    assert fake.still_running() == []


def test_the_soft_time_limit_during_the_run_stops_the_worker_and_removes_its_folder__orchestrator_9(
    fake: Fake, monkeypatch
):
    """Celery raises the limit as an exception inside whatever the task is doing: here, the wait."""
    fake.mode("sleep")
    real, waits = subprocess.Popen.wait, []

    def wait(self: subprocess.Popen, timeout: float | None = None) -> int:
        waits.append(timeout)
        if len(waits) > 1:
            return real(self, timeout)
        # The limit lands once the worker is up and has said which processes it is.
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                fake.record()
                break
            except (OSError, ValueError):
                time.sleep(0.05)
        raise SoftTimeLimitExceeded()

    monkeypatch.setattr(subprocess.Popen, "wait", wait)
    with pytest.raises(SoftTimeLimitExceeded):
        run(own_job(), demo_inputs())
    assert waits[0] == 60  # the runner's own wait, with the stage's time limit
    assert fake.still_running() == []
    assert fake.left_behind() == []


def test_a_command_that_is_not_installed_fails_and_names_only_its_setting__runner_contract(
    fake: Fake, settings, caplog
):
    settings.BLENDER_COMMAND = "/no/such/blender -b --python worker.py --"
    with pytest.raises(WorkerFailed) as raised:
        run(own_job(), demo_inputs())
    assert str(raised.value) == "The Blender command (BLENDER_COMMAND) could not be started."
    assert "/no/such/blender" in caplog.text and "No such file or directory" in caplog.text
    assert fake.left_behind() == []


def test_a_command_that_cannot_be_split_into_words_is_a_setting_to_fix__runner_contract(fake: Fake, settings):
    settings.BLENDER_COMMAND = "blender -b --python 'worker.py --"
    with pytest.raises(NoRunner, match="BLENDER_COMMAND cannot be read as a command line"):
        run(own_job(), demo_inputs())
    assert fake.left_behind() == []


def test_a_work_folder_that_does_not_exist_is_a_setting_to_fix__runner_contract(fake: Fake, settings, caplog):
    settings.BLENDER_WORK_DIR = "/no/such/folder"
    with pytest.raises(NoRunner) as raised:
        run(own_job(), demo_inputs())
    assert str(raised.value) == (
        "The work folder (BLENDER_WORK_DIR, or the system's temporary folder) is not a folder."
    )
    assert "/no/such/folder" in caplog.text


@pytest.mark.parametrize(
    ("mode", "message", "logged"),
    [
        ("no_manifest", "The Blender worker finished without a readable manifest.", "manifest.json"),
        # The name comes from the worker's file, so the user is told the field and the log the name.
        ("stray_key", "The Blender worker's manifest names a file it did not write (glb_key).", "../in/sc"),
        (
            "missing_file",
            "The Blender worker's manifest names a file it did not write (glb_key).",
            "model.glb",
        ),
        # A link would have the stage read, and store, whatever file of the server it points at.
        ("symlink", "The Blender worker's manifest names a file it did not write (glb_key).", "model.glb"),
    ],
)
def test_a_run_whose_files_do_not_add_up_stores_nothing__runner_contract(
    fake: Fake, caplog, mode, message, logged
):
    fake.mode(mode)
    job = own_job()
    with pytest.raises(WorkerFailed) as raised:
        run(job, demo_inputs())
    assert str(raised.value) == message
    assert logged in caplog.text
    assert stored(job) == []


def test_a_manifest_that_breaks_its_schema_stores_nothing__contracts(fake: Fake):
    fake.mode("bad_manifest")
    job = own_job()
    with pytest.raises(ContractError, match="model_manifest does not match its schema"):
        run(job, demo_inputs())
    assert stored(job) == []


def test_a_storage_failure_is_told_without_the_endpoint__orchestrator_7(fake: Fake, monkeypatch):
    """The message becomes Job.error, and botocore's own text names the endpoint URL."""

    def unreachable(key: str, body: bytes, content_type: str) -> None:
        raise EndpointConnectionError(endpoint_url="http://s3.internal.example:9000")

    monkeypatch.setattr(storage, "put", unreachable)
    with pytest.raises(storage.StorageError) as raised:
        run(own_job(), demo_inputs())
    assert str(raised.value) == "The 3D model files could not be stored. Try again."


@pytest.mark.parametrize("mode", ["", "plan_error", "crash", "sleep", "no_manifest", "bad_manifest"])
def test_the_work_folder_is_removed_in_every_outcome__runner_contract(fake: Fake, settings, mode):
    settings.BLENDER_TIMEOUT_SECONDS = 2
    fake.mode(mode)
    try:
        run(own_job(), demo_inputs())
    except (WorkerFailed, ContractError):
        assert mode
    else:
        assert not mode
    assert fake.record()["inputs"]  # the worker did run, in a folder of its own
    assert fake.left_behind() == []


def test_the_work_folder_is_removed_when_storage_fails__runner_contract(fake: Fake, monkeypatch):
    monkeypatch.setattr(storage, "put", refuse)
    with pytest.raises(AssertionError):
        run(own_job(), demo_inputs())
    assert fake.left_behind() == []


def test_without_a_work_folder_setting_the_system_temp_folder_is_used(fake: Fake, settings):
    settings.BLENDER_WORK_DIR = ""
    run(own_job(), demo_inputs())
    in_dir = Path(fake.record()["argv"][-2])
    assert fake.work_root not in in_dir.parents
    assert not in_dir.parent.exists()
