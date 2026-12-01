"""Tool records and the iFixit client's replay side (llm-replay requirements 8 and 12)."""

import json
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from django.test import override_settings
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents import llm
from agents.llm import tool_identity
from agents.llm.guard import IfixitTextError
from agents.llm.store import write_json
from agents.llm.tests.helpers import GUIDE_VOCABULARY, guide_lines
from agents.tools import ifixit
from agents.tools.records import MissingToolRecord, read_record, record_path, write_record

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
def fixtures(settings, tmp_path) -> Iterator[Path]:
    """An empty fixtures folder, with recording on: these tests write records the way a live run does."""
    settings.FIXTURES_ROOT = tmp_path
    settings.LLM_RECORD = True
    with llm.recording():
        yield tmp_path


def write_raw(tool: str, arguments: dict, record) -> None:
    """Put a record on disk the way an older or hand-edited file would be, so a reader's checks can be tried:
    write_record itself refuses a record that breaks them."""
    write_json(record_path(tool, tool_identity(tool, arguments)), record)


def test_a_replayed_guide_comes_from_its_record__llm_replay_12(fixtures):
    path = write_record("ifixit", {"guideid": 1234}, GUIDE, ifixit_texts=())
    assert path == fixtures / "tools" / "ifixit" / f"{tool_identity('ifixit', {'guideid': 1234})}.json"
    assert ifixit.guide(1234, replay=True) == GUIDE


def test_LLM_PROVIDER_replay_replays_a_guide_without_the_flag__llm_replay_12(fixtures, settings):
    settings.LLM_PROVIDER = "replay"
    write_record("ifixit", {"guideid": 1234}, GUIDE, ifixit_texts=())
    assert ifixit.guide(1234) == GUIDE


def test_a_missing_record_names_the_tool_and_the_key__llm_replay_12(fixtures):
    key = tool_identity("ifixit", {"guideid": 77})
    with pytest.raises(MissingToolRecord) as raised:
        ifixit.guide(77, replay=True)
    assert "tool ifixit" in str(raised.value) and key in str(raised.value)


def test_the_live_ifixit_client_is_not_built__llm_replay_12(fixtures, settings):
    settings.LLM_PROVIDER = "bedrock"
    write_record("ifixit", {"guideid": 1234}, GUIDE, ifixit_texts=())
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
    write_raw("ifixit", {"guideid": 1234}, record)
    with pytest.raises(ifixit.IfixitRecordError):
        ifixit.guide(1234, replay=True)


@hypothesis_settings(max_examples=30, deadline=None)
@given(asked=st.lists(st.integers(1, 50), min_size=1, max_size=6), recorded=st.sets(st.integers(1, 50)))
def test_a_replayed_guide_is_the_record_written_and_a_missing_one_names_its_key__llm_replay_12(
    asked, recorded
):
    with (
        tempfile.TemporaryDirectory() as root,
        override_settings(FIXTURES_ROOT=Path(root), LLM_RECORD=True),
        llm.recording(),
    ):
        for guideid in recorded:
            write_record("ifixit", {"guideid": guideid}, GUIDE | {"guideid": guideid}, ifixit_texts=())
        for guideid in asked:
            if guideid in recorded:
                assert ifixit.guide(guideid, replay=True)["guideid"] == guideid
            else:
                with pytest.raises(MissingToolRecord) as raised:
                    ifixit.guide(guideid, replay=True)
                assert tool_identity("ifixit", {"guideid": guideid}) in str(raised.value)


@hypothesis_settings(max_examples=60, deadline=None)
@given(lines=guide_lines(), data=st.data())
def test_a_record_that_holds_8_or_more_words_in_a_row_of_ifixit_text_is_refused__llm_replay_8(lines, data):
    line = data.draw(st.sampled_from(lines))
    size = data.draw(st.integers(8, len(line)))
    start = data.draw(st.integers(0, len(line) - size))
    name = " ".join(line[start : start + size])
    texts = ["\n".join(" ".join(words) for words in lines)]
    with (
        tempfile.TemporaryDirectory() as root,
        override_settings(FIXTURES_ROOT=Path(root), LLM_RECORD=True),
        llm.recording(),
    ):
        with pytest.raises(IfixitTextError) as raised:
            write_record(
                "ifixit", {"guideid": 1234}, GUIDE | {"tools": ["Spudger", name]}, ifixit_texts=texts
            )
        assert not list(Path(root).rglob("*.json"))
    assert not set(GUIDE_VOCABULARY) & set(str(raised.value).replace(".", " ").replace(",", " ").split())


@hypothesis_settings(max_examples=60, deadline=None)
@given(lines=guide_lines(), data=st.data())
def test_tool_names_that_share_only_short_phrases_with_the_ifixit_text_are_kept__llm_replay_8_12(lines, data):
    names = []
    for _ in range(data.draw(st.integers(1, 3))):
        line = data.draw(st.sampled_from(lines))
        size = data.draw(st.integers(1, 7))
        start = data.draw(st.integers(0, max(0, len(line) - size)))
        names.append(" ".join(line[start : start + size]))
    texts = ["\n".join(" ".join(words) for words in lines)]
    with (
        tempfile.TemporaryDirectory() as root,
        override_settings(FIXTURES_ROOT=Path(root), LLM_RECORD=True),
        llm.recording(),
    ):
        path = write_record("ifixit", {"guideid": 1234}, GUIDE | {"tools": names}, ifixit_texts=texts)
        assert path is not None
        assert json.loads(path.read_text())["tools"] == names


def test_the_texts_of_an_ifixit_record_are_a_required_argument__llm_replay_8(fixtures):
    """With the default of no texts the guard was a no-op, so a caller that forgot them stored anything."""
    with pytest.raises(TypeError, match="ifixit_texts"):
        write_record("ifixit", {"guideid": 1234}, GUIDE)  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="ifixit_texts"):
        write_record("ifixit_find", FIND, {"match": "none", "guideids": []})  # type: ignore[call-arg]


def test_a_record_of_another_tool_needs_no_ifixit_texts__llm_replay_12(fixtures):
    write_record("fcc_lookup", {"fcc_id": "2AB12-XYZ"}, {"grantee": "Example Corp"})


@pytest.mark.parametrize(
    "record",
    [
        GUIDE | {"title": "Hard drive teardown"},
        GUIDE | {"steps": [{"stepid": 1, "lines": [{"lineid": 11, "caution": False, "text": "Remove it."}]}]},
        GUIDE | {"tools": [{"name": "Spudger", "notes": "Pry gently."}]},
        {key: value for key, value in GUIDE.items() if key != "revisionid"},
    ],
    ids=["guide title", "line text", "tool notes", "live without a revision"],
)
def test_a_guide_record_is_checked_before_it_is_written__llm_replay_12(fixtures, record):
    with pytest.raises(ifixit.IfixitRecordError):
        write_record("ifixit", {"guideid": 1234}, record, ifixit_texts=())
    assert not list(fixtures.rglob("*.json"))


def test_a_guide_search_record_is_checked_before_it_is_written__teardown_1(fixtures):
    with pytest.raises(ifixit.IfixitRecordError):
        write_record("ifixit_find", FIND, {"match": "exact", "guideids": []}, ifixit_texts=())
    assert not list(fixtures.rglob("*.json"))


def test_a_record_holds_what_was_written__llm_replay_12(fixtures):
    write_record("fcc_lookup", {"fcc_id": "2AB12-XYZ"}, {"grantee": "Example Corp"})
    assert read_record("fcc_lookup", {"fcc_id": "2AB12-XYZ"}) == {"grantee": "Example Corp"}


# Seeded records and the guide search (llm-replay requirement 12; teardown source priorities 1 and 2)

FIND = {"brand": "Western Digital", "model": "WD5000AAKX", "category": "3.5in SATA hard drive"}


def test_a_seeded_record_may_leave_out_what_is_not_known__llm_replay_12(fixtures):
    seeded = {key: value for key, value in GUIDE.items() if key not in ("revisionid", "tools", "steps")}
    write_record("ifixit", {"guideid": 1234}, seeded | {"seeded": True}, ifixit_texts=())
    assert ifixit.guide(1234, replay=True)["seeded"] is True
    write_record(
        "ifixit", {"guideid": 1234}, GUIDE | {"seeded": True, "steps": [{}, {"stepid": 2}]}, ifixit_texts=()
    )
    assert len(ifixit.guide(1234, replay=True)["steps"]) == 2


@pytest.mark.parametrize(
    "record",
    [
        {key: value for key, value in GUIDE.items() if key != "revisionid"},
        GUIDE | {"steps": [{"stepid": 1}]},
        GUIDE | {"seeded": False},
        GUIDE | {"seeded": True, "url": None},
        GUIDE | {"seeded": True, "steps": [{"lines": [{"lineid": 11}]}]},
        {key: value for key, value in GUIDE.items() if key != "url"} | {"seeded": True},
    ],
    ids=[
        "live without a revision",
        "live step without lines",
        "seeded false",
        "seeded url null",
        "seeded line without its flag",
        "seeded without a url",
    ],
)
def test_only_a_seeded_record_leaves_out_values__llm_replay_12(fixtures, record):
    write_raw("ifixit", {"guideid": 1234}, record)
    with pytest.raises(ifixit.IfixitRecordError):
        ifixit.guide(1234, replay=True)


def test_the_guide_search_replays_its_record__teardown_1(fixtures):
    write_record("ifixit_find", FIND, {"match": "family", "guideids": [159818, 168938]}, ifixit_texts=())
    assert ifixit.find_guides(*FIND.values(), replay=True) == {
        "match": "family",
        "guideids": [159818, 168938],
    }
    with pytest.raises(MissingToolRecord, match="tool ifixit_find"):
        ifixit.find_guides("Western Digital", "WD5000AAKS", "3.5in SATA hard drive", replay=True)


def test_the_live_guide_search_is_not_built__teardown_1(fixtures, settings):
    settings.LLM_PROVIDER = "bedrock"
    write_record("ifixit_find", FIND, {"match": "none", "guideids": []}, ifixit_texts=())
    with pytest.raises(ifixit.LiveIfixitNotBuilt):
        ifixit.find_guides(*FIND.values())


@pytest.mark.parametrize(
    "record",
    [
        {"match": "model", "guideids": [1]},
        {"match": "none", "guideids": [1]},
        {"match": "exact", "guideids": []},
        {"match": "exact", "guideids": [1, 1]},
        {"match": "exact", "guideids": [True]},
        {"match": "exact", "guideids": [1], "titles": ["How to open it"]},
    ],
    ids=["unknown level", "none with a guide", "exact with none", "repeated id", "flag as id", "titles"],
)
def test_a_guide_search_record_holds_a_level_and_guide_ids_only__teardown_1(fixtures, record):
    write_raw("ifixit_find", FIND, record)
    with pytest.raises(ifixit.IfixitRecordError):
        ifixit.find_guides(*FIND.values(), replay=True)


def test_a_live_record_is_written_only_inside_the_recording_context_with_LLM_RECORD__llm_replay_6_12(
    settings, tmp_path
):
    settings.FIXTURES_ROOT = tmp_path
    arguments = {"fcc_id": "2AB12-XYZ"}
    settings.LLM_RECORD = True
    assert write_record("fcc_lookup", arguments, {"grantee": "Example Corp"}) is None
    with llm.recording():
        settings.LLM_RECORD = False
        assert write_record("fcc_lookup", arguments, {"grantee": "Example Corp"}) is None
        settings.LLM_RECORD = True
        assert write_record("fcc_lookup", arguments, {"grantee": "Example Corp"}) is not None
    assert read_record("fcc_lookup", arguments) == {"grantee": "Example Corp"}
