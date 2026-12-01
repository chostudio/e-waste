"""Fixtures of the bpy worker stage tests: a mocked bucket, no network, a fake worker in place of Blender."""

import json
import os
import shlex
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from agents.llm.tests.helpers import blocked_network
from jobs import demo
from jobs.models import Job, State
from jobs.pipeline import STAGES
from jobs.tests.s3 import mocked_bucket

FAKE_WORKER = Path(__file__).with_name("fake_worker.py")


@pytest.fixture(autouse=True)
def s3(settings) -> Iterator[None]:
    """Every test gets an empty mocked bucket, and none may reach the network (unix sockets stay open)."""
    with mocked_bucket(settings), blocked_network():
        yield


def demo_inputs() -> dict[str, Any]:
    """What the stage reads, as the demo's example chain has it: a fresh copy each time."""
    return {str(kind): demo.recorded_output(kind) for kind in STAGES["bpy_worker"].reads}


def modeling_job() -> Job:
    """A job of the user's own, not the demo, as the Modeler leaves it: every artifact the stage reads."""
    job = Job.objects.create(status=State.MODELING, template_category="hdd_35")
    for kind, payload in demo_inputs().items():
        job.add_artifact(kind, payload)
    return job


@dataclass
class Fake:
    """The fake worker as the `local` runner starts it, and what it saw."""

    work_root: Path
    record_path: Path
    monkeypatch: pytest.MonkeyPatch

    def mode(self, name: str) -> None:
        self.monkeypatch.setenv("BLENDER_FAKE_MODE", name)

    def refuses(self, report: Any) -> None:
        """Make the worker refuse the plan and leave `report` as its error.json."""
        self.mode("plan_error")
        self.monkeypatch.setenv("BLENDER_FAKE_ERROR", json.dumps(report))

    def record(self) -> dict[str, Any]:
        return json.loads(self.record_path.read_text())

    def left_behind(self) -> list[str]:
        """What is still in the folder the stage makes its work folders in."""
        return sorted(path.name for path in self.work_root.iterdir())

    def still_running(self, seconds: float = 10) -> list[int]:
        """Which of the processes a `sleep` run started (the worker and its child) are alive after a kill
        had `seconds` to arrive. A killed child of a dead parent takes a moment to disappear."""
        pids = self.record()["pids"]
        deadline = time.monotonic() + seconds
        while any(map(alive, pids)) and time.monotonic() < deadline:
            time.sleep(0.05)
        return [pid for pid in pids if alive(pid)]


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def fake_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Tell the fake worker where the baked model is and where to write what it was given."""
    record = tmp_path / "record.json"
    monkeypatch.setenv("BLENDER_FAKE_MODEL", str(demo.model_dir()))
    monkeypatch.setenv("BLENDER_FAKE_RECORD", str(record))
    monkeypatch.delenv("BLENDER_FAKE_MODE", raising=False)
    monkeypatch.delenv("BLENDER_FAKE_ERROR", raising=False)
    return record


@pytest.fixture
def fake(settings, monkeypatch, tmp_path) -> Fake:
    """BLENDER_RUNNER=local with the fake worker as the command, and a work folder the test can look into."""
    work_root = tmp_path / "work"
    work_root.mkdir()
    settings.BLENDER_RUNNER = "local"
    settings.BLENDER_COMMAND = f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE_WORKER))} --"
    settings.BLENDER_WORK_DIR = str(work_root)
    settings.BLENDER_TIMEOUT_SECONDS = 60
    return Fake(work_root, fake_environment(monkeypatch, tmp_path), monkeypatch)
