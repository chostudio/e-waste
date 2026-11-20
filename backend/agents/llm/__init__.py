"""The one function every model stage calls: llm.run(stage, inputs, output_model, *, replay=False).

`inputs` is the user turn as blocks (blocks.py); the system prompt and the model settings come from the
stage's prompt.md (canonical.parse_prompt). The provider is settings.LLM_PROVIDER: bedrock, anthropic or
replay (llm-replay requirement 1). Replay mode, which is LLM_PROVIDER=replay or replay=True, returns the
answer stored under the request's fixture key and calls nothing (5). A job's run.py passes
replay=job.replay, so a replay job replays whatever LLM_PROVIDER says and never records (11). A live call
records its fixture when LLM_RECORD=1 (6), after checking that the fixture stores no iFixit text (8).

One llm.run call stores one fixture: the answer that passed validation, after the repair retry if there was
one.
"""

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from pydantic import BaseModel

from . import providers, store
from .blocks import Block, Guide, Image, Text, ToolOutput, bytes_identity, frame_identity, tool_identity
from .canonical import Call, Prompt, PromptError, TooManyImages, canonical_request, parse_prompt, request_key
from .guard import IfixitTextError, refuse_ifixit_text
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
    "Text",
    "TooManyImages",
    "ToolOutput",
    "bytes_identity",
    "call_key",
    "calls_model",
    "fixture_key",
    "frame_identity",
    "is_seeded",
    "make_call",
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


def make_call(stage: str, inputs: Iterable[Block], output_model: type[BaseModel]) -> Call:
    return Call(
        stage=stage,
        prompt=load_prompt(stage),
        blocks=tuple(inputs),
        output_schema=output_model.model_json_schema(),
        provider=settings.LLM_PROVIDER,
        region=settings.AWS_REGION,
        requested_at=datetime.now(UTC),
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


def run[M: BaseModel](
    stage: str, inputs: Iterable[Block], output_model: type[M], *, replay: bool = False
) -> M:
    call = make_call(stage, inputs, output_model)
    request = canonical_request(call)
    key = request_key(request)
    if replay or call.provider == "replay":
        return output_model.model_validate(store.read_fixture(stage, key)["response"])
    if call.provider not in providers.LIVE:
        raise ImproperlyConfigured(f"LLM_PROVIDER is bedrock, anthropic or replay, not {call.provider!r}")
    answer = providers.call_model(call, output_model)
    if settings.LLM_RECORD:
        response = answer.output.model_dump(mode="json", by_alias=True, exclude_unset=True)
        recorded_at = call.requested_at.isoformat() if call.requested_at else None
        fixture = _fixture(
            call, request, response, model_id=answer.model_id, usage=answer.usage, recorded_at=recorded_at
        )
        guide_texts = [block.text for block in call.blocks if isinstance(block, Guide)]
        refuse_ifixit_text(fixture, guide_texts, what=f"the fixture of stage {stage}")
        store.write_fixture(stage, key, fixture)
    return answer.output


def seed(call: Call, response: dict[str, Any]) -> Path:
    """Store a hand-written answer for `call`, marked seeded: it is not a model's answer (SLICE.md, S2)."""
    request = canonical_request(call)
    fixture = _fixture(call, request, response, seeded=True)
    return store.write_fixture(call.stage, fixture["key"], fixture)
