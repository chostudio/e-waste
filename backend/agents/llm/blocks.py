"""What a stage puts in a model request, and the identity each piece is keyed by (llm-replay requirement 4).

Text is keyed by itself. Outside content is keyed by where it came from, never by its bytes or its text:

- a frame or label crop from the user's video: the video hash, the ffmpeg filter, the frame index, and for a
  crop its box (and whether it is the copy rotated 180 degrees);
- iFixit guide content: its (guideid, revisionid);
- the result of a tool call or code lookup: the tool name and its canonical arguments;
- any other image: the SHA-256 of its bytes.

So a frame re-encoded by another ffmpeg build, a reworded guide or a changed search result keeps its key, and
a new guide revision gets a new one. The bytes and the text still go to the model in a live call; they never
reach a key or a fixture. This module is pure: no Django, no SDK.
"""

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


def canonical_json(value: Any) -> str:
    """Provider-independent JSON: sorted keys, no spaces, text kept as UTF-8 instead of escapes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def frame_identity(
    video_sha256: str,
    ffmpeg_filter: str,
    frame: int,
    box: Sequence[int] | None = None,
    *,
    rotated_180: bool = False,
) -> str:
    """The identity of a frame (no box) or a label crop cut from it (with its box)."""
    identity: dict[str, Any] = {"video_sha256": video_sha256, "ffmpeg_filter": ffmpeg_filter, "frame": frame}
    if box is not None:
        identity["box"] = list(box)
    if rotated_180:
        identity["rotated_180"] = True
    return sha256_json(identity)


def bytes_identity(data: bytes) -> str:
    """The identity of an image that does not come from the user's video, such as a label photo."""
    return hashlib.sha256(data).hexdigest()


def tool_identity(tool: str, arguments: Mapping[str, Any]) -> str:
    """The identity of a tool call or lookup; also the name of its record in fixtures/tools/<tool>/."""
    return sha256_json({"tool": tool, "arguments": arguments})


@dataclass(frozen=True)
class Text:
    text: str


@dataclass(frozen=True)
class Image:
    """An image sent as base64. `load` reads its bytes, and only a live call runs it."""

    identity: str
    load: Callable[[], bytes] = field(compare=False, repr=False)
    media_type: str = "image/jpeg"


@dataclass(frozen=True)
class Guide:
    """iFixit guide content. `text` goes to the model in a live call; it is never keyed and never stored."""

    guideid: int
    revisionid: int
    text: str = field(default="", compare=False, repr=False)


@dataclass(frozen=True)
class ToolOutput:
    """The result of a tool call or lookup. `content` goes to the model in a live call and is never keyed."""

    tool: str
    arguments: Mapping[str, Any]
    content: str = field(default="", compare=False, repr=False)


Block = Text | Image | Guide | ToolOutput


def keyed(block: Block) -> dict[str, Any]:
    """The block as it appears in the canonical request: text as text, everything else by its identity."""
    match block:
        case Text(text=text):
            return {"type": "text", "text": text}
        case Image(identity=identity):
            return {"type": "image", "identity": identity}
        case Guide(guideid=guideid, revisionid=revisionid):
            return {"type": "ifixit_guide", "guideid": guideid, "revisionid": revisionid}
        case ToolOutput(tool=tool, arguments=arguments):
            return {"type": "tool_result", "identity": tool_identity(tool, arguments)}
