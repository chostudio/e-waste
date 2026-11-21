"""Tool records and the iFixit client's replay side (llm-replay requirements 8 and 12)."""

import json
import tempfile
from pathlib import Path

import pytest
from django.test import override_settings
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents.llm import tool_identity
from agents.llm.guard import IfixitTextError
from agents.tools import ifixit
from agents.tools.records import MissingToolRecord, read_record, write_record

GUIDE = {
    "guideid": 1234,
    "revisionid": 56789,
    "url": "https://www.ifixit.com/Guide/1234",
    "authors": ["A. Fixer"],
    "license": "CC BY-NC-SA",
    "tools": ["TR8 Torx Security Screwdriver", "Spudger"],
    "steps": [{"stepid": 1, "lines": [{"lineid": 11, "caution": False}, {"lineid": 12, "caution": True}]}],
}


@pytest.fixture
def fixtures(settings, tmp_path) -> Path:
    settings.FIXTURES_ROOT = tmp_path
    return tmp_path


def test_a_replayed_guide_comes_from_its_record__llm_replay_12(fixtures):
    path = write_record("ifixit", {"guideid": 1234}, GUIDE)
    assert path == fixtures / "tools" / "ifixit" / f"{tool_identity('ifixit', {'guideid': 1234})}.json"
    assert ifixit.guide(1234, replay=True) == GUIDE


def test_LLM_PROVIDER_replay_replays_a_guide_without_the_flag__llm_replay_12(fixtures, settings):
    settings.LLM_PROVIDER = "replay"
    write_record("ifixit", {"guideid": 1234}, GUIDE)
    assert ifixit.guide(1234) == GUIDE


def test_a_missing_record_names_the_tool_and_the_key__llm_replay_12(fixtures):
    key = tool_identity("ifixit", {"guideid": 77})
    with pytest.raises(MissingToolRecord) as raised:
        ifixit.guide(77, replay=True)
    assert "tool ifixit" in str(raised.value) and key in str(raised.value)


def test_the_live_ifixit_client_is_not_built__llm_replay_12(fixtures, settings):
    settings.LLM_PROVIDER = "bedrock"
    write_record("ifixit", {"guideid": 1234}, GUIDE)
    with pytest.raises(ifixit.LiveIfixitNotBuilt):
        ifixit.guide(1234)


@pytest.mark.parametrize(
    "record",
    [
        GUIDE | {"title": "Hard drive teardown"},
        GUIDE | {"steps": [{"stepid": 1, "lines": [{"lineid": 11, "caution": False, "text": "Remove it."}]}]},
        GUIDE | {"steps": [{"stepid": 1, "title": "Lid", "lines": []}]},
        GUIDE | {"tools": [{"name": "Spudger", "notes": "Pry gently."}]},
        GUIDE | {"revisionid": True},
    ],
    ids=["guide title", "line text", "step title", "tool notes", "revision as a flag"],
)
def test_a_guide_record_holds_references_only__llm_replay_12(fixtures, record):
    write_record("ifixit", {"guideid": 1234}, record)
    with pytest.raises(ifixit.IfixitRecordError):
        ifixit.guide(1234, replay=True)


@hypothesis_settings(max_examples=30, deadline=None)
@given(asked=st.lists(st.integers(1, 50), min_size=1, max_size=6), recorded=st.sets(st.integers(1, 50)))
def test_in_replay_no_tool_or_lookup_opens_a_network_connection__llm_replay_12(asked, recorded):
    # The module's conftest fails any IP connection or name lookup.
    with tempfile.TemporaryDirectory() as root, override_settings(FIXTURES_ROOT=Path(root)):
        for guideid in recorded:
            write_record("ifixit", {"guideid": guideid}, GUIDE | {"guideid": guideid})
        for guideid in asked:
            if guideid in recorded:
                assert ifixit.guide(guideid, replay=True)["guideid"] == guideid
            else:
                with pytest.raises(MissingToolRecord):
                    ifixit.guide(guideid, replay=True)


@hypothesis_settings(max_examples=40, deadline=None)
@given(
    lines=st.lists(st.text(alphabet="abcdefgh KLMNO.", min_size=12, max_size=30), min_size=1, max_size=4),
    names=st.lists(st.text(alphabet="abcdefgh KLMNO.", max_size=30), max_size=3),
    data=st.data(),
)
def test_no_tool_record_holds_a_line_of_the_ifixit_text_its_call_received__llm_replay_8(lines, names, data):
    lines = [line for line in lines if len(" ".join(line.split())) >= 12] or ["Lift the cover off slowly."]
    if data.draw(st.booleans(), label="a name copies a line of the response"):
        names = [*names, data.draw(st.sampled_from(lines))]
    record = GUIDE | {"tools": names}
    with tempfile.TemporaryDirectory() as root, override_settings(FIXTURES_ROOT=Path(root)):
        try:
            path = write_record("ifixit", {"guideid": 1234}, record, ifixit_texts=["\n".join(lines)])
        except IfixitTextError:
            assert not list(Path(root).rglob("*.json"))
            return
        stored = json.loads(path.read_text())
    squeezed = [" ".join(line.split()) for line in lines]
    for name in stored["tools"]:
        assert not any(line in " ".join(name.split()) for line in squeezed)


def test_a_record_holds_what_was_written__llm_replay_12(fixtures):
    write_record("fcc_lookup", {"fcc_id": "2AB12-XYZ"}, {"grantee": "Example Corp"})
    assert read_record("fcc_lookup", {"fcc_id": "2AB12-XYZ"}) == {"grantee": "Example Corp"}
