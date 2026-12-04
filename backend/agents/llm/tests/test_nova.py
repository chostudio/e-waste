"""The Amazon Nova provider: what it sends to Bedrock's Converse API and how it reads the answer.

No test here calls a model. One test passes the request through the real boto3 client with botocore's Stubber,
which checks the request and the answer against the Converse API's own description (botocore 1.44).
"""

import json
from dataclasses import replace
from typing import Any

import pytest
from pydantic import ValidationError

from agents import llm
from agents.detector.run import Detection
from agents.llm import canonical, nova, providers
from jobs import demo

EXAMPLE = demo.recorded_output("detection_result")
BLOCKS = [llm.Text("frame 3, t=4.2s"), llm.Text("OCR table: no text was read.")]
NOVA_2_LITE = "global.amazon.nova-2-lite-v1:0"


def answer(output: Any = EXAMPLE, *, stop: str = "tool_use", tool: bool = True) -> dict[str, Any]:
    """A Converse response: the reasoning block Nova sends first, then the tool call that holds the answer."""
    content: list[dict[str, Any]] = [{"reasoningContent": {"reasoningText": {"text": "[REDACTED]"}}}]
    if tool:
        content.append({"toolUse": {"toolUseId": "tooluse_1", "name": nova.ANSWER_TOOL, "input": output}})
    return {
        "output": {"message": {"role": "assistant", "content": content}},
        "stopReason": stop,
        "usage": {"inputTokens": 1200, "outputTokens": 300, "totalTokens": 1500},
        "metrics": {"latencyMs": 900},
    }


class FakeBedrock:
    """Stands in for boto3's bedrock-runtime client: keeps each request and returns the next answer."""

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []

    def converse(self, **params: Any) -> dict[str, Any]:
        self.calls.append(params)
        return self.answers.pop(0)


@pytest.fixture
def fixtures(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    return tmp_path


def live(monkeypatch, settings, client: FakeBedrock, *, record: bool = False) -> None:
    settings.LLM_PROVIDER = "nova"
    settings.LLM_RECORD = record
    monkeypatch.setattr(nova, "make_client", lambda call: client)


def detector_call(settings, **changes: Any) -> llm.Call:
    settings.LLM_PROVIDER = "nova"
    return replace(llm.make_call("detector", BLOCKS, Detection), **changes)


def test_nova_gets_the_prompt_the_blocks_and_the_schema_as_one_forced_tool(fixtures, settings, monkeypatch):
    client = FakeBedrock(answer())
    live(monkeypatch, settings, client)
    output = llm.run("detector", BLOCKS, Detection)
    assert output == Detection.model_validate(EXAMPLE)
    (request,) = client.calls
    prompt = llm.load_prompt("detector")
    assert request["modelId"] == NOVA_2_LITE
    assert request["system"] == [{"text": prompt.system}]
    assert request["messages"] == [{"role": "user", "content": [{"text": block.text} for block in BLOCKS]}]
    assert request["inferenceConfig"] == {"maxTokens": prompt.max_tokens}
    (tool,) = request["toolConfig"]["tools"]
    assert tool["toolSpec"]["name"] == nova.ANSWER_TOOL
    assert request["toolConfig"]["toolChoice"] == {"tool": {"name": nova.ANSWER_TOOL}}
    schema = tool["toolSpec"]["inputSchema"]["json"]
    assert schema["type"] == "object"
    assert set(schema["required"]) == set(Detection.model_json_schema()["required"])


def test_the_tool_schema_has_no_references_left(settings):
    (tool,) = nova.converse_params(detector_call(settings))["toolConfig"]["tools"]
    schema = tool["toolSpec"]["inputSchema"]
    text = json.dumps(schema)
    assert "$ref" not in text and "$defs" not in text
    # What a reference pointed at stands in its place: a candidate's fields are inside the candidates list.
    assert "evidence" in json.dumps(schema["json"]["properties"]["candidates"])


def test_a_schema_that_refers_to_itself_is_refused():
    node = {"type": "object", "properties": {"child": {"$ref": "#/$defs/Node"}}}
    with pytest.raises(providers.LLMError, match="refers to itself"):
        nova.inlined({"$defs": {"Node": node}, "$ref": "#/$defs/Node"})


@pytest.mark.parametrize(
    ("effort", "reasoning"),
    [("low", "low"), ("medium", "medium"), ("high", "medium"), ("xhigh", "medium"), ("max", "medium")],
)
def test_reasoning_stops_at_medium_so_every_call_keeps_its_token_ceiling(settings, effort, reasoning):
    """Nova's "high" must be sent without maxTokens, and may then write far more than a call here allows."""
    call = detector_call(settings)
    params = nova.converse_params(replace(call, prompt=replace(call.prompt, effort=effort)))
    assert params["additionalModelRequestFields"] == {
        "reasoningConfig": {"type": "enabled", "maxReasoningEffort": reasoning}
    }
    assert params["inferenceConfig"] == {"maxTokens": call.prompt.max_tokens}


def test_an_image_goes_as_bytes_with_its_format_and_other_blocks_as_text(settings):
    blocks = (
        llm.Image("frame-1", lambda: b"\xff\xd8jpeg"),
        llm.Image("label-1", lambda: b"\x89PNG", media_type="image/png"),
        llm.Guide(101, 7, text="Step 1. Remove the lid."),
        llm.ToolOutput("ocr", {"frame": 3}, content="ST1000DM010"),
    )
    content = nova.converse_content(blocks)
    assert content[0] == {"image": {"format": "jpeg", "source": {"bytes": b"\xff\xd8jpeg"}}}
    assert content[1] == {"image": {"format": "png", "source": {"bytes": b"\x89PNG"}}}
    assert content[2] == {"text": "iFixit guide 101, revision 7:\nStep 1. Remove the lid."}
    assert content[3] == {"text": 'ocr {"frame":3}:\nST1000DM010'}


def test_an_image_nova_cannot_read_or_one_over_the_size_limit_is_refused():
    with pytest.raises(providers.LLMError, match="image/tiff"):
        nova.converse_content((llm.Image("scan", lambda: b"II*", media_type="image/tiff"),))
    with pytest.raises(providers.LLMError, match="the limit is"):
        nova.converse_content((llm.Image("big", lambda: bytes(providers.MAX_IMAGE_BYTES + 1)),))


def test_an_answer_that_does_not_validate_gets_one_repair_retry(fixtures, settings, monkeypatch):
    client = FakeBedrock(answer({"candidates": "none"}), answer())
    live(monkeypatch, settings, client)
    assert llm.run("detector", BLOCKS, Detection) == Detection.model_validate(EXAMPLE)
    first, second = client.calls
    extra = second["messages"][0]["content"][len(first["messages"][0]["content"]) :]
    assert len(extra) == 1 and "did not validate" in extra[0]["text"]
    assert second["messages"][0]["content"][: len(BLOCKS)] == first["messages"][0]["content"]


def test_a_second_answer_that_does_not_validate_is_an_error(fixtures, settings, monkeypatch):
    client = FakeBedrock(answer({"candidates": "none"}), answer({"candidates": "none"}))
    live(monkeypatch, settings, client)
    with pytest.raises(ValidationError):
        llm.run("detector", BLOCKS, Detection)
    assert len(client.calls) == 2


def test_a_list_that_arrives_as_a_string_is_read_and_costs_no_retry(fixtures, settings, monkeypatch):
    # What the first live Modeler call did (2026-11-28): a nested value came as a string, with Python's True.
    wrapped = EXAMPLE | {
        "candidates": json.dumps(EXAMPLE["candidates"]),
        "identifiers": json.dumps(EXAMPLE["identifiers"]).replace("true", "True"),
    }
    client = FakeBedrock(answer(wrapped))
    live(monkeypatch, settings, client)
    assert llm.run("detector", BLOCKS, Detection) == Detection.model_validate(EXAMPLE)
    assert len(client.calls) == 1


def test_only_what_the_schema_calls_an_object_or_a_list_is_read_from_a_string():
    schema = {
        "type": "object",
        "properties": {
            "note": {"type": "string"},
            "export": {"type": "object", "properties": {"glb": {"type": "boolean"}}},
            "tags": {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}]},
            "parts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"dims": {"type": "object"}, "id": {"type": "string"}},
                },
            },
            "later": {"type": "object"},
            "count": {"type": "array"},
        },
    }
    value = {
        "note": '{"glb": True}',
        "export": '{"glb": True, "thumbnail": true, "usdz": None}',
        "tags": '["None", "a \\"True\\" tag"]',
        "parts": [{"id": "[1]", "dims": '{"x": 1.5}'}],
        "later": "soon",
        "count": '{"a": 1}',
        "unknown": "[1]",
    }
    assert nova.unwrapped(value, schema) == {
        "note": '{"glb": True}',
        "export": {"glb": True, "thumbnail": True, "usdz": None},
        "tags": ["None", 'a "True" tag'],
        "parts": [{"id": "[1]", "dims": {"x": 1.5}}],
        "later": "soon",
        "count": '{"a": 1}',
        "unknown": "[1]",
    }


def test_a_value_of_another_type_than_the_schema_names_is_left_for_validation_to_judge():
    # A mutation run (2026-11-28) showed that nothing tested these: null for an optional object or list is
    # the common case, and reading it as a container would crash before validation could answer.
    part = {"type": "object", "properties": {"id": {"type": "string"}}}
    schema = {
        "type": "object",
        "properties": {
            "export": {"anyOf": [part, {"type": "null"}]},
            "parts": {"anyOf": [{"type": "array", "items": part}, {"type": "null"}]},
            "list_for_an_object": part,
            "object_for_a_list": {"type": "array", "items": part},
            "number_for_a_list": {"type": "array", "items": part},
        },
    }
    value = {
        "export": None,
        "parts": None,
        "list_for_an_object": [{"id": "a"}],
        "object_for_a_list": {"id": "a"},
        "number_for_a_list": 3,
    }
    assert nova.unwrapped(value, schema) == value


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (answer(stop="max_tokens", tool=False), "stop reason max_tokens"),
        (answer(stop="content_filtered", tool=False), "declined"),
        (answer(stop="guardrail_intervened", tool=False), "declined"),
        (answer(stop="end_turn", tool=False), "stop reason end_turn"),
        (answer(stop="tool_use", tool=False), "no answer"),
    ],
)
def test_a_response_without_an_answer_is_an_error_and_is_not_retried(
    fixtures, settings, monkeypatch, response, message
):
    client = FakeBedrock(response)
    live(monkeypatch, settings, client)
    with pytest.raises(providers.LLMError, match=message):
        llm.run("detector", BLOCKS, Detection)
    assert len(client.calls) == 1


def test_a_call_with_tools_is_refused_before_anything_is_sent(fixtures, settings, monkeypatch):
    client = FakeBedrock(answer())
    live(monkeypatch, settings, client)
    call = detector_call(settings, tools=({"name": "lookup"},))
    with pytest.raises(providers.LLMError, match="tools"):
        nova.call_model(call, Detection)
    assert client.calls == []


def test_recording_names_the_nova_model_and_its_token_counts(fixtures, settings, monkeypatch):
    live(monkeypatch, settings, FakeBedrock(answer()), record=True)
    with llm.recording():
        llm.run("detector", BLOCKS, Detection)
    key = llm.fixture_key("detector", BLOCKS, Detection)
    fixture = json.loads((fixtures / "detector" / f"{key}.json").read_text())
    assert fixture["response"] == EXAMPLE
    assert fixture["model_id"] == NOVA_2_LITE
    assert fixture["usage"] == {"input_tokens": 1200, "output_tokens": 300}
    assert "seeded" not in fixture


def test_the_request_and_the_answer_fit_the_converse_api_as_botocore_describes_it(settings):
    import boto3
    from botocore.stub import Stubber

    call = detector_call(settings, blocks=(*BLOCKS, llm.Image("frame-1", lambda: b"\xff\xd8jpeg")))
    params = nova.converse_params(call)
    client = boto3.client(
        "bedrock-runtime", region_name="us-west-2", aws_access_key_id="test", aws_secret_access_key="test"
    )
    with Stubber(client) as stubber:
        stubber.add_response("converse", answer(), expected_params=params)
        response = client.converse(**params)
        stubber.assert_no_pending_responses()
    assert nova.validated(call, response, Detection) == Detection.model_validate(EXAMPLE)


def test_nova_allows_the_teardown_32000_output_tokens__teardown_12_1(settings):
    settings.LLM_PROVIDER = "nova"
    call = replace(detector_call(settings), stage="teardown")
    assert nova.converse_params(call)["inferenceConfig"] == {"maxTokens": 32000}


def test_the_teardown_ceiling_does_not_move_the_replay_key__teardown_12_2(settings):
    call = detector_call(settings)
    teardown = replace(call, stage="teardown")
    assert llm.load_prompt("teardown").max_tokens == 16000
    assert canonical.canonical_request(teardown)["max_tokens"] == teardown.prompt.max_tokens
    key = canonical.request_key(canonical.canonical_request(teardown))
    assert key == canonical.request_key(canonical.canonical_request(replace(teardown, provider="replay")))


@pytest.mark.parametrize("stage", ["detector", "researcher", "ideator", "modeler", "manual", "safety"])
def test_every_other_stage_keeps_its_prompt_ceiling__teardown_12_3(settings, stage):
    call = replace(detector_call(settings), stage=stage)
    assert nova.converse_params(call)["inferenceConfig"] == {"maxTokens": call.prompt.max_tokens}
