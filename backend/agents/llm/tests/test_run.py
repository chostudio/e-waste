"""llm.run: provider choice, replay, the repair retry and the recorder.

llm-replay requirements 1, 2, 5, 6, 8, 9 and 11, and SLICE.md S2.
"""

import ast
import base64
import json
import os
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st
from pydantic import ValidationError

from agents import llm
from agents.detector.run import Detection
from agents.llm import providers
from agents.llm.canonical import request_key
from agents.llm.tests.helpers import (
    FILLER_VOCABULARY,
    GUIDE_VOCABULARY,
    INVALID_ANSWER,
    FakeClient,
    detections,
    guide_lines,
    validation_error,
)
from jobs import demo

EXAMPLE = demo.recorded_output("detection_result")
EXAMPLE_JSON = json.dumps(EXAMPLE)
TRUNCATED = EXAMPLE_JSON[:60]
BLOCKS = [llm.Text("frame 3, t=4.2s"), llm.Text("OCR table: no text was read.")]


@pytest.fixture
def fixtures(settings, tmp_path) -> Path:
    settings.FIXTURES_ROOT = tmp_path
    return tmp_path


def live(monkeypatch, settings, client: FakeClient, *, provider: str = "anthropic", record: bool = False):
    settings.LLM_PROVIDER = provider
    settings.LLM_RECORD = record
    monkeypatch.setattr(providers, "make_client", lambda call: client)


def rec(*args, **kwargs):
    """llm.run inside llm.recording(), as the record_stage command calls it."""
    with llm.recording():
        return llm.run(*args, **kwargs)


def stored(root: Path) -> list[Path]:
    return sorted(root.rglob("*.json"))


# Replay


def test_replay_returns_the_answer_stored_under_the_request_key__llm_replay_5(fixtures):
    key = llm.fixture_key("detector", BLOCKS, Detection)
    (fixtures / "detector").mkdir()
    (fixtures / "detector" / f"{key}.json").write_text(json.dumps({"response": EXAMPLE}))
    answer = llm.run("detector", BLOCKS, Detection, replay=True)
    assert answer.model_dump(mode="json", exclude_unset=True) == EXAMPLE


def test_a_missing_fixture_names_the_stage_and_the_key__llm_replay_5(fixtures):
    key = llm.fixture_key("detector", BLOCKS, Detection)
    with pytest.raises(llm.MissingFixture) as raised:
        llm.run("detector", BLOCKS, Detection, replay=True)
    assert "stage detector" in str(raised.value) and key in str(raised.value)
    assert (raised.value.stage, raised.value.key) == ("detector", key)


def test_LLM_PROVIDER_replay_replays_a_job_without_the_flag__llm_replay_1(fixtures, settings, monkeypatch):
    settings.LLM_PROVIDER = "replay"
    monkeypatch.setattr(providers, "make_client", lambda call: pytest.fail("replay reached a provider"))
    with pytest.raises(llm.MissingFixture):
        llm.run("detector", BLOCKS, Detection, replay=False)


def test_an_unknown_provider_is_refused__llm_replay_1(fixtures, settings):
    settings.LLM_PROVIDER = "openai"
    with pytest.raises(ImproperlyConfigured, match="not 'openai'"):
        llm.run("detector", BLOCKS, Detection)


@pytest.mark.parametrize(
    ("provider", "client_class", "model_id"),
    [
        # The bedrock-runtime client and a global inference profile: the Mantle endpoint serves neither
        # Haiku 5.5 nor Sonnet 5.5 in a commercial US Region, and bedrock-runtime has no in-Region id.
        ("bedrock", "AnthropicBedrock", "global.anthropic.claude-sonnet-5-5"),
        ("anthropic", "Anthropic", "claude-sonnet-5-5"),
    ],
)
def test_LLM_PROVIDER_picks_the_client_and_its_model_id__llm_replay_1(
    fixtures, settings, monkeypatch, provider, client_class, model_id
):
    import anthropic
    import anthropic.lib.bedrock

    built = []
    client = FakeClient(Detection.model_validate(EXAMPLE))

    def make(**options):
        built.append((client_class, options))
        return client

    module = anthropic.lib.bedrock if provider == "bedrock" else anthropic
    monkeypatch.setattr(module, client_class, make)
    settings.LLM_PROVIDER, settings.AWS_REGION = provider, "us-west-2"
    llm.run("detector", BLOCKS, Detection)
    expected_options = {"aws_region": "us-west-2"} if provider == "bedrock" else {}
    assert built == [(client_class, expected_options)]
    assert client.calls[0]["model"] == model_id


STAND_INS = "sonnet-5.5=global.anthropic.claude-sonnet-4-6, opus-5.5=global.anthropic.claude-opus-4-6-v1"


def test_BEDROCK_MODEL_IDS_swaps_the_bedrock_model_and_keeps_the_fixture_key(fixtures, settings, monkeypatch):
    client = FakeClient(Detection.model_validate(EXAMPLE))
    live(monkeypatch, settings, client, provider="bedrock")
    key = llm.fixture_key("detector", BLOCKS, Detection)
    settings.BEDROCK_MODEL_IDS = STAND_INS
    settings.BEDROCK_STANDIN_API_VERSION = "bedrock-2023-05-31"
    llm.run("detector", BLOCKS, Detection)
    assert client.calls[0]["model"] == "global.anthropic.claude-sonnet-4-6"
    assert client.calls[0]["extra_body"] == {"anthropic_version": "bedrock-2023-05-31"}
    assert llm.fixture_key("detector", BLOCKS, Detection) == key


@pytest.mark.parametrize(
    ("provider", "stand_ins", "model_id"),
    [
        # Another provider ignores the Bedrock stand-ins.
        ("anthropic", STAND_INS, "claude-sonnet-5-5"),
        # A model with no stand-in keeps its own id, and the SDK's own API version with it.
        ("bedrock", "opus-5.5=global.anthropic.claude-opus-4-6-v1", "global.anthropic.claude-sonnet-5-5"),
    ],
)
def test_a_stand_in_and_its_api_version_reach_only_the_bedrock_model_they_name(
    fixtures, settings, monkeypatch, provider, stand_ins, model_id
):
    client = FakeClient(Detection.model_validate(EXAMPLE))
    live(monkeypatch, settings, client, provider=provider)
    settings.BEDROCK_MODEL_IDS = stand_ins
    settings.BEDROCK_STANDIN_API_VERSION = "bedrock-2023-05-31"
    llm.run("detector", BLOCKS, Detection)
    assert client.calls[0]["model"] == model_id
    assert "extra_body" not in client.calls[0]


@pytest.mark.parametrize("value", ["sonnet-5.5", "sonnet-5.5=", "=global.x", "sonnet-9=global.x"])
def test_a_BEDROCK_MODEL_IDS_that_cannot_be_read_is_a_configuration_error(
    fixtures, settings, monkeypatch, value
):
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)), provider="bedrock")
    settings.BEDROCK_MODEL_IDS = value
    with pytest.raises(ImproperlyConfigured, match="BEDROCK_MODEL_IDS"):
        llm.run("detector", BLOCKS, Detection)


def test_the_sdk_puts_the_stand_in_and_its_api_version_in_the_bedrock_request(fixtures, settings):
    """The real SDK client against a transport that answers locally: what a stand-in call sends to Bedrock."""
    import httpx2
    from anthropic import DefaultHttpxClient
    from anthropic.lib.bedrock import AnthropicBedrock

    sent = {}

    def answer(request):
        sent["path"], sent["body"] = request.url.path, json.loads(request.content)
        message = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-sonnet-4-6",
            "content": [{"type": "text", "text": EXAMPLE_JSON}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        return httpx2.Response(200, json=message)

    settings.LLM_PROVIDER = "bedrock"
    settings.BEDROCK_MODEL_IDS = STAND_INS
    settings.BEDROCK_STANDIN_API_VERSION = "bedrock-2023-05-31"
    call = llm.make_call("detector", BLOCKS, Detection)
    transport = DefaultHttpxClient(transport=httpx2.MockTransport(answer))
    client = AnthropicBedrock(aws_region="us-west-2", api_key="not-a-key", http_client=transport)
    client.messages.parse(**providers.api_params(call, Detection))
    assert sent["path"] == "/model/global.anthropic.claude-sonnet-4-6/invoke"
    assert sent["body"]["anthropic_version"] == "bedrock-2023-05-31"
    assert sent["body"]["thinking"] == {"type": "adaptive"}
    assert sent["body"]["output_config"]["effort"] == "medium"


def test_importing_the_model_layer_loads_no_sdk__llm_replay_1():
    """The SDK, and with it any network client, loads only when a live call is made."""
    code = (
        "import django; django.setup(); import sys; "
        "import agents.llm, agents.detector.run, agents.tools.ifixit, jobs.views; "
        "print('anthropic' in sys.modules)"
    )
    environment = os.environ | {"DJANGO_SETTINGS_MODULE": "config.settings"}
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=settings.BASE_DIR, env=environment, capture_output=True, text=True
    )
    assert (result.returncode, result.stdout.strip()) == (0, "False"), result.stderr


# A live call


def test_a_live_call_parses_into_the_stage_model_with_tool_choice_on_auto__llm_replay_2(
    fixtures, settings, monkeypatch
):
    answer = Detection.model_validate(EXAMPLE)
    client = FakeClient(answer)
    live(monkeypatch, settings, client)
    assert llm.run("detector", BLOCKS, Detection) == answer
    (params,) = client.calls
    assert "output_format" not in params  # the provider checks the stop reason before it validates
    assert params["max_tokens"] == 16000  # from agents/detector/prompt.md
    assert params["thinking"] == {"type": "adaptive"} and params["output_config"]["effort"] == "medium"
    assert "tool_choice" not in params
    assert params["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": block.text} for block in BLOCKS]}
    ]
    assert params["system"].startswith("You identify one electronic device")


def test_a_validation_error_is_retried_once_with_the_error_appended__llm_replay_2(
    fixtures, settings, monkeypatch
):
    error = validation_error()
    answer = Detection.model_validate(EXAMPLE)
    client = FakeClient(INVALID_ANSWER, answer)
    live(monkeypatch, settings, client)
    assert llm.run("detector", BLOCKS, Detection) == answer
    first, retry = (params["messages"] for params in client.calls)
    assert [message["role"] for message in retry] == ["user"]
    assert retry[0]["content"][:-1] == first[0]["content"]
    assert retry[0]["content"][-1]["type"] == "text" and str(error) in retry[0]["content"][-1]["text"]


@pytest.mark.parametrize(
    ("stop_reason", "text", "error"),
    [
        ("refusal", "I can't help with that request.", "declined to answer"),
        ("refusal", "", "declined to answer"),
        ("max_tokens", TRUNCATED, "no structured answer \\(stop reason max_tokens\\)"),
        ("max_tokens", EXAMPLE_JSON, "no structured answer \\(stop reason max_tokens\\)"),
    ],
)
def test_a_call_with_no_structured_answer_fails_without_a_retry_and_stores_nothing__llm_replay_2(
    fixtures, settings, monkeypatch, stop_reason, text, error
):
    """The SDK validates the text inside messages.parse and raises on text that is no answer, so the stop
    reason has to be read before the text is trusted; a retry would only repeat a refusal or a cut-off."""
    client = FakeClient(text, text, stop_reason=stop_reason)
    live(monkeypatch, settings, client, record=True)
    with pytest.raises(llm.LLMError, match=error):
        rec("detector", BLOCKS, Detection)
    assert len(client.calls) == 1
    assert stored(fixtures) == []


def test_the_repair_retry_still_follows_an_invalid_answer_that_ended_normally__llm_replay_2(
    fixtures, settings, monkeypatch
):
    client = FakeClient('{"candidates": []}', Detection.model_validate(EXAMPLE))
    live(monkeypatch, settings, client)
    assert llm.run("detector", BLOCKS, Detection) == Detection.model_validate(EXAMPLE)
    assert len(client.calls) == 2


def test_a_retry_that_is_refused_fails_with_the_refusal__llm_replay_2(fixtures, settings, monkeypatch):
    class Refusing(FakeClient):
        def parse(self, **params):
            response = super().parse(**params)
            if len(self.calls) == 2:
                response.stop_reason = "refusal"
            return response

    client = Refusing('{"candidates": []}', "Sorry, no.")
    live(monkeypatch, settings, client)
    with pytest.raises(llm.LLMError, match="declined to answer"):
        llm.run("detector", BLOCKS, Detection)


def test_a_live_request_carries_guide_text_and_tool_results_to_the_model__llm_replay_4(
    fixtures, settings, monkeypatch
):
    guide = llm.Guide(1234, 56789, text="Remove the lid screws.")
    lookup = llm.ToolOutput("fcc_lookup", {"fcc_id": "2AB12-XYZ"}, content="Grantee: Example Corp")
    client = FakeClient(Detection.model_validate(EXAMPLE))
    live(monkeypatch, settings, client)
    llm.run("detector", [guide, lookup], Detection)
    guide_text, lookup_text = (block["text"] for block in client.calls[0]["messages"][0]["content"])
    assert "1234" in guide_text and "56789" in guide_text and guide_text.endswith("Remove the lid screws.")
    assert "fcc_lookup" in lookup_text and "2AB12-XYZ" in lookup_text
    assert lookup_text.endswith("Grantee: Example Corp")


def test_a_second_validation_error_fails_the_call__llm_replay_2(fixtures, settings, monkeypatch):
    client = FakeClient(INVALID_ANSWER, INVALID_ANSWER, Detection.model_validate(EXAMPLE))
    live(monkeypatch, settings, client, record=True)
    with pytest.raises(ValidationError):
        llm.run("detector", BLOCKS, Detection)
    assert len(client.calls) == 2
    assert stored(fixtures) == []


def test_images_go_as_base64_and_none_may_pass_5_mb__llm_replay_9(fixtures, settings, monkeypatch):
    frame = b"\xff\xd8\xff a small jpeg"
    blocks = [llm.Text("frame 1, t=0.2s"), llm.Image("a" * 64, lambda: frame)]
    client = FakeClient(Detection.model_validate(EXAMPLE))
    live(monkeypatch, settings, client, provider="bedrock")
    llm.run("detector", blocks, Detection)
    image = client.calls[0]["messages"][0]["content"][1]
    assert image == {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(frame).decode()},
    }
    too_big = [llm.Image("b" * 64, lambda: b"0" * (5 * 1024 * 1024 + 1))]
    with pytest.raises(llm.LLMError, match="the limit is 5242880"):
        llm.run("detector", too_big, Detection)
    assert len(client.calls) == 1


# Recording


def test_recording_stores_the_answer_model_id_usage_and_prompt_version__llm_replay_6(
    fixtures, settings, monkeypatch
):
    client = FakeClient(Detection.model_validate(EXAMPLE), model_id="anthropic.claude-sonnet-5-5")
    live(monkeypatch, settings, client, provider="bedrock", record=True)
    rec("detector", BLOCKS, Detection)
    key = llm.fixture_key("detector", BLOCKS, Detection)
    assert stored(fixtures) == [fixtures / "detector" / f"{key}.json"]
    fixture = json.loads((fixtures / "detector" / f"{key}.json").read_text())
    assert fixture["response"] == EXAMPLE
    assert fixture["model_id"] == "anthropic.claude-sonnet-5-5"
    assert fixture["usage"]["input_tokens"] == 1200 and fixture["usage"]["output_tokens"] == 300
    assert fixture["prompt_version"] == 1  # agents/detector/prompt.md
    assert "seeded" not in fixture
    # The stored request is the one the key names, and the time of the call is kept beside it.
    assert (fixture["key"], request_key(fixture["request"])) == (key, key)
    assert datetime.fromisoformat(fixture["recorded_at"]).tzinfo is not None


def test_without_LLM_RECORD_a_live_call_stores_nothing__llm_replay_6(fixtures, settings, monkeypatch):
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)))
    llm.run("detector", BLOCKS, Detection)
    assert stored(fixtures) == []


def test_a_recorded_answer_replaces_a_seeded_one_and_the_mark_goes__slice_s2(fixtures, settings, monkeypatch):
    call = llm.make_call("detector", BLOCKS, Detection)
    seeded = llm.seed(call, EXAMPLE)
    assert json.loads(seeded.read_text())["seeded"] is True
    recorded = EXAMPLE | {"visible_condition": "Recorded from a live call."}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(recorded)), record=True)
    rec("detector", BLOCKS, Detection)
    fixture = json.loads(seeded.read_text())
    assert (fixture["response"], "seeded" in fixture) == (recorded, False)
    assert not llm.is_seeded("detector", llm.call_key(call))


def test_seeding_again_rewrites_the_same_seeded_fixture__slice_s2(fixtures):
    call = llm.make_call("detector", BLOCKS, Detection)
    first = llm.seed(call, EXAMPLE).read_bytes()
    assert llm.seed(call, EXAMPLE).read_bytes() == first
    assert llm.is_seeded("detector", llm.call_key(call))


def test_a_seeded_answer_never_replaces_a_recorded_one__slice_s2(fixtures, settings, monkeypatch):
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)), record=True)
    rec("detector", BLOCKS, Detection)
    (path,) = stored(fixtures)
    before = path.read_bytes()
    with pytest.raises(llm.FixtureExists, match="recorded from a live call"):
        llm.seed(llm.make_call("detector", BLOCKS, Detection), EXAMPLE)
    assert path.read_bytes() == before


def test_a_fixture_with_a_line_of_guide_text_is_not_written__llm_replay_8(fixtures, settings, monkeypatch):
    guide = llm.Guide(1234, 56789, text="Step 1\nRemove the seven T8 screws around the top cover.\n")
    answer = EXAMPLE | {"visible_condition": "Remove the seven T8 screws around the top cover."}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(answer)), record=True)
    with pytest.raises(llm.IfixitTextError, match="1 run"):
        rec("detector", [*BLOCKS, guide], Detection)
    assert stored(fixtures) == []


@pytest.mark.parametrize(
    "stored_text",
    [
        "Remove the screws.",  # a whole 18-character line, copied as it stands
        "see: REMOVE   THE  SCREWS. then lift",  # other case, other spacing, other words around it
    ],
)
def test_a_whole_short_guide_line_is_not_written__llm_replay_8(fixtures, settings, monkeypatch, stored_text):
    """A line of 12 or more characters is guide text even when it has fewer than 8 words."""
    guide = llm.Guide(1234, 56789, text="Step 1\nRemove the screws.\nOK\n")
    answer = EXAMPLE | {"visible_condition": stored_text}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(answer)), record=True)
    with pytest.raises(llm.IfixitTextError) as raised:
        rec("detector", [*BLOCKS, guide], Detection)
    assert "screws" not in str(raised.value).casefold()
    assert stored(fixtures) == []


def test_a_short_line_under_12_characters_may_be_stored__llm_replay_8(fixtures, settings, monkeypatch):
    guide = llm.Guide(1234, 56789, text="Step 1\nPry it open\n")
    answer = EXAMPLE | {"visible_condition": "pry it open"}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(answer)), record=True)
    rec("detector", [*BLOCKS, guide], Detection)
    assert len(stored(fixtures)) == 1


# Properties


@hypothesis_settings(max_examples=40, deadline=None)
@given(answer=detections())
def test_replaying_a_recorded_fixture_returns_the_recorded_output__llm_replay_5_6(answer):
    with tempfile.TemporaryDirectory() as root, pytest.MonkeyPatch.context() as patch:
        patch.setattr(providers, "make_client", lambda call: FakeClient(answer))
        with override_settings(FIXTURES_ROOT=Path(root), LLM_PROVIDER="anthropic", LLM_RECORD=True):
            recorded = rec("detector", BLOCKS, Detection)
            replayed = llm.run("detector", BLOCKS, Detection, replay=True)
    assert type(replayed) is Detection
    assert replayed.model_dump(mode="json", exclude_unset=True) == recorded.model_dump(
        mode="json", exclude_unset=True
    )
    assert replayed.model_dump() == answer.model_dump()


@hypothesis_settings(max_examples=40, deadline=None)
@given(
    provider=st.sampled_from(["bedrock", "anthropic", "replay"]) | st.text(max_size=10),
    record=st.booleans(),
    has_fixture=st.booleans(),
    answer=detections(),
)
def test_a_replay_job_never_reaches_a_provider_under_any_LLM_PROVIDER__llm_replay_11(
    provider, record, has_fixture, answer
):
    def reached(*args, **kwargs):
        raise AssertionError("a replay job reached a provider")

    with tempfile.TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as patch:
        root = Path(directory)
        patch.setattr(providers, "make_client", reached)
        patch.setattr(providers, "call_model", reached)
        with override_settings(FIXTURES_ROOT=root, LLM_PROVIDER=provider, LLM_RECORD=record):
            if has_fixture:
                llm.seed(llm.make_call("detector", BLOCKS, Detection), answer.model_dump(mode="json"))
            before = {path: path.read_bytes() for path in stored(root)}
            if has_fixture:
                assert llm.run("detector", BLOCKS, Detection, replay=True).model_dump() == answer.model_dump()
            else:
                with pytest.raises(llm.MissingFixture):
                    llm.run("detector", BLOCKS, Detection, replay=True)
            assert {path: path.read_bytes() for path in stored(root)} == before


def test_the_refusal_names_no_text_of_the_guide__llm_replay_8(fixtures, settings, monkeypatch):
    """The message becomes Job.error and a log line: it counts runs and says where, and quotes nothing."""
    line = "Pry the zorblax gasket away from the quuxbar bezel using a plastic wedge and some patience"
    live(
        monkeypatch,
        settings,
        FakeClient(Detection.model_validate(EXAMPLE | {"visible_condition": line})),
        record=True,
    )
    guide = llm.Guide(1, 2, text=f"Step 1\n{line}\n")
    with pytest.raises(llm.IfixitTextError) as raised:
        rec("detector", [*BLOCKS, guide], Detection)
    message = str(raised.value)
    assert not {"zorblax", "quuxbar", "gasket", "bezel", "wedge", "patience"} & set(message.split())
    assert "1 run" in message


def test_our_own_request_text_may_repeat_what_the_guide_says__llm_replay_8(fixtures, settings, monkeypatch):
    """Requirement 8 checks the stored response and its metadata. The stored request holds our own words, such
    as the names of the tools, and a guide that quotes them must not stop the recording."""
    ours = "Call ifixit_find first, then ifixit with each guide id it returns, before you answer the user."
    guide = llm.Guide(1, 2, text=f"Notes\n{ours}\n")
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)), record=True)
    rec("detector", [llm.Text(ours), guide], Detection)
    (path,) = stored(fixtures)
    assert ours in path.read_text()


def test_an_answer_that_copies_the_content_of_an_ifixit_tool_result_is_not_recorded__llm_replay_8(
    fixtures, settings, monkeypatch
):
    text = "Insert an opening pick under the lower edge of the cover and slide it toward the corner"
    tool = llm.ToolOutput("ifixit", {"guideid": 1}, content=text)
    answer = EXAMPLE | {"visible_condition": text}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(answer)), record=True)
    with pytest.raises(llm.IfixitTextError):
        rec("detector", [*BLOCKS, tool], Detection)
    assert stored(fixtures) == []


def test_the_content_of_a_tool_that_is_not_ifixit_is_ours_to_store__llm_replay_8(
    fixtures, settings, monkeypatch
):
    text = "Grantee Example Corp, 100 Main Street, Springfield, equipment class DTS, frequency range 2412"
    tool = llm.ToolOutput("fcc_lookup", {"fcc_id": "2AB12-XYZ"}, content=text)
    answer = EXAMPLE | {"visible_condition": text}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(answer)), record=True)
    rec("detector", [*BLOCKS, tool], Detection)
    assert len(stored(fixtures)) == 1


def test_tool_names_and_reference_fields_in_the_response_pass_the_guard__llm_replay_8_12(
    fixtures, settings, monkeypatch
):
    """Requirement 12 allows references in a record: tool names among them, even when the guide lists them."""
    guide = llm.Guide(1, 2, text="Tools: TR8 Torx Security Screwdriver, Spudger, Opening Pick\nStep 1\n")
    answer = EXAMPLE | {"visible_condition": "Needs a TR8 Torx Security Screwdriver and a Spudger."}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(answer)), record=True)
    rec("detector", [*BLOCKS, guide], Detection)
    assert len(stored(fixtures)) == 1


def test_recording_needs_LLM_RECORD_and_the_recording_context__llm_replay_6_11(
    fixtures, settings, monkeypatch
):
    """A job on a user's video must never record what OCR read from the user's frames."""
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)), record=True)
    llm.run("detector", BLOCKS, Detection)
    assert stored(fixtures) == []
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)), record=False)
    rec("detector", BLOCKS, Detection)
    assert stored(fixtures) == []
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)), record=True)
    rec("detector", BLOCKS, Detection)
    assert len(stored(fixtures)) == 1


def test_no_stage_enters_the_recording_context__llm_replay_6_11():
    """Only a management command or a test may record: the stage run.py files never name `recording`."""
    for path in (Path(settings.BASE_DIR) / "agents").glob("*/run.py"):
        names = {
            getattr(node, "attr", getattr(node, "id", "")) for node in ast.walk(ast.parse(path.read_text()))
        }
        assert "recording" not in names, path


def test_the_recording_context_ends_with_its_block__llm_replay_6_11(fixtures, settings, monkeypatch):
    live(monkeypatch, settings, FakeClient(Detection.model_validate(EXAMPLE)), record=True)
    assert not llm.recording_enabled()
    with llm.recording():
        assert llm.recording_enabled()
    assert not llm.recording_enabled()
    llm.run("detector", BLOCKS, Detection)
    assert stored(fixtures) == []


def test_a_replay_reports_whether_its_fixture_was_seeded__llm_replay_5(fixtures):
    call = llm.make_call("detector", BLOCKS, Detection)
    llm.seed(call, EXAMPLE)
    with llm.collect_replays() as seen:
        llm.run("detector", BLOCKS, Detection, replay=True)
    assert seen == [llm.Replayed(seeded=True)]
    recorded = {"response": EXAMPLE, "model_id": "claude-sonnet-5-5"}
    path = fixtures / "detector" / f"{llm.call_key(call)}.json"
    path.write_text(json.dumps(recorded))
    with llm.collect_replays() as seen:
        llm.run("detector", BLOCKS, Detection, replay=True)
    assert seen == [llm.Replayed(seeded=False)]
    # Outside a collector a replay reports nothing and works as before.
    llm.run("detector", BLOCKS, Detection, replay=True)


def test_a_fixture_is_readable_by_the_app_user__llm_replay_6(fixtures):
    """mkstemp makes a file 0600, which a process of another user cannot read; the store sets 0644."""
    path = llm.seed(llm.make_call("detector", BLOCKS, Detection), EXAMPLE)
    assert stat.S_IMODE(path.stat().st_mode) == 0o644


# Properties of the guard


def _record_with_evidence(answer, evidence, guide):
    candidate = answer.candidates[0].model_copy(update={"evidence": evidence})
    answer = answer.model_copy(update={"candidates": [candidate]})
    with tempfile.TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as patch:
        root = Path(directory)
        patch.setattr(providers, "make_client", lambda call: FakeClient(answer))
        with override_settings(FIXTURES_ROOT=root, LLM_PROVIDER="bedrock", LLM_RECORD=True):
            try:
                rec("detector", [*BLOCKS, guide], Detection)
            except llm.IfixitTextError as error:
                return str(error), stored(root)
            return None, stored(root)


@hypothesis_settings(max_examples=60, deadline=None)
@given(answer=detections(), lines=guide_lines(), data=st.data())
def test_an_answer_that_copies_8_or_more_words_in_a_row_of_guide_text_is_never_recorded__llm_replay_8(
    answer, lines, data
):
    """Requirement 8, as the task states it: a run of 8 consecutive words of the carried text, copied whole or
    in part, with any case and spacing, and with other words around it."""
    line = data.draw(st.sampled_from(lines))
    size = data.draw(st.integers(8, len(line)))
    start = data.draw(st.integers(0, len(line) - size))
    copied = line[start : start + size]
    shouted = data.draw(st.booleans())
    spaced = data.draw(st.sampled_from([" ", "  ", " \t "])).join(w.upper() if shouted else w for w in copied)
    before, after = (data.draw(st.sampled_from(FILLER_VOCABULARY)) for _ in range(2))
    evidence = f"{before} {spaced} {after}"
    guide = llm.Guide(1, 2, text="\n".join(" ".join(words) for words in lines))
    message, written = _record_with_evidence(answer, [evidence], guide)
    assert message is not None and written == []
    # Never a word of the guide in the message (a leak into the log, the Job row and the status document).
    assert not set(GUIDE_VOCABULARY) & set(message.replace(".", " ").replace(",", " ").split())


@hypothesis_settings(max_examples=60, deadline=None)
@given(answer=detections(), lines=guide_lines(), data=st.data())
def test_an_answer_that_shares_only_short_phrases_with_the_guide_is_recorded__llm_replay_8(
    answer, lines, data
):
    """Runs of at most 7 words, each cut off by a word the guide does not hold, are our own wording."""
    pieces = []
    for _ in range(data.draw(st.integers(1, 4))):
        line = data.draw(st.sampled_from(lines))
        size = data.draw(st.integers(1, 7))
        start = data.draw(st.integers(0, max(0, len(line) - size)))
        pieces += [*line[start : start + size], data.draw(st.sampled_from(FILLER_VOCABULARY))]
    guide = llm.Guide(1, 2, text="\n".join(" ".join(words) for words in lines))
    message, written = _record_with_evidence(answer, [" ".join(pieces)], guide)
    assert message is None and len(written) == 1
