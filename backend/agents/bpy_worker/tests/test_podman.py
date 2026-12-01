"""The `podman` runner against a fake Podman (docs/kiro-inputs/bpy-worker.md, "Runner contract").

Podman was not installed where this was written, so no test here starts a container. FakePodman is a small
HTTP server on a unix socket that answers the four libpod calls the runner makes and, on `wait`, runs the fake
worker on the two folders the "container" was given. The tests therefore prove what the runner sends and how
it reads each answer, not that Podman accepts it. The expected values are the Quadlet unit's
(deploy/vm/quadlet/worker-modeling.container) and the libpod API reference's.
"""

import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any

import pytest

from agents.bpy_worker import podman as podman_api
from agents.bpy_worker import runners
from agents.bpy_worker.errors import NoRunner, WorkerFailed
from agents.bpy_worker.run import run
from agents.bpy_worker.tests.conftest import FAKE_WORKER, demo_inputs, fake_environment
from jobs import storage
from jobs.models import Job
from jobs.tests.s3 import keys_under

pytestmark = pytest.mark.django_db

API = "/v4.0.0/libpod/containers"
IMAGE = "quay.io/example/e-waste-blender:prod"
CONTAINER = "c0ffee"


class FakePodman:
    """Answers create, start, wait and remove; `calls` keeps (method, path, JSON body) in order."""

    def __init__(self, folder: Path) -> None:
        self.path = str(folder / "podman.sock")
        self.calls: list[tuple[str, str, Any]] = []
        self.containers: dict[str, dict[str, Any]] = {}
        self.image_missing = False
        self.hangs = False
        # Seconds between making a container and answering the create call.
        self.create_takes = 0.0
        # What to answer instead of the usual, by call: "create", "start", "wait" or "remove".
        self.instead: dict[str, tuple[int, Any]] = {}
        self.closing = threading.Event()
        podman = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:
                pass

            def answer(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length)) if length else None
                status, payload = podman.answer(self.command, self.path, body)
                data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_POST = do_DELETE = answer

        class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
            daemon_threads = True

            def handle_error(self, request: Any, client_address: Any) -> None:
                pass  # a caller that gave up and hung up; the tests look at what the runner did next

        self.server = Server(self.path, Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.closing.set()
        self.server.shutdown()
        self.server.server_close()

    def answer(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        self.calls.append((method, path, body))
        target, _, action = path.removeprefix(API + "/").partition("/")
        action = "remove" if method == "DELETE" else action.partition("?")[0] or target
        if action in self.instead:
            return self.instead[action]
        if action == "remove":
            # By id or by name, as Podman takes either.
            wanted = target.removesuffix("?force=true")
            found = [key for key, spec in self.containers.items() if wanted in (key, spec.get("name"))]
            if not found:
                message = f"no container {wanted}"
                return 404, {"cause": "no such container", "message": message, "response": 404}
            for key in found:
                del self.containers[key]
            return 200, [{"Id": wanted}]
        if action == "create":
            if self.image_missing:
                message = f"{body['image']}: image not known"
                return 404, {"cause": "image not known", "message": message, "response": 404}
            self.containers[CONTAINER] = body
            # The container exists from here on, whether or not the caller still waits for the answer.
            self.closing.wait(self.create_takes)
            return 201, {"Id": CONTAINER, "Warnings": []}
        if action == "start":
            return 204, b""
        assert path.endswith("/wait?condition=exited"), path
        if self.hangs:
            self.closing.wait(30)
            return 200, b"137\n"
        command = [sys.executable, str(FAKE_WORKER), "--", *self.containers[target]["command"]]
        return 200, f"{subprocess.run(command, check=False).returncode}\n".encode()


@pytest.fixture
def podman(settings, monkeypatch, tmp_path) -> Iterator[FakePodman]:
    """BLENDER_RUNNER=podman, set up as the Quadlet unit does, with FakePodman behind the socket."""
    # Not under tmp_path: a unix socket path holds about 100 bytes, and pytest's folders are long.
    folder = Path(tempfile.mkdtemp(prefix="podman-"))
    fake = FakePodman(folder)
    (tmp_path / "models").mkdir()
    settings.BLENDER_RUNNER = "podman"
    settings.BLENDER_IMAGE = IMAGE
    settings.BLENDER_WORK_VOLUME = "models"
    settings.BLENDER_WORK_DIR = str(tmp_path / "models")
    settings.CONTAINER_HOST = f"unix://{fake.path}"
    settings.BLENDER_TIMEOUT_SECONDS = 60
    fake_environment(monkeypatch, tmp_path)
    yield fake
    fake.close()
    shutil.rmtree(folder)


def own_job() -> Job:
    return Job.objects.create()


def removal_of(job: Job) -> tuple[str, str, None]:
    """The call that removes the job's container, by the name the runner gave it."""
    return "DELETE", f"{API}/ewaste-blender-{job.id}?force=true", None


def test_one_container_runs_the_worker_on_the_shared_volume_and_is_removed__runner_contract(
    podman: FakePodman, tmp_path
):
    job = own_job()
    manifest = run(job, demo_inputs())["model_manifest"]
    name = f"ewaste-blender-{job.id}"
    in_dir, out_dir = podman.calls[1][2]["command"]
    assert podman.calls == [
        ("DELETE", f"{API}/{name}?force=true", None),
        (
            "POST",
            f"{API}/create",
            {
                "name": name,
                "image": IMAGE,
                "command": [in_dir, out_dir],
                "user": f"{os.getuid()}:{os.getgid()}",
                "volumes": [{"Name": "models", "Dest": str(tmp_path / "models")}],
                "netns": {"nsmode": "none"},
                "timeout": 120,
            },
        ),
        ("POST", f"{API}/{CONTAINER}/start", None),
        ("POST", f"{API}/{CONTAINER}/wait?condition=exited", None),
        # By name again, not by the id: see the test of a create that answers too late.
        ("DELETE", f"{API}/{name}?force=true", None),
    ]
    assert podman.containers == {}
    # Both folders lie in the volume, so the container sees them at the same paths.
    assert Path(in_dir).parent == Path(out_dir).parent
    assert Path(in_dir).parent.parent == tmp_path / "models"
    assert manifest["glb_key"] == f"jobs/{job.id}/model/model.glb"
    assert len(keys_under(storage.job_prefix(job.id))) == 4
    assert list((tmp_path / "models").iterdir()) == []


def test_a_container_left_by_a_killed_run_of_the_job_is_removed_first__runner_contract(podman: FakePodman):
    job = own_job()
    podman.containers[f"ewaste-blender-{job.id}"] = {"left": "behind"}
    run(job, demo_inputs())
    assert podman.containers == {}


def test_a_plan_the_worker_refuses_in_its_container_fails_with_the_part__bpy_worker_8(
    podman: FakePodman, monkeypatch, tmp_path
):
    monkeypatch.setenv("BLENDER_FAKE_MODE", "plan_error")
    job = own_job()
    with pytest.raises(WorkerFailed, match=r"past the envelope on z \(part lid\)") as raised:
        run(job, demo_inputs())
    assert raised.value.part == "lid"
    assert podman.calls[-1] == removal_of(job)
    assert keys_under(storage.job_prefix(job.id)) == []
    assert list((tmp_path / "models").iterdir()) == []


def test_a_container_that_overruns_is_removed_and_the_job_told__runner_contract(
    podman: FakePodman, settings, tmp_path
):
    settings.BLENDER_TIMEOUT_SECONDS = 2
    podman.hangs = True
    job = own_job()
    with pytest.raises(WorkerFailed, match="did not finish in 2 seconds"):
        run(job, demo_inputs())
    # force=true is what stops a container that still runs.
    assert podman.calls[-1] == removal_of(job)
    assert podman.containers == {}
    assert list((tmp_path / "models").iterdir()) == []


def test_a_create_that_answers_too_late_still_has_its_container_removed__runner_contract(
    podman: FakePodman, monkeypatch
):
    """Podman made the container, but this side gave up waiting for the answer: there is no id to remove
    it by, only the name the runner gave it."""
    monkeypatch.setattr(podman_api, "CALL_SECONDS", 1)
    podman.create_takes = 4
    job = own_job()
    with pytest.raises(WorkerFailed) as raised:
        run(job, demo_inputs())
    assert str(raised.value) == "Podman did not answer in time, so Blender was not run."
    assert podman.calls[-1] == removal_of(job)
    assert podman.containers == {}


def test_an_image_that_is_not_on_the_host_fails_the_job_and_podmans_reason_is_logged__runner_contract(
    podman: FakePodman, caplog
):
    """Podman's own text names the image, a registry and more: it goes to the log, not to Job.error."""
    podman.image_missing = True
    with pytest.raises(WorkerFailed) as raised:
        run(own_job(), demo_inputs())
    assert str(raised.value) == "Podman could not create the Blender container (HTTP 404)."
    assert f"{IMAGE}: image not known" in caplog.text
    # Nothing was started; the removal by name still follows, and finds nothing.
    assert [method for method, _, _ in podman.calls] == ["DELETE", "POST", "DELETE"]


REFUSED = {"cause": "oci runtime error", "message": "crun: executable file not found", "response": 500}


@pytest.mark.parametrize(
    ("call", "answer", "message", "logged"),
    [
        ("start", (500, REFUSED), "start the Blender container (HTTP 500).", "crun: executable file not"),
        ("wait", (500, REFUSED), "wait for the Blender container (HTTP 500).", "crun: executable file not"),
        ("wait", (200, b"exited\n"), "read the exit code of the Blender container (HTTP 200).", "exited"),
        ("create", (201, b"{}"), "read the id of the Blender container (HTTP 201).", "{}"),
        ("remove", (500, b"database is locked"), "remove the Blender container (HTTP 500).", "database is"),
    ],
)
def test_an_answer_podman_should_not_give_fails_the_stage_and_its_text_is_logged__runner_contract(
    podman: FakePodman, caplog, call, answer, message, logged
):
    podman.instead[call] = answer
    job = own_job()
    with pytest.raises(WorkerFailed) as raised:
        run(job, demo_inputs())
    assert str(raised.value) == "Podman could not " + message
    assert logged in caplog.text
    assert keys_under(storage.job_prefix(job.id)) == []
    if call in ("start", "wait"):
        assert podman.calls[-1] == removal_of(job)


def test_the_exit_code_is_read_as_text_or_as_a_json_string__runner_contract(podman: FakePodman):
    podman.instead["wait"] = (200, b'"3"\n')
    with pytest.raises(WorkerFailed, match="stopped with exit code 3 and left no error report"):
        run(own_job(), demo_inputs())


def test_a_model_is_kept_when_only_removing_its_container_fails__runner_contract(podman: FakePodman, caplog):
    job = own_job()
    real = podman.answer

    def answer(method: str, path: str, body: Any) -> tuple[int, Any]:
        # The removal after the run, not the one before it that clears a leftover.
        if method == "DELETE" and podman.containers:
            podman.calls.append((method, path, body))
            return 500, b"database is locked"
        return real(method, path, body)

    podman.answer = answer  # type: ignore[method-assign]
    manifest = run(job, demo_inputs())["model_manifest"]
    assert manifest["glb_key"] == f"jobs/{job.id}/model/model.glb"
    assert podman.calls[-1] == removal_of(job)
    assert f"ewaste-blender-{job.id}: the Blender container could not be removed" in caplog.text


def test_a_socket_that_is_not_there_fails_in_plain_words__runner_contract(podman: FakePodman, settings):
    settings.CONTAINER_HOST = "unix:///no/such/podman.sock"
    with pytest.raises(WorkerFailed) as raised:
        run(own_job(), demo_inputs())
    assert str(raised.value) == "Podman could not be reached, so Blender was not run."


@pytest.mark.parametrize(
    ("setting", "value", "message"),
    [
        ("BLENDER_IMAGE", "", "BLENDER_RUNNER is podman, and BLENDER_IMAGE must be set for it."),
        ("BLENDER_WORK_VOLUME", "", "BLENDER_RUNNER is podman, and BLENDER_WORK_VOLUME must be set for it."),
        (
            "CONTAINER_HOST",
            "tcp://10.1.2.3:8080",
            "CONTAINER_HOST must be a unix:// socket path for the podman runner.",
        ),
        (
            "BLENDER_WORK_DIR",
            "/no/such/folder",
            "BLENDER_RUNNER is podman, and its work folder (BLENDER_WORK_DIR) does not exist: the volume "
            "named by BLENDER_WORK_VOLUME must be mounted there.",
        ),
    ],
)
def test_a_podman_runner_that_is_half_configured_is_refused_before_anything_runs__runner_contract(
    podman: FakePodman, settings, caplog, setting, value, message
):
    """Each error names the setting to fix; what the operator wrote into it goes to the log only."""
    setattr(settings, setting, value)
    with pytest.raises(NoRunner) as raised:
        run(own_job(), demo_inputs())
    assert str(raised.value) == message
    assert not value or value in caplog.text
    assert podman.calls == []


def test_the_default_work_folder_is_where_the_quadlet_unit_mounts_the_volume():
    assert runners.PODMAN_WORK_DIR == "/work/models"
