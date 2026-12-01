"""The Teardown's checks and what code settles (teardown requirements 3, 5, 6, 7, 9, source priorities 1, 2
and 5, invariant 3 of contracts.md, and the spec's properties)."""

import copy
import graphlib
import json
from typing import Any

import pytest
from django.conf import settings
from hypothesis import assume, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents.teardown import rules
from contracts.parts_list_schema import PartsList
from jobs import demo
from jobs.validation import validate

EXAMPLE = demo.recorded_output("parts_list")
HDD_TEMPLATE = json.loads((settings.DATA_ROOT / "templates" / "categories" / "hdd_35.json").read_text())
# The demo's guide records as committed in fixtures/tools/ifixit/: S1 has 15 steps and an empty tools list; S2
# leaves its steps and tools out, because the repository does not know them.
S1_RECORD = {
    "seeded": True,
    "guideid": 159818,
    "url": "https://www.ifixit.com/Teardown/WD+Blue+Hard+Drive+Teardown/159818",
    "authors": ["Wieli"],
    "license": "CC BY-NC-SA 3.0",
    "tools": [],
    "steps": [{} for _ in range(15)],
}
S2_RECORD = {
    "seeded": True,
    "guideid": 168938,
    "url": "https://www.ifixit.com/Guide/How+To+Open+A+Desktop+Hard+Drive/168938",
    "authors": ["gamer_Kat"],
    "license": "CC BY-NC-SA 3.0",
}
DEMO = rules.Found(guides={159818: S1_RECORD, 168938: S2_RECORD}, match="family", template=HDD_TEMPLATE)


def example() -> dict[str, Any]:
    return copy.deepcopy(EXAMPLE)


def part(parts_list: dict[str, Any], part_id: str) -> dict[str, Any]:
    return next(entry for entry in parts_list["parts"] if entry["id"] == part_id)


def source(parts_list: dict[str, Any], source_id: str) -> dict[str, Any]:
    return next(entry for entry in parts_list["sources"] if entry["id"] == source_id)


# The hand-written example


def test_the_example_follows_every_rule__teardown_5():
    assert rules.problems(EXAMPLE) == []
    assert rules.problems(EXAMPLE, DEMO) == []


def test_settling_leaves_the_example_unchanged__teardown_3_6_7():
    """The demo chain's later fixtures are keyed by this PartsList, so code must not change it."""
    assert rules.settle(EXAMPLE, DEMO) == EXAMPLE


# Requirement 5: an extraction is rejected unless its references hold


def _break(change) -> dict[str, Any]:
    broken = example()
    change(broken)
    return broken


REJECTED = [
    ("a step the guide lacks", lambda pl: part(pl, "pcb").update(source="S1#step16"), "lacks; it has 15"),
    ("no step or line", lambda pl: part(pl, "pcb").update(source="S1#photo1"), "names no step or line"),
    ("a backwards range", lambda pl: part(pl, "pcb").update(source="S1#step4-2"), "not a step range"),
    ("step zero", lambda pl: part(pl, "pcb").update(source="S1#step0"), "not a step range"),
    ("an unknown source", lambda pl: part(pl, "pcb").update(source="S9#step2"), "S9, which sources does not"),
    (
        "an unknown part in an access_path",
        lambda pl: part(pl, "head_dock").update(access_path=["lid", "bezel"]),
        "bezel, which is not a part",
    ),
    ("a part before itself", lambda pl: part(pl, "lid").update(access_path=["lid"]), "lists itself"),
    ("a cycle", lambda pl: part(pl, "lid").update(access_path=["head_dock"]), "cycle"),
    (
        "an incomplete access_path",
        lambda pl: part(pl, "head_flex_block").update(access_path=["vcm_top_plate"]),
        "lists vcm_top_plate but not lid",
    ),
    (
        "an access_path against the step order",
        lambda pl: part(pl, "lid").update(source="S1#step7"),
        "head_dock comes off at S1 step 6, but its access_path names lid, which comes off later",
    ),
    (
        "a fastener for no part",
        lambda pl: pl["fasteners"][0].update({"for": "screen"}),
        "screen, which is not",
    ),
    ("a hazard on no part", lambda pl: pl["hazards"][0].update(part="screen"), "screen, which is not a part"),
    (
        "a fastener source that is no pointer",
        lambda pl: pl["fasteners"][1].update(source="step 2 of the guide"),
        "is not a source pointer",
    ),
    ("a repeated part id", lambda pl: part(pl, "head_dock").update(id="lid"), "part id lid appears more"),
    ("a repeated source id", lambda pl: source(pl, "S3").update(id="S2"), "source id S2 appears more"),
]


@pytest.mark.parametrize(("change", "message"), [case[1:] for case in REJECTED], ids=[c[0] for c in REJECTED])
def test_an_extraction_whose_references_do_not_hold_is_rejected__teardown_5(change, message):
    found = rules.problems(_break(change), DEMO)
    assert any(message in problem for problem in found), found


def test_a_guide_the_request_did_not_carry_is_rejected__teardown_5():
    broken = _break(lambda pl: source(pl, "S2").update(guideid=4321))
    assert any(
        "guide 4321, which the request did not carry" in problem for problem in rules.problems(broken, DEMO)
    )
    # Without the request, the answer alone cannot show it.
    assert rules.problems(broken) == []


LINED = {
    "guideid": 1001,
    "revisionid": 7,
    "url": "https://www.ifixit.com/Guide/1001",
    "authors": ["A. Fixer"],
    "license": "CC BY-NC-SA 3.0",
    "tools": [],
    "steps": [
        {"stepid": 501, "lines": [{"lineid": 11, "caution": False}, {"lineid": 12, "caution": True}]},
        {"stepid": 502, "lines": [{"lineid": 21, "caution": False}]},
    ],
}


def lined_list(*sources: str) -> dict[str, Any]:
    """A two-part list on guide 1001: the cover at the first source, the board behind it at the second."""
    entry = {"salvage_value": "low", "reusable_as": [], "qty": 1}
    return {
        "device": {"brand": "Acme", "model": "X1", "source_match": "exact"},
        "sources": [{"id": "S1", "kind": "ifixit_guide", "guideid": 1001}],
        "parts": [
            {"id": "cover", "name": "Cover", "access_path": [], "source": sources[0]} | entry,
            {"id": "board", "name": "Board", "access_path": ["cover"], "source": sources[1]} | entry,
        ],
        "fasteners": [],
        "tools_required": [],
        "hazards": [],
    }


ON_GUIDE_1001 = rules.Found(guides={1001: LINED}, match="exact")


def test_every_line_id_exists_in_the_guide__teardown_5():
    assert rules.problems(lined_list("S1#line12", "S1#line21"), ON_GUIDE_1001) == []
    found = rules.problems(lined_list("S1#line13", "S1#line21"), ON_GUIDE_1001)
    assert found == ["part cover: S1#line13 names a line that guide 1001 does not have"]


def test_a_line_counts_at_its_step_in_the_step_order__teardown_5():
    # Line 21 is in step 2 and line 11 in step 1: the board behind the cover may not come off first.
    found = rules.problems(lined_list("S1#line21", "S1#line11"), ON_GUIDE_1001)
    assert any("which comes off later, at step 2" in problem for problem in found), found


def test_a_seeded_record_that_leaves_out_its_steps_cannot_refuse_a_step__teardown_5():
    """S2's record leaves its steps out: the repository does not know how many the guide has."""
    unchecked = _break(lambda pl: pl["fasteners"][0].update(source="S1#step4,S2#step40"))
    assert rules.problems(unchecked, DEMO) == []


# Requirement 6 and invariant 3: basis and grounding


def test_a_template_part_carries_basis_template_and_only_it_does__teardown_6():
    unmarked = _break(lambda pl: part(pl, "spindle_motor").pop("basis"))
    assert "part spindle_motor comes from the template, so its basis is template" in rules.problems(unmarked)
    misplaced = _break(lambda pl: part(pl, "pcb").update(basis="template"))
    assert "part pcb has basis template, so its source is the template's id" in rules.problems(misplaced)


@pytest.mark.parametrize("pointer", ["S3", "S1"])
def test_a_part_without_a_citation_carries_basis_inference__teardown_6(pointer):
    # S3 is a web page and "S1" names the guide but no step: neither says where the part is supported.
    uncited = _break(lambda pl: part(pl, "lid").update(source=pointer, basis="cited"))
    assert rules.problems(uncited, DEMO) == []
    assert part(rules.settle(uncited, DEMO), "lid")["basis"] == "inference"


def test_a_part_with_a_citation_keeps_the_basis_it_has__teardown_6():
    settled = rules.settle(EXAMPLE, DEMO)
    assert "basis" not in part(settled, "lid")
    assert part(settled, "vcm_top_plate")["basis"] == "inference"


def test_an_ungrounded_part_is_rejected__invariant_3():
    ungrounded = _break(lambda pl: part(pl, "lid").update(source="S7#step4"))
    assert "part lid points at S7, which sources does not list" in rules.problems(ungrounded)


# Requirement 7: salvage value and reuse come from the template


def test_salvage_value_and_reuse_come_from_the_template_even_with_a_guide__teardown_7():
    answer = _break(lambda pl: part(pl, "lid").update(salvage_value="low", reusable_as=["coaster"]))
    # templates/categories/hdd_35.json: the top cover is "medium", reusable as a clock backplate.
    assert part(rules.settle(answer, DEMO), "lid")["salvage_value"] == "medium"
    assert part(rules.settle(answer, DEMO), "lid")["reusable_as"] == ["clock backplate"]


def test_a_part_the_template_does_not_list_keeps_the_models_values__teardown_7():
    extra = {
        "id": "label_sticker",
        "name": "Label sticker",
        "qty": 1,
        "salvage_value": "medium",
        "reusable_as": ["note"],
        "access_path": [],
        "source": "S1#step4",
        "basis": "inference",
    }
    answer = _break(lambda pl: pl["parts"].append(extra))
    assert part(rules.settle(answer, DEMO), "label_sticker") == extra


def test_with_no_template_every_part_is_low_with_no_reuse__teardown_7():
    no_template = rules.Found(guides=DEMO.guides, match="family", template=None)
    settled = rules.settle(EXAMPLE, no_template)
    assert {(entry["salvage_value"], tuple(entry["reusable_as"])) for entry in settled["parts"]} == {
        ("low", ())
    }


# Requirement 9: the settled template is the one template source


def test_the_template_source_names_the_settled_template__teardown_9():
    wrong = _break(lambda pl: source(pl, "T1").update(ref="templates/categories/drive_25.json"))
    assert rules.problems(wrong, DEMO) == [
        "sources must list the settled template once, as kind template with ref "
        "templates/categories/hdd_35.json"
    ]
    twice = _break(lambda pl: pl["sources"].append({"id": "T2", "kind": "template", "ref": "x.json"}))
    assert any("lists 2 templates" in problem for problem in rules.problems(twice))


def test_after_none_of_these_no_template_source_is_listed__teardown_9():
    no_template = rules.Found(guides=DEMO.guides, match="family", template=None)
    assert "the user picked none of the templates, so sources lists no template source" in rules.problems(
        EXAMPLE, no_template
    )


# Requirement 3 and source priorities 1, 2 and 5: what code takes from the guides


def test_every_tool_in_a_guides_tools_list_reaches_tools_required__teardown_3():
    tooled = rules.Found(guides={159818: S1_RECORD | {"tools": ["Spudger", "TR8 Torx Screwdriver"]}})
    settled = rules.settle(EXAMPLE, tooled)
    # "spudger" is already there in another case; the screwdriver is new.
    assert settled["tools_required"] == ["Torx T8", "Torx T6", "Torx T4", "spudger", "TR8 Torx Screwdriver"]


def test_an_ifixit_source_takes_its_references_from_the_guide_record__teardown_1():
    answer = _break(lambda pl: source(pl, "S1").update(url="https://www.ifixit.com/Guide/1", authors=["Me"]))
    settled = source(rules.settle(answer, DEMO), "S1")
    assert (settled["url"], settled["authors"]) == (S1_RECORD["url"], ["Wieli"])
    revised = rules.Found(guides={159818: S1_RECORD | {"revisionid": 4242}}, match="family")
    assert source(rules.settle(EXAMPLE, revised), "S1")["revisionid"] == 4242


@pytest.mark.parametrize(
    ("found", "level"),
    [
        (rules.Found(guides=DEMO.guides, match="exact", template=HDD_TEMPLATE), "exact"),
        (rules.Found(guides=DEMO.guides, match="category", template=HDD_TEMPLATE), "category"),
        (rules.Found(guides={}, match="none", template=HDD_TEMPLATE), "template"),
    ],
    ids=["priority 1", "priority 2, category", "priority 5"],
)
def test_source_match_is_the_level_the_guides_were_found_at__teardown_priorities(found, level):
    assert rules.settle(EXAMPLE, found)["device"]["source_match"] == level


@pytest.mark.parametrize("name", rules.GUIDE_REFERENCES)
def test_a_reference_the_guide_record_lacks_is_removed_from_its_source__teardown_1(name):
    """The model may invent a revision id or any other reference; only a record holds the real one."""
    held = {key: value for key, value in S2_RECORD.items() if key != name}
    found = rules.Found(guides={159818: S1_RECORD, 168938: held}, match="family", template=HDD_TEMPLATE)
    invented = {
        "url": "https://www.ifixit.com/Guide/1",
        "authors": ["Me"],
        "license": "MIT",
        "revisionid": 999,
    }
    answer = _break(lambda pl: source(pl, "S2").update({name: invented[name]}))
    settled = rules.settle(answer, found)
    assert name not in source(settled, "S2")
    assert source(settled, "S1") == source(EXAMPLE, "S1")  # a record that holds everything changes nothing


def test_an_invented_revision_id_goes_when_the_record_has_none__teardown_1():
    answer = _break(lambda pl: source(pl, "S2").update(revisionid=999))
    assert "revisionid" not in source(rules.settle(answer, DEMO), "S2")


@pytest.mark.parametrize("claimed", ["exact", "family", "category", "template", "none"])
def test_with_no_guide_and_no_template_the_answer_is_accepted_and_source_match_is_none__teardown_priorities(
    claimed,
):
    """A job where the user picked none of the templates and no guide was found must be able to finish: the
    answer is not rejected over source_match, and code settles it as "none" whatever the model said."""
    answer = _break(lambda pl: pl["device"].update(source_match=claimed))
    found = rules.Found()
    assert not any("source_match" in problem for problem in rules.problems(answer, found))
    assert rules.settle(answer, found)["device"]["source_match"] == "none"


def test_none_is_a_value_the_schema_and_the_generated_model_accept__teardown_priorities():
    from contracts.parts_list_schema import PartsList

    answer = _break(lambda pl: pl["device"].update(source_match="none"))
    assert PartsList.model_validate(answer).device.source_match.value == "none"


@pytest.mark.parametrize("claimed", ["exact", "family", "category"])
def test_a_match_to_a_guide_is_rejected_when_the_request_carried_none__teardown_priorities(claimed):
    answer = _break(lambda pl: pl["device"].update(source_match=claimed))
    no_guide = rules.Found(template=HDD_TEMPLATE)
    assert any("source_match" in problem for problem in rules.problems(answer, no_guide))
    ok = _break(lambda pl: pl["device"].update(source_match="template"))
    assert not any("source_match" in problem for problem in rules.problems(ok, no_guide))


def test_a_match_claim_is_not_judged_without_the_request__teardown_5():
    answer = _break(lambda pl: pl["device"].update(source_match="exact"))
    assert not any("source_match" in problem for problem in rules.problems(answer))


# Properties, on lists drawn through the generated PartsList model

ids = st.from_regex(r"[a-z][a-z0-9_]{0,6}", fullmatch=True)
words = st.text(alphabet="abcdefgh xyz", min_size=1, max_size=12).filter(str.strip)
severities = st.sampled_from(["low", "medium", "high"])
GUIDE = 9001


@st.composite
def valid_cases(draw: st.DrawFn) -> tuple[dict[str, Any], rules.Found]:
    """A PartsList that follows the rules by construction, and the request it answers.

    The parts come off in list order. Each one's access_path is the full chain of earlier parts, and the steps
    the guide parts cite never go down along that order. Some parts come from the template instead.
    """
    names = draw(st.lists(ids, min_size=1, max_size=7, unique=True))
    paths: dict[str, list[str]] = {}
    for index, name in enumerate(names):
        direct = draw(st.lists(st.sampled_from(names[:index]), unique=True)) if index else []
        chain = set(direct).union(*(paths[earlier] for earlier in direct))
        paths[name] = [earlier for earlier in names if earlier in chain]
    step_count = draw(st.integers(len(names), len(names) + 4))
    steps = sorted(draw(st.lists(st.integers(1, step_count), min_size=len(names), max_size=len(names))))
    record = {
        "guideid": GUIDE,
        "revisionid": draw(st.integers(1, 10**6)),
        "url": f"https://www.ifixit.com/Guide/{GUIDE}",
        "authors": draw(st.lists(words, min_size=1, max_size=2)),
        "license": "CC BY-NC-SA 3.0",
        "tools": draw(st.lists(words, max_size=3)),
        # Step n holds lines 10n and 10n + 1.
        "steps": [
            {
                "stepid": 100 + number,
                "lines": [{"lineid": 10 * number + j, "caution": j == 1} for j in (0, 1)],
            }
            for number in range(1, step_count + 1)
        ],
    }
    with_template = draw(st.booleans())
    from_template = set(draw(st.lists(st.sampled_from(names), unique=True))) if with_template else set()
    parts = []
    for name, step in zip(names, steps, strict=True):
        entry = {
            "id": name,
            "name": name.replace("_", " "),
            "qty": draw(st.integers(1, 4)),
            "salvage_value": draw(severities),
            "reusable_as": draw(st.lists(words, max_size=2)),
            "access_path": paths[name],
        }
        if name in from_template:
            entry |= {"source": "T1", "basis": "template"}
        else:
            entry["source"] = draw(st.sampled_from([f"S1#step{step}", f"S1#line{10 * step + 1}"]))
            basis = draw(st.sampled_from([None, "inference", "cited"]))
            entry |= {"basis": basis} if basis else {}
        parts.append(entry)
    sources: list[dict[str, Any]] = [
        {
            "id": "S1",
            "kind": "ifixit_guide",
            "guideid": GUIDE,
            "url": record["url"],
            "license": "CC BY-NC-SA 3.0",
        }
    ]
    template = None
    if with_template:
        listed = from_template | set(draw(st.lists(st.sampled_from(names), unique=True)))
        template = {
            "category": "widget",
            "parts": [
                {
                    "id": name,
                    "salvage_value": draw(severities),
                    "reusable_as": draw(st.lists(words, max_size=2)),
                }
                for name in sorted(listed)
            ],
        }
        sources.append({"id": "T1", "kind": "template", "ref": rules.template_ref("widget")})
    first = draw(st.integers(1, step_count))
    raw = {
        "device": {"brand": draw(words), "model": draw(words), "source_match": "family"},
        "sources": sources,
        "parts": parts,
        "fasteners": [
            {
                "type": "Torx T8",
                "count": draw(st.integers(1, 8)),
                "for": draw(st.sampled_from(names)),
                "source": f"S1#step{first}-{draw(st.integers(first, step_count))}",
            }
            for _ in range(draw(st.integers(0, 3)))
        ],
        "tools_required": draw(st.lists(words, max_size=3)),
        "hazards": [
            {"part": draw(st.sampled_from(names)), "kind": draw(words), "severity": draw(severities)}
            | ({"source": "T1"} if with_template else {})
            for _ in range(draw(st.integers(0, 2)))
        ],
    }
    parts_list = PartsList.model_validate(raw).model_dump(mode="json", by_alias=True, exclude_unset=True)
    found = rules.Found(
        guides={GUIDE: record}, match=draw(st.sampled_from(["exact", "family"])), template=template
    )
    return parts_list, found


@hypothesis_settings(max_examples=80, deadline=None)
@given(case=valid_cases())
def test_a_list_that_follows_the_rules_passes_and_settles_to_a_valid_parts_list__teardown_5(case):
    parts_list, found = case
    assert rules.problems(parts_list, found) == []
    validate("parts_list", rules.settle(parts_list, found))


@hypothesis_settings(max_examples=60, deadline=None)
@given(case=valid_cases(), data=st.data())
def test_no_cyclic_access_path_ever_passes__teardown_5(case, data):
    parts_list, found = case
    later = [entry for entry in parts_list["parts"] if entry["access_path"]]
    assume(later)
    waiting = data.draw(st.sampled_from(later))
    blocker = part(parts_list, data.draw(st.sampled_from(waiting["access_path"])))
    blocker["access_path"] = [*blocker["access_path"], waiting["id"]]
    assert any("cycle" in problem for problem in rules.problems(parts_list, found))


@hypothesis_settings(max_examples=60, deadline=None)
@given(case=valid_cases(), data=st.data())
def test_a_step_or_line_the_guide_lacks_never_passes__teardown_5(case, data):
    parts_list, found = case
    cited = [entry for entry in parts_list["parts"] if entry["source"].startswith("S1#")]
    assume(cited)
    step_count = len(found.guides[GUIDE]["steps"])
    missing = data.draw(
        st.sampled_from([f"S1#step{step_count + 1}", f"S1#line{10 * step_count + 2}", "S1#line9"])
    )
    data.draw(st.sampled_from(cited))["source"] = missing
    assert rules.problems(parts_list, found) != []


@hypothesis_settings(max_examples=60, deadline=None)
@given(case=valid_cases())
def test_salvage_value_and_reuse_follow_the_template__teardown_7(case):
    parts_list, found = case
    settled = rules.settle(parts_list, found)
    if found.template is None:
        assert all((p["salvage_value"], p["reusable_as"]) == ("low", []) for p in settled["parts"])
        return
    listed = {entry["id"]: entry for entry in found.template["parts"]}
    for before, after in zip(parts_list["parts"], settled["parts"], strict=True):
        expected = listed.get(before["id"], before)
        assert (after["salvage_value"], after["reusable_as"]) == (
            expected["salvage_value"],
            expected["reusable_as"],
        )


@hypothesis_settings(max_examples=60, deadline=None)
@given(case=valid_cases())
def test_every_guide_tool_reaches_tools_required__teardown_3(case):
    parts_list, found = case
    settled = rules.settle(parts_list, found)["tools_required"]
    assert settled[: len(parts_list["tools_required"])] == parts_list["tools_required"]
    assert {tool.casefold() for tool in found.guides[GUIDE]["tools"]} <= {tool.casefold() for tool in settled}


@hypothesis_settings(max_examples=60, deadline=None)
@given(case=valid_cases(), extra=st.booleans())
def test_sources_hold_the_settled_template_once_or_never__teardown_9(case, extra):
    parts_list, found = case
    templates = [entry for entry in parts_list["sources"] if entry["kind"] == "template"]
    if found.template is None:
        assert templates == []
    else:
        assert [entry["ref"] for entry in templates] == [rules.template_ref(found.template["category"])]
    # A second template source, or one after "none of these", never passes.
    if extra or found.template is not None:
        parts_list["sources"].append({"id": "T9", "kind": "template", "ref": rules.template_ref("other")})
    else:
        found = rules.Found(
            guides=found.guides, match=found.match, template={"category": "widget", "parts": []}
        )
    assert rules.problems(parts_list, found) != []


# Invariant 3 on lists whose pointers and access paths are drawn freely


@st.composite
def free_parts_lists(draw: st.DrawFn) -> dict[str, Any]:
    """PartsLists drawn through the generated model, with ids from small pools, so that pointers sometimes
    resolve and access paths sometimes loop."""
    source_ids = draw(
        st.lists(st.sampled_from(["S1", "S2", "S3", "T1"]), min_size=1, max_size=3, unique=True)
    )
    names = draw(st.lists(st.sampled_from(["lid", "pcb", "base", "motor", "arm"]), min_size=1, unique=True))
    anchors = st.sampled_from(["", "#step1", "#step2", "#line5"])
    raw = {
        "device": {"brand": "Acme", "model": "X1", "source_match": "family"},
        "sources": [
            {
                "id": name,
                "kind": "template" if name == "T1" else draw(st.sampled_from(["ifixit_guide", "web"])),
            }
            for name in source_ids
        ],
        "parts": [
            {
                "id": name,
                "name": name,
                "qty": 1,
                "salvage_value": "low",
                "reusable_as": [],
                "access_path": draw(st.lists(st.sampled_from(names), unique=True, max_size=3)),
                "source": draw(st.sampled_from(["S1", "S2", "S3", "S4", "T1"])) + draw(anchors),
            }
            | (
                {"basis": basis}
                if (basis := draw(st.sampled_from([None, "cited", "inference", "template"])))
                else {}
            )
            for name in names
        ],
        "fasteners": [],
        "tools_required": [],
        "hazards": [],
    }
    return PartsList.model_validate(raw).model_dump(mode="json", by_alias=True, exclude_unset=True)


@hypothesis_settings(max_examples=150, deadline=None)
@given(parts_list=free_parts_lists())
def test_a_list_that_passes_is_grounded_and_acyclic__invariant_3_teardown_5(parts_list):
    if rules.problems(parts_list):
        return
    source_ids = {entry["id"] for entry in parts_list["sources"]}
    for entry in parts_list["parts"]:
        assert entry.get("basis") in ("inference", "template") or entry["source"].split("#")[0] in source_ids
    graph = {entry["id"]: entry["access_path"] for entry in parts_list["parts"]}
    tuple(graphlib.TopologicalSorter(graph).static_order())  # raises CycleError on a cycle


@hypothesis_settings(max_examples=150, deadline=None)
@given(parts_list=free_parts_lists())
def test_a_part_with_no_basis_and_a_dangling_source_never_passes__invariant_3(parts_list):
    source_ids = {entry["id"] for entry in parts_list["sources"]}
    dangling = [
        entry
        for entry in parts_list["parts"]
        if "basis" not in entry and entry["source"].split("#")[0] not in source_ids
    ]
    assert not dangling or rules.problems(parts_list) != []
