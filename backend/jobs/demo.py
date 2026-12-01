"""What the demo-drive job replays: recorded stage outputs, recorded pause inputs and the baked model.

A stand-in stage stores a recorded output instead of running (docs/kiro-inputs/SLICE.md, S1). The outputs are
hand-written examples, not model answers; the status endpoint marks every such stage with `standin: true`.
"""

import json
from functools import cache
from importlib import import_module
from pathlib import Path
from typing import Any

from django.conf import settings

from agents import llm
from agents.tools.template_match import load_templates, match_template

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


def model_request(stage_name: str) -> llm.Call:
    """The model request a stage makes in the demo job (SLICE.md, S2).

    The demo job's inputs are its recorded artifacts, so the request depends only on the stage's code and
    prompt and on the files in fixtures/demo/. `seed_fixture` stores the example answer under its key.
    """
    from .pipeline import STAGES  # pipeline imports this module

    stage = import_module(f"agents.{stage_name}.run")
    inputs = {str(kind): recorded_output(kind) for kind in STAGES[stage_name].reads}
    return llm.make_call(stage_name, stage.prompt_inputs(demo_job(), inputs), stage.OUTPUT)


def demo_job() -> Job:
    """An unsaved Job as the demo's stages see it: replayed, with the template its confirm pause settles."""
    category = recorded_output("detection_result")["candidates"][confirmed_candidate()]["category"]
    templates = load_templates(settings.DATA_ROOT / "templates" / "categories")
    return Job(replay=True, template_category=match_template(category, templates).template_category or "none")


def confirmed_candidate() -> int:
    """The candidate the demo's recorded /confirm input picks."""
    return next(
        entry["body"]["candidate_index"] for entry in recorded_inputs() if entry["endpoint"] == "/confirm"
    )


def fixture_counts(job: Job) -> dict[str, int]:
    """How many model answers the job's stages replayed so far, and how many of those are seeded (S2).

    It sums what each stage stored when it finished (pipeline.run_stage keeps `fixtures` on the stage's
    entry, as llm.run reported it). It never recomputes a request: after a prompt or fixture change the demo
    request has another key, and a lookup would call an answer the job really replayed "not seeded". A seeded
    answer is hand-written, not the model's.
    """
    entries = [entry.get("fixtures", {}) for entry in job.stages.values()]
    return {
        "replayed": sum(entry.get("replayed", 0) for entry in entries),
        "seeded": sum(entry.get("seeded", 0) for entry in entries),
    }


def standin(stage_name: str, writes: tuple[str, ...]):
    """A runner with the signature of a real stage's `run(job, inputs)`."""

    def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
        if not job.replay:
            raise StageNotBuilt(f"stage {stage_name} is not built yet")
        return {kind: recorded_output(kind) for kind in writes}

    return run
