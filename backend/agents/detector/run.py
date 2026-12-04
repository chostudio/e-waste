"""The Detector stage: frames, label crops and an OCR table in, one DetectionResult out (detector spec input).

run(job, inputs) asks the model through llm.run with replay=job.replay, so the demo job replays its fixture
whatever LLM_PROVIDER says. The answer is checked twice (contracts.md): by the generated Pydantic model, which
Detection extends with the rules of rules.py, and then, after rules.settle, against the JSON Schema.
"""

import json
from functools import partial
from pathlib import Path
from typing import Any, Self

from django.conf import settings
from pydantic import model_validator

from agents import llm
from agents.llm.blocks import Block
from agents.tools.media_files import INDEX_KEY
from contracts.detection_result_schema import DetectionResult
from jobs import storage
from jobs.models import Job, Kind
from jobs.validation import validate

from . import request, rules

STAGE = "detector"


class MediaNotReady(RuntimeError):
    """The Detector ran for a job that has no frames to read."""


# The generated DetectionResult plus the Detector's rules, so a live answer that breaks one gets the repair
# retry (llm-replay requirement 2) and a replayed one fails the stage. No docstring: Pydantic would put it in
# the output schema, which goes to the model and into the fixture key.
class Detection(DetectionResult):
    @model_validator(mode="after")
    def follow_the_rules(self) -> Self:
        found = rules.problems(self.model_dump(mode="json", by_alias=True))
        if found:
            raise ValueError("; ".join(found))
        return self


# The output model that seed_fixture and the status document use to compute this stage's fixture key.
OUTPUT = Detection


def media_dir() -> Path:
    return Path(settings.FIXTURES_ROOT) / "demo" / "media"


def media_index(job: Job) -> dict[str, Any] | None:
    """The media stage's index for this job, or None when there is none.

    A replay job reads the demo's recorded index in fixtures/demo/media/ (media requirement 9). Until the demo
    video is filmed that folder does not exist, and the rule is: no index means an empty frame list, an empty
    crop list and an empty OCR table. The demo job's canonical request is then still well defined (a user turn
    that says nothing was extracted), and `seed_fixture detector` stores the example answer under it.
    Recording the demo media changes the request, so its fixture must then be seeded or recorded again.
    """
    if not job.replay:
        try:
            return json.loads(storage.get(storage.job_prefix(job.id) + INDEX_KEY))
        except storage.NotFound:
            raise MediaNotReady("the media stage stored no frame index for this job") from None
    path = media_dir() / "media_index.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _loader(job: Job) -> request.Loader:
    """Where an image named in the index is read from: the demo's recorded folder, or the job's storage."""
    if job.replay:
        return request.local_loader(media_dir())
    prefix = storage.job_prefix(job.id)
    return lambda key: partial(storage.get, prefix + key)


def _blocks(job: Job, index: dict[str, Any] | None) -> list[Block]:
    return request.blocks(index, _loader(job))


def prompt_inputs(job: Job, inputs: dict[str, Any]) -> list[Block]:
    """The user turn of the Detector's request. The Detector reads no artifact, so `inputs` is empty."""
    return _blocks(job, media_index(job))


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    index = media_index(job)
    answer = llm.run(STAGE, _blocks(job, index), Detection, replay=job.replay)
    ocr_texts = [row["text"] for row in request.ocr_rows(index)]
    payload = rules.settle(
        answer.model_dump(mode="json", by_alias=True, exclude_unset=True),
        ocr_texts,
        replay=job.replay,
        known_frames=() if job.replay else [frame["index"] for frame in (index or {}).get("frames", [])],
    )
    validate(Kind.DETECTION_RESULT, payload)
    return {Kind.DETECTION_RESULT: payload}
