"""Property tests of the teardown spec that no other test file holds (design.md, properties 5 to 12)."""

import copy
import shutil
from pathlib import Path

import pytest
from django.conf import settings
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents import llm
from agents.llm import providers
from agents.llm.guard import MIN_RUN_WORDS, IfixitTextError
from agents.llm.tests.helpers import FakeClient
from agents.teardown import request, rules
from agents.teardown.run import Teardown, prompt_inputs, run
from agents.teardown.tests.test_rules import GUIDE, valid_cases
from agents.tools.template_match import match_template
from jobs import demo
from jobs.models import Job

EXAMPLE = demo.recorded_output("parts_list")
INPUTS = {"verified_product": demo.recorded_output("verified_product")}
COMMITTED = Path(settings.FIXTURES_ROOT)


# Requirements 1.2 and 1.3: the source level is code's


@hypothesis_settings(max_examples=60, deadline=None)
@given(
    case=valid_cases(),
    with_guide=st.booleans(),
    with_template=st.booleans(),
    level=st.sampled_from(["exact", "family", "category"]),
    claimed=st.sampled_from(["exact", "family", "category", "template", "none"]),
)
def test_source_match_is_code_s_whatever_the_model_claimed__teardown_1_2_1_3(
    case, with_guide, with_template, level, claimed
):
    parts_list, base = case
    found = rules.Found(
        guides=base.guides if with_guide else {},
        match=level if with_guide else "none",
        template=(base.template or {"category": "widget", "parts": []}) if with_template else None,
    )
    parts_list["device"]["source_match"] = claimed
    expected = level if with_guide else "template" if with_template else "none"
    assert rules.settle(parts_list, found)["device"]["source_match"] == expected
    mismatch = [p for p in rules.problems(parts_list, found) if "device.source_match" in p]
    assert bool(mismatch) == (not with_guide and with_template and claimed != "template")


# Requirement 9.1: the matcher (docs/kiro-inputs/teardown.md, properties)

alias_text = st.text(alphabet="ab ", min_size=1, max_size=6).filter(str.strip)
template_sets = st.dictionaries(
    st.sampled_from(["t_one", "t_two", "t_three", "t_four"]),
    st.lists(alias_text, min_size=1, max_size=4),
    min_size=1,
).map(lambda entries: [{"category": name, "aliases": aliases} for name, aliases in entries.items()])


@hypothesis_settings(max_examples=300, deadline=None)
@given(category=st.text(alphabet="abAB ", max_size=14), templates=template_sets)
def test_the_longest_matching_alias_wins_and_a_tie_or_no_match_yields_no_template__teardown_9_1(
    category, templates
):
    text = category.lower()
    best = {t["category"]: max((len(a) for a in t["aliases"] if a in text), default=0) for t in templates}
    result = match_template(category, templates)
    top = max(best.values())
    winners = sorted(name for name, length in best.items() if length == top)
    if top == 0:
        assert (result.match, result.template_category) == ("none", None)
        assert result.options == tuple(sorted(best))
    elif len(winners) == 1:
        assert (result.match, result.template_category, result.options) == ("unique", winners[0], ())
        assert all(
            best[result.template_category] > length for name, length in best.items() if name != winners[0]
        )
    else:
        assert (result.match, result.template_category, result.options) == ("tie", None, tuple(winners))


# Requirements 10.1 and 7.2: "none of these"


def test_after_none_of_these_every_part_is_low_and_no_template_source_stays__teardown_7_2_10_1(fixtures):
    job = Job(replay=True, template_category="none")
    answer = copy.deepcopy(EXAMPLE)
    answer["sources"] = [entry for entry in answer["sources"] if entry["kind"] != "template"]
    for part in answer["parts"]:
        part["salvage_value"], part["reusable_as"] = "high", ["a stand-in"]
        if part["source"] == "T1":
            part["source"], part["basis"] = "S1", "inference"
    for entry in [*answer["fasteners"], *answer["hazards"]]:
        if entry.get("source") == "T1":
            entry["source"] = "S1"
    llm.seed(llm.make_call("teardown", prompt_inputs(job, INPUTS), Teardown), answer)
    assert request.NO_TEMPLATE in [b.text for b in prompt_inputs(job, INPUTS) if isinstance(b, llm.Text)]
    settled = run(job, INPUTS)["parts_list"]
    assert {(p["salvage_value"], tuple(p["reusable_as"])) for p in settled["parts"]} == {("low", ())}
    assert not [entry for entry in settled["sources"] if entry["kind"] == "template"]
    # An answer that still lists the template is refused.
    assert rules.problems(EXAMPLE, rules.Found(guides={}, template=None))


@pytest.fixture
def fixtures(settings, tmp_path) -> Path:
    shutil.copytree(COMMITTED / "tools", tmp_path / "tools")
    settings.FIXTURES_ROOT = tmp_path
    return tmp_path


# Settling twice changes nothing (design property 9)


@hypothesis_settings(max_examples=80, deadline=None)
@given(case=valid_cases())
def test_settling_a_settled_list_changes_nothing__teardown_1_4_6_1(case):
    parts_list, found = case
    once = rules.settle(parts_list, found)
    assert rules.settle(once, found) == once
    assert rules.problems(once, found) == []
    assert all(
        part.get("basis") in ("inference", "template")
        or rules.cited(part, {s["id"]: s for s in once["sources"]})
        for part in once["parts"]
    )


# Source pointers (requirement 5.1)

anchors = st.one_of(
    st.integers(1, 99).map("step{}".format),
    st.tuples(st.integers(1, 50), st.integers(1, 50)).map(lambda pair: "step{}-{}".format(*pair)),
    st.integers(1, 9999).map("line{}".format),
)


@given(
    groups=st.lists(
        st.tuples(st.from_regex(r"[A-Z][0-9]{1,2}", fullmatch=True), st.lists(anchors, max_size=3)),
        min_size=1,
        max_size=3,
    )
)
def test_a_pointer_text_reads_back_as_the_ids_and_anchors_it_was_made_from__teardown_5_1(groups):
    text = ",".join(
        source_id if not names else f"{source_id}#{','.join(names)}" for source_id, names in groups
    )
    assert rules.pointers(text) == [(source_id, list(names)) for source_id, names in groups]


@given(text=st.text(alphabet="S1T#,-step line9 ", max_size=14))
def test_reading_a_pointer_text_never_raises__teardown_5_1(text):
    parsed = rules.pointers(text)
    assert parsed is None or all(source_id and source_id[0].isalpha() for source_id, _ in parsed)


# Requirement 2.1: no iFixit text in a stored fixture

GUIDE_WORDS = [f"word{n}" for n in range(24)]


@pytest.mark.parametrize("run_length", [1, MIN_RUN_WORDS - 1, MIN_RUN_WORDS, 20])
def test_a_recorded_answer_that_copies_8_words_of_the_guide_is_refused__teardown_2_1(
    run_length, fixtures, settings, monkeypatch
):
    guide = {"guideid": 1001, "revisionid": 7, "url": "https://www.ifixit.com/Guide/1001", "authors": ["A"],
             "license": "CC BY-NC-SA 3.0", "tools": [], "steps": []}  # fmt: skip
    found = rules.Found(guides={1001: guide}, match="exact", template=None)
    blocks = request.blocks(INPUTS["verified_product"], found, {1001: " ".join(GUIDE_WORDS)})
    answer = copy.deepcopy(EXAMPLE)
    answer["hazards"][0]["kind"] = " ".join(GUIDE_WORDS[:run_length])
    settings.LLM_PROVIDER, settings.LLM_RECORD = "bedrock", True
    monkeypatch.setattr(providers, "make_client", lambda call: FakeClient(Teardown.model_validate(answer)))
    with llm.recording():
        if run_length >= MIN_RUN_WORDS:
            with pytest.raises(IfixitTextError):
                llm.run("teardown", blocks, Teardown)
            assert not (fixtures / "teardown").exists()
        else:
            llm.run("teardown", blocks, Teardown)
            assert len(list((fixtures / "teardown").glob("*.json"))) == 1


# Requirement 4.2: a guide's words never reach the key


@hypothesis_settings(max_examples=40, deadline=None)
@given(first=st.text(max_size=40), second=st.text(max_size=40))
def test_the_key_is_the_same_for_any_guide_text__teardown_4_2(first, second):
    found = rules.Found(guides={GUIDE: {"guideid": GUIDE, "revisionid": 3, "url": "u", "authors": [],
                                        "license": "l"}}, match="exact")  # fmt: skip
    verified = INPUTS["verified_product"]
    keys = {
        llm.call_key(llm.make_call("teardown", request.blocks(verified, found, {GUIDE: text}), Teardown))
        for text in (first, second)
    }
    assert len(keys) == 1
