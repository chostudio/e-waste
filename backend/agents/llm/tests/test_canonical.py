"""The canonical request and its fixture key (llm-replay requirement 4 and its properties)."""

import hashlib
from dataclasses import replace
from datetime import UTC

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agents.llm.blocks import Guide, Image, Text, ToolOutput, bytes_identity, frame_identity
from agents.llm.canonical import (
    EFFORTS,
    MAX_IMAGE_BLOCKS,
    Call,
    Prompt,
    PromptError,
    TooManyImages,
    canonical_request,
    parse_prompt,
    request_key,
)
from agents.llm.providers import MODEL_IDS, api_params
from contracts.detection_result_schema import DetectionResult
from contracts.parts_list_schema import PartsList
from contracts.step_graph_schema import StepGraph

SCHEMAS = [model.model_json_schema() for model in (DetectionResult, PartsList, StepGraph)]


def key(call: Call) -> str:
    return request_key(canonical_request(call))


def no_bytes() -> bytes:
    return b"\xff\xd8 a frame"


prompts = st.builds(
    Prompt,
    version=st.integers(1, 9),
    model=st.sampled_from(sorted(MODEL_IDS)),
    effort=st.sampled_from(EFFORTS),
    thinking=st.just("adaptive"),
    max_tokens=st.integers(1000, 64000),
    system=st.text(max_size=200),
)
identities = st.text(alphabet="0123456789abcdef", min_size=64, max_size=64)
images = st.builds(Image, identity=identities, load=st.just(no_bytes))
texts = st.builds(Text, st.text(max_size=60))
guides = st.builds(Guide, guideid=st.integers(1, 10**6), revisionid=st.integers(1, 10**6), text=st.text())
arguments = st.dictionaries(st.text(max_size=8), st.text(max_size=8) | st.integers(), max_size=3)
tool_outputs = st.builds(
    ToolOutput,
    tool=st.sampled_from(["search", "fetch_page", "fcc_lookup"]),
    arguments=arguments,
    content=st.text(),
)
tool_definitions = st.fixed_dictionaries(
    {
        "name": st.sampled_from(["search", "fetch_page", "fetch_image"]),
        "description": st.text(max_size=30),
        "input_schema": st.just({"type": "object", "properties": {"query": {"type": "string"}}}),
    }
)
calls = st.builds(
    Call,
    stage=st.sampled_from(["detector", "teardown", "manual"]),
    prompt=prompts,
    blocks=st.lists(texts | images | guides | tool_outputs, max_size=12).map(tuple),
    output_schema=st.sampled_from(SCHEMAS),
    tools=st.lists(tool_definitions, max_size=2).map(tuple),
    provider=st.sampled_from(["bedrock", "anthropic", "replay"]),
    region=st.sampled_from(["", "us-west-2", "us-east-1"]),
    requested_at=st.none() | st.datetimes(timezones=st.just(UTC)),
)


def reversed_keys(value):
    """The same JSON value with every object's keys inserted in reverse order."""
    if isinstance(value, dict):
        return {name: reversed_keys(value[name]) for name in reversed(list(value))}
    if isinstance(value, list):
        return [reversed_keys(item) for item in value]
    return value


# Properties


@given(call=calls)
def test_the_canonical_request_is_the_same_for_every_provider__llm_replay_4(call):
    providers = ("bedrock", "anthropic", "replay")
    requests = [canonical_request(replace(call, provider=name)) for name in providers]
    assert requests[0] == requests[1] == requests[2]
    # The live requests differ only in the provider's own model id.
    bedrock = api_params(replace(call, provider="bedrock"), DetectionResult)
    first_party = api_params(replace(call, provider="anthropic"), DetectionResult)
    assert bedrock.pop("model").startswith("global.anthropic.")
    assert first_party.pop("model").startswith("claude-")
    assert bedrock == first_party


@given(
    call=calls,
    provider=st.sampled_from(["bedrock", "anthropic", "replay"]),
    region=st.text(max_size=12),
    requested_at=st.datetimes(timezones=st.just(UTC)),
)
def test_requests_that_differ_only_in_unkeyed_fields_share_a_key__llm_replay_4(
    call, provider, region, requested_at
):
    moved = replace(
        call,
        provider=provider,
        region=region,
        requested_at=requested_at,
        output_schema=reversed_keys(call.output_schema),
    )
    assert key(moved) == key(call)


@given(call=calls, data=st.data())
def test_requests_that_differ_in_a_keyed_field_have_different_keys__llm_replay_4(call, data):
    changed = data.draw(st.sampled_from(["image", "output_schema", "effort", "max_tokens", "tools"]))
    if changed == "tools":
        other = replace(call, tools=(*call.tools, data.draw(tool_definitions)))
    elif changed == "image":
        call = replace(call, blocks=(*call.blocks, Image(data.draw(identities), no_bytes)))
        positions = [n for n, block in enumerate(call.blocks) if isinstance(block, Image)]
        position = data.draw(st.sampled_from(positions))
        old = call.blocks[position]
        assert isinstance(old, Image)
        new_identity = data.draw(identities.filter(lambda identity: identity != old.identity))
        blocks = list(call.blocks)
        blocks[position] = Image(new_identity, no_bytes)
        other = replace(call, blocks=tuple(blocks))
    elif changed == "output_schema":
        other = replace(
            call, output_schema=data.draw(st.sampled_from(SCHEMAS).filter(lambda s: s != call.output_schema))
        )
    elif changed == "effort":
        effort = data.draw(st.sampled_from(EFFORTS).filter(lambda effort: effort != call.prompt.effort))
        other = replace(call, prompt=replace(call.prompt, effort=effort))
    else:
        tokens = data.draw(st.integers(1000, 64000).filter(lambda tokens: tokens != call.prompt.max_tokens))
        other = replace(call, prompt=replace(call.prompt, max_tokens=tokens))
    assert key(other) != key(call)


@given(call=calls, content=st.text(), guide_text=st.text(), data=st.data())
def test_new_content_behind_the_same_tool_call_or_guide_revision_keeps_the_key__llm_replay_4(
    call, content, guide_text, data
):
    tool = data.draw(tool_outputs)
    guide = data.draw(guides)
    before = replace(call, blocks=(*call.blocks, tool, guide))
    after = replace(
        call,
        blocks=(*call.blocks, replace(tool, content=content), replace(guide, text=guide_text)),
    )
    assert key(after) == key(before)
    # A new revision of the same guide is new content, so it gets a new key.
    revised = replace(call, blocks=(*call.blocks, tool, replace(guide, revisionid=guide.revisionid + 1)))
    assert key(revised) != key(before)


@given(first=st.binary(max_size=64), second=st.binary(max_size=64))
def test_an_image_from_outside_the_video_is_keyed_by_its_bytes__llm_replay_4(first, second):
    assert bytes_identity(first) == hashlib.sha256(first).hexdigest()
    assert (bytes_identity(first) == bytes_identity(second)) == (first == second)


# Examples


def test_a_crop_and_its_rotated_copy_each_have_their_own_identity__llm_replay_4():
    video, ffmpeg = "5" * 64, "fps=4"
    identities = {
        frame_identity(video, ffmpeg, 13),
        frame_identity(video, ffmpeg, 13, [410, 220, 380, 60]),
        frame_identity(video, ffmpeg, 13, [410, 220, 380, 61]),
        frame_identity(video, ffmpeg, 13, [410, 220, 380, 60], rotated_180=True),
        frame_identity(video, "fps=2", 13),
        frame_identity("6" * 64, ffmpeg, 13),
        frame_identity(video, ffmpeg, 14),
    }
    assert len(identities) == 7
    assert frame_identity(video, ffmpeg, 13, (410, 220, 380, 60)) == frame_identity(
        video, ffmpeg, 13, [410, 220, 380, 60]
    )


def test_tool_definitions_go_to_the_model_as_they_are__llm_replay_4():
    prompt = Prompt(1, "sonnet-5.5", "medium", "adaptive", 16000, "Identify the device.")
    tool = {"name": "search", "description": "Web search.", "input_schema": {"type": "object"}}
    call = Call("detector", prompt, (Text("hello"),), SCHEMAS[0], tools=(tool,), provider="bedrock")
    assert api_params(call, DetectionResult)["tools"] == [tool]
    assert canonical_request(call)["tools"] == [tool]
    assert "tools" not in api_params(replace(call, tools=()), DetectionResult)


def test_a_request_carries_at_most_20_images__llm_replay_9():
    prompt = Prompt(1, "sonnet-5.5", "medium", "adaptive", 16000, "Identify the device.")
    blocks = tuple(Image(f"{n:064x}", no_bytes) for n in range(MAX_IMAGE_BLOCKS))
    request = canonical_request(Call("detector", prompt, blocks, SCHEMAS[0]))
    assert len(request["messages"][0]["content"]) == MAX_IMAGE_BLOCKS
    with pytest.raises(TooManyImages, match="21 images"):
        canonical_request(Call("detector", prompt, (*blocks, Image("f" * 64, no_bytes)), SCHEMAS[0]))


def test_a_prompt_file_holds_its_settings_then_the_system_prompt__llm_replay_4():
    settings = "version: 3\nmodel: opus-5.5\neffort: high\nthinking: adaptive\nmax_tokens: 8000"
    text = f"---\n{settings}\n---\n\nBe brief.\n"
    assert parse_prompt(text) == Prompt(3, "opus-5.5", "high", "adaptive", 8000, "Be brief.")


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("Be brief.", "between two --- lines"),
        ("---\nversion: 1\nBe brief.", "between two --- lines"),
        ("---\n---\nBe brief.", "lack version, model"),
        ("---\nversion: 1\n---\nBe brief.", "lack model, effort, thinking, max_tokens"),
        ("---\nversion: 1\ntemperature: 0\n---\n", "unexpected settings line"),
        (
            "---\nversion: one\nmodel: m\neffort: high\nthinking: adaptive\nmax_tokens: 1\n---\n",
            "whole number",
        ),
        (
            "---\nversion: 1\nmodel: m\neffort: huge\nthinking: adaptive\nmax_tokens: 1\n---\n",
            "effort is one of",
        ),
    ],
)
def test_a_prompt_file_with_a_wrong_setting_is_refused__llm_replay_4(text, error):
    with pytest.raises(PromptError, match=error):
        parse_prompt(text)
