"""The one function every model stage calls: llm.run(stage, inputs, output_model, *, replay=False).

`inputs` is the user turn as blocks (blocks.py); the system prompt and the model settings come from the
stage's prompt.md (canonical.parse_prompt). The provider is settings.LLM_PROVIDER: bedrock, anthropic or
replay (llm-replay requirement 1). Replay mode, which is LLM_PROVIDER=replay or replay=True, returns the
answer stored under the request's fixture key and calls nothing (5). A job's run.py passes
replay=job.replay, so a replay job replays whatever LLM_PROVIDER says and never records (11). A live call
records its fixture only when LLM_RECORD=1 and the call runs inside `recording()` (6): a stage's run.py never
enters it, so a job cannot record the OCR text of a user's frames; the `record_stage` command does. The
fixture is checked first: it stores no iFixit text (8).

One llm.run call stores one fixture: the answer that passed validation, after the repair retry if there was
one.
"""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from pydantic import BaseModel

from . import providers, store
from .blocks import Block, Guide, Image, Text, ToolOutput, bytes_identity, frame_identity, tool_identity
from .canonical import Call, Prompt, PromptError, TooManyImages, canonical_request, parse_prompt, request_key
from .guard import IFIXIT_TOOLS, IfixitTextError, refuse_ifixit_text
from .providers import LLMError
from .store import FixtureExists, MissingFixture, is_seeded

__all__ = [
    "Block",
    "Call",
    "FixtureExists",
    "Guide",
    "IfixitTextError",
    "Image",
    "LLMError",
    "MissingFixture",
    "PromptError",
    "Replayed",
    "Text",
    "TooManyImages",
    "ToolOutput",
    "bytes_identity",
    "call_key",
    "calls_model",
    "collect_replays",
    "fixture_key",
    "frame_identity",
    "is_seeded",
    "make_call",
    "recording",
    "recording_enabled",
    "run",
    "seed",
    "tool_identity",
]

AGENTS_DIR = Path(__file__).resolve().parent.parent


def prompt_path(stage: str) -> Path:
    return AGENTS_DIR / stage / "prompt.md"


def calls_model(stage: str) -> bool:
    """A stage calls a model when its package has a prompt.md."""
    return prompt_path(stage).is_file()


def load_prompt(stage: str) -> Prompt:
    prompt = parse_prompt(prompt_path(stage).read_text(encoding="utf-8"))
    if prompt.model not in providers.MODEL_IDS:
        raise PromptError(f"{prompt_path(stage)}: model is one of {', '.join(providers.MODEL_IDS)}")
    return prompt


def bedrock_stand_ins() -> dict[str, str]:
    """settings.BEDROCK_MODEL_IDS as {logical model name: Bedrock model id}."""
    stand_ins: dict[str, str] = {}
    for pair in settings.BEDROCK_MODEL_IDS.split(","):
        name, equals, model_id = (part.strip() for part in pair.partition("="))
        if not pair.strip():
            continue
        if not (equals and model_id) or name not in providers.MODEL_IDS:
            known = ", ".join(providers.MODEL_IDS)
            raise ImproperlyConfigured(
                f"BEDROCK_MODEL_IDS holds name=id pairs with a name from {known}; it has {pair.strip()!r}"
            )
        stand_ins[name] = model_id
    return stand_ins


def make_call(stage: str, inputs: Iterable[Block], output_model: type[BaseModel]) -> Call:
    prompt = load_prompt(stage)
    provider = settings.LLM_PROVIDER
    model_id = bedrock_stand_ins().get(prompt.model, "") if provider == "bedrock" else ""
    return Call(
        stage=stage,
        prompt=prompt,
        blocks=tuple(inputs),
        output_schema=output_model.model_json_schema(),
        provider=provider,
        region=settings.AWS_REGION,
        requested_at=datetime.now(UTC),
        model_id=model_id,
        api_version=settings.BEDROCK_STANDIN_API_VERSION if model_id else "",
    )


def call_key(call: Call) -> str:
    return request_key(canonical_request(call))


def fixture_key(stage: str, inputs: Iterable[Block], output_model: type[BaseModel]) -> str:
    """The key of the fixture that llm.run replays for these arguments."""
    return call_key(make_call(stage, inputs, output_model))


def _fixture(call: Call, request: dict[str, Any], response: Any, **fields: Any) -> dict[str, Any]:
    return {
        "stage": call.stage,
        "key": request_key(request),
        "prompt_version": call.prompt.version,
        "request": request,
        "response": response,
        "model_id": None,
        "usage": None,
    } | fields


@dataclass(frozen=True)
class Replayed:
    """One answer that llm.run replayed: whether its fixture was seeded (hand-written, not the model's)."""

    seeded: bool


_replays: ContextVar[list[Replayed] | None] = ContextVar("llm_replays", default=None)


@contextmanager
def collect_replays() -> Iterator[list[Replayed]]:
    """Collect what each replayed llm.run call inside the block read, in order. The job runner uses it to
    store, per stage, how many of its answers were replayed and how many of those were seeded."""
    seen: list[Replayed] = []
    token = _replays.set(seen)
    try:
        yield seen
    finally:
        _replays.reset(token)


_recording: ContextVar[bool] = ContextVar("llm_recording", default=False)


@contextmanager
def recording() -> Iterator[None]:
    """Mark the calls inside the block as ones that may be recorded. A fixture or a tool record is still
    written only when LLM_RECORD=1. Only a management command or a test enters it: a stage's run.py never
    does, so a job on a user's video cannot record, because its request holds what OCR read from the user's
    frames (serials, IMEIs, MAC addresses), whatever the environment says (requirements 6 and 11)."""
    token = _recording.set(True)
    try:
        yield
    finally:
        _recording.reset(token)


def recording_enabled() -> bool:
    """Whether a live call or a tool may write a record now: LLM_RECORD=1 and inside `recording()`."""
    return bool(settings.LLM_RECORD) and _recording.get()


def ifixit_texts(blocks: Iterable[Block]) -> list[str]:
    """The iFixit text a request carries: guide text, and the content of an iFixit tool result."""
    return [
        block.text if isinstance(block, Guide) else block.content
        for block in blocks
        if isinstance(block, Guide) or (isinstance(block, ToolOutput) and block.tool in IFIXIT_TOOLS)
    ]


def run[M: BaseModel](
    stage: str, inputs: Iterable[Block], output_model: type[M], *, replay: bool = False
) -> M:
    """Ask the model, or replay the stored answer.

    A live call is recorded only when LLM_RECORD=1 and the call runs inside `recording()` (see there).
    """
    call = make_call(stage, inputs, output_model)
    request = canonical_request(call)
    key = request_key(request)
    if replay or call.provider == "replay":
        fixture = store.read_fixture(stage, key)
        output = output_model.model_validate(fixture["response"])
        replays = _replays.get()
        if replays is not None:
            replays.append(Replayed(seeded=fixture.get("seeded") is True))
        return output
    if call.provider not in providers.LIVE:
        raise ImproperlyConfigured(
            f"LLM_PROVIDER is bedrock, anthropic, nova or replay, not {call.provider!r}"
        )
    answer = providers.call_model(call, output_model)
    if recording_enabled():
        response = answer.output.model_dump(mode="json", by_alias=True, exclude_unset=True)
        recorded_at = call.requested_at.isoformat() if call.requested_at else None
        fixture = _fixture(
            call, request, response, model_id=answer.model_id, usage=answer.usage, recorded_at=recorded_at
        )
        # The stored request holds our own words and identities, so the guard reads the rest: the response and
        # its metadata (requirement 8).
        stored = {name: value for name, value in fixture.items() if name != "request"}
        refuse_ifixit_text(stored, ifixit_texts(call.blocks), what=f"the fixture of stage {stage}")
        store.write_fixture(stage, key, fixture)
    return answer.output


def seed(call: Call, response: dict[str, Any]) -> Path:
    """Store a hand-written answer for `call`, marked seeded: it is not a model's answer (SLICE.md, S2)."""
    request = canonical_request(call)
    fixture = _fixture(call, request, response, seeded=True)
    return store.write_fixture(call.stage, fixture["key"], fixture)
