"""The Researcher stage: a DetectionResult in, one VerifiedProduct out (spec: .kiro/specs/researcher/).

Code searches, fetches pages and images and runs the FCC and UPC lookups (gather.py, with the tools of
agents/tools/web.py behind the SSRF guard). One model call then reads that evidence next to the user's frames
and answers with a verdict, four feature results and the sources it used. The model's answer is checked by the
generated VerifiedProduct model, which Verification extends with the rules of rules.py, then settled by code
(confidence, source details, stored image keys), then checked against the JSON Schema (contracts.md).

run(job, inputs) calls the tools and llm.run with replay=job.replay, so the demo job replays its fixture and
its tool records whatever LLM_PROVIDER says.
"""

import json
from contextvars import ContextVar
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any, Self

from django.conf import settings
from pydantic import model_validator

from agents import llm
from agents.llm.blocks import Block, Image
from agents.tools.media_files import INDEX_KEY
from contracts.verified_product_schema import VerifiedProduct
from jobs import storage
from jobs.models import Job, Kind
from jobs.validation import validate

from . import gather, label, request, rules
from .evidence import Evidence

STAGE = "researcher"

# What the model was shown in the call in progress. Most rules compare the answer with it, and the answer is
# validated inside llm.run, so run() sets this around that call. seed_fixture validates the example without
# it,
# and then only the rules that read the VerifiedProduct alone run.
_OFFERED: ContextVar[rules.Offered | None] = ContextVar("researcher_offered", default=None)


# The generated VerifiedProduct plus the Researcher's rules, so a live answer that breaks one gets the repair
# retry (llm-replay requirement 2) and a replayed one fails the stage. No docstring: Pydantic would put it in
# the output schema, which goes to the model and into the fixture key.
class Verification(VerifiedProduct):
    @model_validator(mode="after")
    def follow_the_rules(self) -> Self:
        found = rules.problems(
            self.model_dump(mode="json", by_alias=True, exclude_unset=True), _OFFERED.get()
        )
        if found:
            raise ValueError("; ".join(found))
        return self


OUTPUT = Verification


def media_index(job: Job) -> dict[str, Any] | None:
    """The media stage's index for this job, or None. Without one the model gets no frames to compare."""
    if job.replay:
        path = Path(settings.FIXTURES_ROOT) / "demo" / "media" / "media_index.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    try:
        return json.loads(storage.get(storage.job_prefix(job.id) + INDEX_KEY))
    except storage.NotFound:
        return None


def _loader(job: Job) -> request.Loader:
    """Where a frame named in the index is read from: the demo's recorded folder, or the job's storage."""
    if job.replay:
        folder = Path(settings.FIXTURES_ROOT) / "demo" / "media"
        return lambda key: (folder / key).read_bytes
    prefix = storage.job_prefix(job.id)
    return lambda key: partial(storage.get, prefix + key)


def _blocks(job: Job, detection: dict[str, Any]) -> tuple[list[Block], rules.Offered, Evidence]:
    """The user turn, what it offers the model to cite, and the evidence behind it.

    The Detector's answer first passes `label.prepare`: what OCR contradicts is not searched or looked up
    (identify requirement 2), and the user's typed model is checked against the OCR table.
    """
    index = media_index(job)
    ocr = (index or {}).get("ocr", [])
    detection = label.prepare(detection, ocr)
    evidence = gather.gather(detection, job_id=job.id, replay=job.replay, ocr=ocr)
    frames = request.frames(index, detection["frames_used"], _loader(job))
    offered = replace(evidence.offered, frames_sent=sum(isinstance(block, Image) for block in frames))
    return request.blocks(detection, evidence, frames), offered, evidence


def prompt_inputs(job: Job, inputs: dict[str, Any]) -> list[Block]:
    """The user turn of the Researcher's request."""
    return _blocks(job, inputs[Kind.DETECTION_RESULT])[0]


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    detection = inputs[Kind.DETECTION_RESULT]
    content, offered, _ = _blocks(job, detection)
    token = _OFFERED.set(offered)
    try:
        answer = llm.run(STAGE, content, Verification, replay=job.replay)
    finally:
        _OFFERED.reset(token)
    payload = rules.settle(answer.model_dump(mode="json", by_alias=True, exclude_unset=True), offered)
    validate(Kind.VERIFIED_PRODUCT, payload)
    return {Kind.VERIFIED_PRODUCT: payload}
