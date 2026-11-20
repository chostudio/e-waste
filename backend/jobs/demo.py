"""What the demo-drive job replays: recorded stage outputs, recorded pause inputs and the baked model.

A stand-in stage stores a recorded output instead of running (docs/kiro-inputs/SLICE.md, S1). The outputs are
hand-written examples, not model answers; the status endpoint marks every such stage with `standin: true`.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

from django.conf import settings

from .models import Job


class StageNotBuilt(RuntimeError):
    """A stand-in stage was asked to run for a job that is not the demo."""


def _examples() -> Path:
    return settings.DATA_ROOT / "schemas" / "examples" / "hdd_demo"


def model_dir() -> Path:
    return settings.DATA_ROOT / "fixtures" / "demo" / "model"


def recorded_output(kind: str) -> Any:
    """The demo's recorded artifact of `kind`. The manifest is the one baked beside the model files."""
    path = model_dir() / "manifest.json" if kind == "model_manifest" else _examples() / f"{kind}.json"
    return json.loads(path.read_text())


@cache
def recorded_inputs() -> list[dict[str, Any]]:
    """The demo's pause inputs, in order, as {"endpoint", "body"} entries (orchestrator requirement 14)."""
    return json.loads((settings.DATA_ROOT / "fixtures" / "demo" / "inputs.json").read_text())


def standin(stage_name: str, writes: tuple[str, ...]):
    """A runner with the signature of a real stage's `run(job, inputs)`."""

    def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
        if not job.replay:
            raise StageNotBuilt(f"stage {stage_name} is not built yet")
        return {kind: recorded_output(kind) for kind in writes}

    return run
