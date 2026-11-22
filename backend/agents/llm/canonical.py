"""The canonical request of a model call and its fixture key (llm-replay requirement 4).

The canonical request is provider-independent JSON with sorted keys. It holds the stage and the prompt
version; the logical model name, the effort and thinking settings and max_tokens; the system prompt; the tool
definitions and the output schema; and the messages, with outside content replaced by its identity
(blocks.py). It leaves out the provider, its region, auth and the time of the call. The fixture key is the
SHA-256 of that JSON. This module is pure: no Django, no SDK.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .blocks import Block, Image, keyed, sha256_json

# Image blocks in one request: Bedrock's limit, and above it a stricter image size rule applies (tech.md).
MAX_IMAGE_BLOCKS = 20
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# The 5.5 models think adaptively and reject a fixed thinking budget; "adaptive" is the one setting there is.
THINKING = ("adaptive",)


class PromptError(ValueError):
    """A prompt.md whose front matter is missing a setting or holds one this module does not know."""


class TooManyImages(ValueError):
    """A request with more image blocks than one request may carry."""


@dataclass(frozen=True)
class Prompt:
    """A stage's prompt.md: its settings from the front matter and the system prompt below it."""

    version: int
    model: str  # the logical name, such as "sonnet-5.5"; providers.MODEL_IDS maps it to each provider's id
    effort: str
    thinking: str
    max_tokens: int
    system: str


SETTINGS = {"version": int, "model": str, "effort": str, "thinking": str, "max_tokens": int}


def parse_prompt(text: str) -> Prompt:
    """Read a prompt.md: a `---` line, one `name: value` line per setting, a `---` line, the system prompt."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        raise PromptError("a prompt.md starts with its settings between two --- lines")
    end = lines.index("---", 1)
    found: dict[str, Any] = {}
    for line in lines[1:end]:
        name, colon, value = (part.strip() for part in line.partition(":"))
        if not colon or name not in SETTINGS or name in found:
            raise PromptError(f"unexpected settings line {line!r}; the settings are {', '.join(SETTINGS)}")
        try:
            found[name] = SETTINGS[name](value)
        except ValueError as error:
            raise PromptError(f"{name} must be a whole number, not {value!r}") from error
    missing = [name for name in SETTINGS if name not in found]
    if missing:
        raise PromptError(f"the settings lack {', '.join(missing)}")
    if found["effort"] not in EFFORTS or found["thinking"] not in THINKING:
        raise PromptError(f"effort is one of {EFFORTS} and thinking one of {THINKING}")
    return Prompt(system="\n".join(lines[end + 1 :]).strip(), **found)


@dataclass(frozen=True)
class Call:
    """One model request. Only the keyed fields reach the canonical request."""

    stage: str
    prompt: Prompt
    blocks: tuple[Block, ...]
    output_schema: Mapping[str, Any]
    tools: tuple[Mapping[str, Any], ...] = ()
    # Not keyed: which provider serves the call, in which region, and when.
    provider: str = "replay"
    region: str = ""
    requested_at: datetime | None = None
    # Not keyed either: a stand-in for the prompt's model on this provider, and the API version sent with it
    # (settings.BEDROCK_MODEL_IDS). Empty: the model the prompt names, at the SDK's own API version.
    model_id: str = ""
    api_version: str = ""


def canonical_request(call: Call) -> dict[str, Any]:
    images = sum(isinstance(block, Image) for block in call.blocks)
    if images > MAX_IMAGE_BLOCKS:
        raise TooManyImages(
            f"stage {call.stage} sends {images} images; one request carries at most {MAX_IMAGE_BLOCKS}"
        )
    prompt = call.prompt
    return {
        "stage": call.stage,
        "prompt_version": prompt.version,
        "model": prompt.model,
        "effort": prompt.effort,
        "thinking": prompt.thinking,
        "max_tokens": prompt.max_tokens,
        "system": prompt.system,
        "tools": [dict(tool) for tool in call.tools],
        "output_schema": dict(call.output_schema),
        "messages": [{"role": "user", "content": [keyed(block) for block in call.blocks]}],
    }


def request_key(request: Mapping[str, Any]) -> str:
    """The fixture key: the SHA-256 of the canonical request's JSON."""
    return sha256_json(request)
