"""llm.run: provider choice, replay, the repair retry and the recorder.

llm-replay requirements 1, 2, 5, 6, 8, 9 and 11, and SLICE.md S2.
"""

import base64
import json
import os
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
from agents.llm.tests.helpers import FakeClient, detections, validation_error
from jobs import demo

EXAMPLE = demo.recorded_output("detection_result")
BLOCKS = [llm.Text("frame 3, t=4.2s"), llm.Text("OCR table: no text was read.")]
GUIDE_LINES = st.text(alphabet="abcdefghij KLMNOP.,", min_size=12, max_size=40).filter(
    lambda line: len(" ".join(line.split())) >= 12
)


@pytest.fixture
def fixtures(settings, tmp_path) -> Path:
    settings.FIXTURES_ROOT = tmp_path
    return tmp_path


def live(monkeypatch, settings, client: FakeClient, *, provider: str = "anthropic", record: bool = False):
    settings.LLM_PROVIDER = provider
    settings.LLM_RECORD = record
    monkeypatch.setattr(providers, "make_client", lambda call: client)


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
        ("bedrock", "AnthropicBedrockMantle", "anthropic.claude-sonnet-5-5"),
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
    assert llm.run("detector", BLOCKS, Detection) is answer
    (params,) = client.calls
    assert params["output_format"] is Detection
    assert params["max_tokens"] == 16000  # from agents/detector/prompt.md
    assert params["thinking"] == {"type": "adaptive"} and params["output_config"] == {"effort": "medium"}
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
    client = FakeClient(error, answer)
    live(monkeypatch, settings, client)
    assert llm.run("detector", BLOCKS, Detection) is answer
    first, retry = (params["messages"] for params in client.calls)
    assert [message["role"] for message in retry] == ["user"]
    assert retry[0]["content"][:-1] == first[0]["content"]
    assert retry[0]["content"][-1]["type"] == "text" and str(error) in retry[0]["content"][-1]["text"]


@pytest.mark.parametrize(
    ("stop_reason", "error"),
    [("refusal", "declined to answer"), ("max_tokens", "no structured answer \\(stop reason max_tokens\\)")],
)
def test_a_call_with_no_structured_answer_fails_and_stores_nothing__llm_replay_2(
    fixtures, settings, monkeypatch, stop_reason, error
):
    live(monkeypatch, settings, FakeClient(None, stop_reason=stop_reason), record=True)
    with pytest.raises(llm.LLMError, match=error):
        llm.run("detector", BLOCKS, Detection)
    assert stored(fixtures) == []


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
    client = FakeClient(validation_error(), validation_error(), Detection.model_validate(EXAMPLE))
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
    llm.run("detector", BLOCKS, Detection)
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
    llm.run("detector", BLOCKS, Detection)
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
    llm.run("detector", BLOCKS, Detection)
    (path,) = stored(fixtures)
    before = path.read_bytes()
    with pytest.raises(llm.FixtureExists, match="recorded from a live call"):
        llm.seed(llm.make_call("detector", BLOCKS, Detection), EXAMPLE)
    assert path.read_bytes() == before


def test_a_fixture_with_a_line_of_guide_text_is_not_written__llm_replay_8(fixtures, settings, monkeypatch):
    guide = llm.Guide(1234, 56789, text="Step 1\nRemove the seven T8 screws around the top cover.\n")
    answer = EXAMPLE | {"visible_condition": "Remove the seven T8 screws around the top cover."}
    live(monkeypatch, settings, FakeClient(Detection.model_validate(answer)), record=True)
    with pytest.raises(llm.IfixitTextError, match="1 line"):
        llm.run("detector", [*BLOCKS, guide], Detection)
    assert stored(fixtures) == []


# Properties


@hypothesis_settings(max_examples=40, deadline=None)
@given(answer=detections())
def test_replaying_a_recorded_fixture_returns_the_recorded_output__llm_replay_5_6(answer):
    with tempfile.TemporaryDirectory() as root, pytest.MonkeyPatch.context() as patch:
        patch.setattr(providers, "make_client", lambda call: FakeClient(answer))
        with override_settings(FIXTURES_ROOT=Path(root), LLM_PROVIDER="anthropic", LLM_RECORD=True):
            recorded = llm.run("detector", BLOCKS, Detection)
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


@hypothesis_settings(max_examples=40, deadline=None)
@given(answer=detections(), lines=st.lists(GUIDE_LINES, min_size=1, max_size=4), data=st.data())
def test_no_stored_fixture_holds_a_line_of_the_ifixit_text_its_request_carried__llm_replay_8(
    answer, lines, data
):
    if data.draw(st.booleans(), label="the answer copies a guide line"):
        quoted = data.draw(st.sampled_from(lines))
        candidate = answer.candidates[0].model_copy(update={"evidence": [quoted]})
        answer = answer.model_copy(update={"candidates": [candidate]})
    guide = llm.Guide(1, 2, text="\n".join(lines))
    with tempfile.TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as patch:
        root = Path(directory)
        patch.setattr(providers, "make_client", lambda call: FakeClient(answer))
        with override_settings(FIXTURES_ROOT=root, LLM_PROVIDER="bedrock", LLM_RECORD=True):
            try:
                llm.run("detector", [*BLOCKS, guide], Detection)
            except llm.IfixitTextError:
                assert stored(root) == []
                return
            written = [path.read_text() for path in stored(root)]
    squeezed = [" ".join(line.split()) for line in lines]
    for text in written:
        for value in _strings(json.loads(text)):
            assert not any(line in " ".join(value.split()) for line in squeezed), value


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
