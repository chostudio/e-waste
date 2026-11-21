"""Shared by the model-layer tests: a network block, a stand-in SDK client and DetectionResult answers."""

import socket
import string
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from hypothesis import strategies as st
from pydantic import BaseModel, ValidationError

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
    """Stands in for the SDK client. messages.parse returns (or raises) the given answers in order and keeps
    the keyword arguments of every call."""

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
        client = self

        class Response:
            parsed_output = answer
            model = client.model_id
            stop_reason = client.stop_reason
            usage = Usage()

        return Response()


def validation_error() -> ValidationError:
    """The error messages.parse raises when the model's JSON does not fit the output model."""
    try:
        Detection.model_validate({"candidates": [], "label_found": True, "frames_used": []})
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
