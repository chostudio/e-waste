"""The stage table and the code that runs one stage of a job (orchestrator spec input, requirements 1, 2, 4).

A stage reads the latest artifacts named in `reads`, runs, and stores one artifact per kind in `writes`. Its
runner is `agents/<name>/run.py::run(job, inputs)`, which returns {kind: payload}; a stage listed in
settings.STAGE_STANDINS gets the stand-in from demo.py instead.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module
from typing import Any

from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings
from django.db import DatabaseError, transaction
from django_fsm import ConcurrentTransition

from agents import llm
from agents.tools.template_match import load_templates, match_template

from . import demo, storage
from .models import PAUSE_STATES, TERMINAL_STATES, Job, Kind, State

logger = logging.getLogger(__name__)

Runner = Callable[[Job, dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class Stage:
    name: str
    state: State
    reads: tuple[Kind, ...]
    writes: tuple[Kind, ...]
    may_write: tuple[Kind, ...] = ()
    queue: str = "default"


K = Kind
STAGES: dict[str, Stage] = {
    stage.name: stage
    for stage in (
        Stage("media", State.EXTRACTING_FRAMES, (), ()),
        Stage("detector", State.DETECTING, (), (K.DETECTION_RESULT,)),
        Stage(
            "researcher", State.RESEARCHING, (K.DETECTION_RESULT,), (K.VERIFIED_PRODUCT,), queue="research"
        ),
        Stage("teardown", State.TEARING_DOWN, (K.VERIFIED_PRODUCT,), (K.PARTS_LIST,)),
        Stage("safety", State.SAFETY_REVIEW, (K.PARTS_LIST,), (K.SAFETY_REPORT,), (K.DISPOSAL_HANDOFF,)),
        Stage(
            "ideator",
            State.IDEATING,
            (K.PARTS_LIST, K.SAFETY_REPORT, K.USER_INVENTORY),
            (K.BUILD_IDEAS,),
        ),
        Stage(
            "manual",
            State.WRITING_MANUAL,
            (K.PARTS_LIST, K.CHOSEN_BUILD, K.SAFETY_REPORT, K.USER_INVENTORY),
            (K.STEP_GRAPH,),
        ),
        Stage(
            "modeler",
            State.MODELING,
            (K.VERIFIED_PRODUCT, K.PARTS_LIST, K.STEP_GRAPH),
            (K.SCENE_PLAN,),
        ),
        Stage(
            "bpy_worker",
            State.MODELING,
            # The PartsList names the category template, and through it the dimension table the worker gets.
            (K.SCENE_PLAN, K.STEP_GRAPH, K.VERIFIED_PRODUCT, K.PARTS_LIST),
            (K.MODEL_MANIFEST,),
            queue="modeling",
        ),
    )
}

# Each automatic segment: its stages in order, and the state the job rests in when they are done.
SEGMENTS: dict[int, tuple[tuple[str, ...], State]] = {
    1: (("media", "detector", "researcher"), State.AWAITING_PRODUCT_CONFIRM),
    2: (("teardown", "safety", "ideator"), State.AWAITING_BUILD_CHOICE),
    3: (("manual", "modeler", "bpy_worker"), State.READY),
    # POST /identify: the user typed the model, so the Researcher runs again and the job rests where it was.
    4: (("researcher",), State.AWAITING_PRODUCT_CONFIRM),
}


class StageError(RuntimeError):
    """A stage could not run or returned something other than its contract."""


def runner_for(stage: Stage) -> Runner:
    if stage.name in settings.STAGE_STANDINS:
        return demo.standin(stage.name, stage.writes)
    return import_module(f"agents.{stage.name}.run").run


def _read_inputs(job: Job, stage: Stage) -> dict[str, Any]:
    inputs = {}
    for kind in stage.reads:
        artifact = job.latest(kind)
        if artifact is None:
            raise StageError(f"stage {stage.name} needs a {kind} artifact, and the job has none")
        inputs[str(kind)] = artifact.payload
    return inputs


def _check_kinds(stage: Stage, outputs: dict[str, Any]) -> None:
    missing = set(stage.writes) - set(outputs)
    extra = set(outputs) - set(stage.writes) - set(stage.may_write)
    if missing or extra:
        raise StageError(
            f"stage {stage.name} must write {_names(stage.writes)}; "
            f"missing {_names(missing)}, unexpected {_names(extra)}"
        )
    blocked = outputs.get(K.SAFETY_REPORT, {}).get("job_outcome") == "blocked"
    if blocked != (K.DISPOSAL_HANDOFF in outputs):
        raise StageError("a DisposalHandoff comes with a blocked SafetyReport, and only with one")


def _names(kinds) -> str:
    return ", ".join(sorted(str(kind) for kind in kinds)) or "nothing"


# What a running stage may change on its job.
STAGE_FIELDS = ("status", "stages", "error", "template_matches", "updated_at")


def _save(job: Job) -> bool:
    """Update the job row; False when there was nothing to update.

    A job that was deleted while its stage ran stays deleted. A job whose state changed meanwhile, such as one
    the watchdog moved to `failed`, keeps what the other side wrote. Only the fields a stage owns are written,
    so a field a request set while the stage ran (the ZIP code) is not put back to its old value.
    """
    try:
        job.save(force_update=True, update_fields=STAGE_FIELDS)
    except ConcurrentTransition:
        logger.warning("job %s changed state while its stage ran; this task's update is dropped", job.pk)
        return False
    except DatabaseError:
        if Job.objects.filter(pk=job.pk).exists():
            raise
        # The job was deleted while the stage ran: what the stage wrote under its prefix has no owner.
        try:
            storage.delete_prefix(storage.job_prefix(job.pk))
        except storage.ERRORS:
            logger.warning("job %s: could not remove the files of a deleted job; the sweep will", job.pk)
        return False
    return True


def _failure_text(exc: Exception) -> str:
    """What the client sees. The soft time limit's exception carries no text of its own."""
    if isinstance(exc, SoftTimeLimitExceeded):
        return "The stage ran out of time. Try again."
    return str(exc)


def run_stage(job_id: str, stage_name: str) -> None:
    """Run one stage: enter its state, store its artifacts, and end the job as `failed` on any error."""
    stage = STAGES[stage_name]
    job = Job.objects.filter(pk=job_id).first()
    # A waiting or finished job never moves because a task ran: only a pause endpoint leaves a pause state.
    if job is None or job.status in PAUSE_STATES | TERMINAL_STATES:
        return
    if job.status != stage.state:
        job.enter(stage.state)
    job.mark_stage(stage_name, "running", standin=stage_name in settings.STAGE_STANDINS)
    if not _save(job):
        return
    try:
        with llm.collect_replays() as replays:
            outputs = runner_for(stage)(job, _read_inputs(job, stage))
        _check_kinds(stage, outputs)
        with transaction.atomic():
            for kind, payload in outputs.items():
                job.add_artifact(kind, payload)
    except Exception as exc:  # noqa: BLE001 - whatever stops a stage, the job must end as failed, not hang
        logger.exception("job %s: stage %s failed", job_id, stage_name)
        job.mark_stage(stage_name, "failed")
        job.to_failed(error=_failure_text(exc))
        _save(job)
        return
    job.mark_stage(stage_name, "done")
    if replays:
        # What the stage read, kept as it was: the status document sums these and never recomputes a
        # request, which a later prompt or fixture change would make point at another file (SLICE.md, S2).
        seeded = sum(replay.seeded for replay in replays)
        job.stages[stage_name]["fixtures"] = {"replayed": len(replays), "seeded": seeded}
    if K.DISPOSAL_HANDOFF in outputs:
        job.to_blocked()
    _save(job)


def finish_segment(job_id: str, segment: int) -> None:
    """Move a job whose segment ran to the end into the segment's resting state."""
    job = Job.objects.filter(pk=job_id).first()
    if job is None or job.status in PAUSE_STATES | TERMINAL_STATES:
        return
    target = SEGMENTS[segment][1]
    if target == State.AWAITING_PRODUCT_CONFIRM:
        job.template_matches = template_matches(job)
    job.enter(target)
    _save(job)


def template_matches(job: Job) -> list[dict[str, Any]]:
    """The category-template match of each Detector candidate the confirm screen offers (at most 3)."""
    templates = load_templates(settings.DATA_ROOT / "templates" / "categories")
    labels = {template["category"]: template["label"] for template in templates}
    detection = job.latest(K.DETECTION_RESULT)
    candidates = detection.payload["candidates"] if detection else []
    matches = []
    for index, candidate in enumerate(candidates):
        found = match_template(candidate["category"], templates)
        matches.append(
            {
                "candidate_index": index,
                "category": candidate["category"],
                "match": found.match,
                "template_category": found.template_category,
                "options": [{"category": name, "label": labels[name]} for name in found.options],
            }
        )
    return matches
