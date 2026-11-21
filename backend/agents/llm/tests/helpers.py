"""Shared by the model-layer tests: a network block, a stand-in SDK client and DetectionResult answers."""

import socket
import string
from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from hypothesis import strategies as st
from pydantic import BaseModel, TypeAdapter, ValidationError

from agents.detector.run import Detection
from contracts.detection_result_schema import Candidate, Identifier, Type


@contextmanager
def blocked_network() -> Iterator[None]:
    """Fail any attempt to resolve a host name or open an IP connection. Unix sockets stay open."""

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"a test tried to reach the network: {args[1:] or args}")

    real_connect, real_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def connect(sock: socket.socket, address: Any) -> Any:
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            refuse(sock, address)
        return real_connect(sock, address)

    def connect_ex(sock: socket.socket, address: Any) -> Any:
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            refuse(sock, address)
        return real_connect_ex(sock, address)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", connect)
        patch.setattr(socket.socket, "connect_ex", connect_ex)
        patch.setattr(socket, "getaddrinfo", refuse)
        yield


class Usage(BaseModel):
    input_tokens: int = 1200
    output_tokens: int = 300
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0


class FakeClient:
    """Stands in for the SDK client, and behaves as the SDK's messages.parse does (anthropic 2.12).

    Each answer is an output model (sent back as its JSON text), a raw string (the model's text, valid or not)
    or an exception to raise. Like the SDK, parse checks every text block against `output_format` when one is
    given and raises the ValidationError itself, whatever the stop reason; with no output_format the text is
    returned as it is and `parsed_output` is None. The keyword arguments of every call are kept."""

    def __init__(
        self, *answers: Any, model_id: str = "claude-sonnet-5-5", stop_reason: str = "end_turn"
    ) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []
        self.model_id = model_id
        self.stop_reason = stop_reason
        self.messages = self

    def parse(self, **params: Any) -> Any:
        self.calls.append(params)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, BaseModel):
            answer = answer.model_dump_json(by_alias=True, exclude_unset=True)
        output_format = params.get("output_format")
        if output_format is not None:
            TypeAdapter(output_format).validate_json(answer)
        client = self

        class Response:
            content = [SimpleNamespace(type="text", text=answer)]
            parsed_output = None
            model = client.model_id
            stop_reason = client.stop_reason
            usage = Usage()

        return Response()


INVALID_ANSWER = '{"candidates": [], "label_found": true, "frames_used": []}'


def validation_error() -> ValidationError:
    """The error the provider gets when it validates INVALID_ANSWER, text that does not fit the model."""
    try:
        Detection.model_validate_json(INVALID_ANSWER)
    except ValidationError as error:
        return error
    raise AssertionError("an empty candidate list should not validate")


words = st.text(alphabet=string.ascii_letters + string.digits + " -'", min_size=1, max_size=24)
frame_lists = st.lists(st.integers(0, 60), max_size=5)
identifier_values = st.text(alphabet=string.ascii_uppercase + string.digits + "-", min_size=1, max_size=12)


@st.composite
def detections(draw: st.DrawFn) -> Detection:
    """Answers that pass the Detector's output model, drawn from the generated contract classes."""
    identifiers = draw(
        st.lists(
            st.builds(
                Identifier,
                type=st.sampled_from(Type),
                value=identifier_values,
                frames=frame_lists,
                ocr_agrees=st.booleans(),
            ),
            max_size=3,
        )
    )
    with_identifiers = draw(st.booleans())
    values = [identifier.value for identifier in identifiers] if with_identifiers else []
    candidate = st.builds(
        Candidate,
        brand=st.none() | words,
        model=st.sampled_from([None, *values]),
        category=words.filter(str.strip),
        evidence=st.lists(words, min_size=1, max_size=3),
    )
    label_found = draw(st.booleans())
    fields: dict[str, Any] = {
        "candidates": draw(st.lists(candidate, min_size=1, max_size=3)),
        "label_found": label_found,
        "frames_used": draw(frame_lists),
    }
    if with_identifiers:
        fields["identifiers"] = identifiers
    if not label_found:
        fields["refilm_hint"] = draw(words.filter(str.strip))
    elif draw(st.booleans()):
        fields["refilm_hint"] = draw(st.none() | words)
    if draw(st.booleans()):
        fields["visible_condition"] = draw(st.none() | words)
    return Detection.model_validate(fields)


GUIDE_VOCABULARY = [
    "unscrew", "gasket", "bezel", "spudger", "adhesive", "ribbon", "clip", "latch", "tray", "prise", "hinge",
    "magnet", "platter", "actuator", "shroud", "grommet", "bracket", "flange", "socket", "solder", "plinth",
    "toggle", "ratchet", "lever", "nozzle", "washer", "rivet", "collar", "spindle", "gimbal", "wedge",
    "chassis", "baffle", "lanyard", "sleeve", "cradle", "armature", "cowling", "retainer", "stanchion",
]  # fmt: skip
FILLER_VOCABULARY = [
    "apple",
    "river",
    "blue",
    "quiet",
    "seven",
    "garden",
    "paper",
    "yellow",
    "window",
    "cloud",
]


@st.composite
def guide_lines(draw: st.DrawFn) -> list[list[str]]:
    """Guide lines of 8 to 14 words, all different, so no two places in a guide share a run."""
    words = draw(st.permutations(GUIDE_VOCABULARY))
    lines, start = [], 0
    for size in draw(st.lists(st.integers(8, 14), min_size=1, max_size=3)):
        if start + size > len(words):
            break
        lines.append(list(words[start : start + size]))
        start += size
    return lines or [list(words[:8])]
