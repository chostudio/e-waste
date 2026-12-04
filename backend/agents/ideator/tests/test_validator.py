"""Property tests of the Ideator's validator (ideator requirements 2 and 3; invariants 1, 2).

Inputs come from small id pools, so that collisions (an unknown id, a forbidden id, a tool in another case)
happen often. Every artifact is checked against the generated model of its contract before a test uses it.
The oracle below is written from the requirements, not from validator.check.
"""

import json
from pathlib import Path

from hypothesis import example, given, settings
from hypothesis import strategies as st

from agents.ideator import validator
from contracts.build_ideas_schema import BuildIdeas
from contracts.parts_list_schema import PartsList
from contracts.safety_report_schema import SafetyReport
from contracts.user_inventory_schema import UserInventory

ROOT = Path(__file__).resolve().parents[4]
EXAMPLES = ROOT / "schemas" / "examples" / "hdd_demo"
PROPOSALS = json.loads((ROOT / "fixtures" / "demo" / "ideator_round1_proposals.json").read_text())

PART_POOL = ["platter_1", "lid", "base", "spindle", "head_arm", "magnet_a", "pcb"]
INV_POOL = ["inv_clock", "inv_washers", "inv_battery", "inv_glue"]
TOOL_POOL = ["drill", "  Drill ", "DRILL", "Torx T8", "torx t8 ", "spudger", "soldering iron"]
FLAGS = ["weapon", "high_voltage", "salvaged_cell_power"]
CLASSES = [
    "lithium_cell",
    "button_cell",
    "flash_capacitor",
    "mains_psu_internal",
    "loose_magnets",
    "lead_solder",
]
PLAIN_WORDS = ["Platter clock", "Fridge magnets", "Desk organiser", "Mirror", "Wind chime"]


def part_dict(part_id: str) -> dict:
    return {
        "id": part_id,
        "name": part_id,
        "qty": 1,
        "salvage_value": "low",
        "reusable_as": [],
        "access_path": [],
        "source": "T1",
        "basis": "template",
    }


@st.composite
def worlds(draw):
    parts = draw(st.lists(st.sampled_from(PART_POOL), unique=True, min_size=1))
    inventory = draw(st.lists(st.sampled_from(INV_POOL), unique=True))
    forbidden = draw(st.lists(st.sampled_from(PART_POOL), unique=True))
    tools = draw(st.lists(st.sampled_from(TOOL_POOL), unique=True))
    findings = [
        {
            "target": target,
            "hazard_class": hazard,
            "outcome": "warn",
            "required_step": "Take care.",
            "origin": "rule",
        }
        for target, hazard in draw(
            st.lists(st.tuples(st.sampled_from(PART_POOL), st.sampled_from(CLASSES)), max_size=3)
        )
    ]
    parts_list = {
        "device": {"brand": "B", "model": "M", "source_match": "template"},
        "sources": [{"id": "T1", "kind": "template", "ref": "templates/categories/x.json"}],
        "parts": [part_dict(part) for part in parts],
        "fasteners": [],
        "tools_required": [],
        "hazards": [],
    }
    safety = {"job_outcome": "proceed", "findings": findings, "forbidden_parts": forbidden}
    user = {
        "extras": [{"id": item, "name": item, "qty": 1} for item in inventory],
        "tools": tools,
        "constraints": [],
    }
    PartsList.model_validate(parts_list)
    SafetyReport.model_validate(safety)
    UserInventory.model_validate(user)
    return parts_list, safety, user


@st.composite
def proposals(draw, index: int = 1):
    tier = draw(st.sampled_from([0, 1, 2]))
    used = draw(st.lists(st.sampled_from(PART_POOL + INV_POOL + ["ghost_part"]), unique=True, min_size=1))
    extras = [
        {"name": f"extra {n}", "qty": 1, "est_cost_usd": 1.0}
        | draw(st.sampled_from([{}, {"inventory_id": draw(st.sampled_from(INV_POOL))}]))
        for n in range(draw(st.integers(0, 5)))
    ]
    return {
        "idea_id": f"idea_{index}",
        "tier": tier,
        "title": draw(st.sampled_from(PLAIN_WORDS)),
        "pitch": "A pitch.",
        "parts_used": used,
        "extras": extras,
        "tools": draw(st.lists(st.sampled_from(TOOL_POOL), max_size=2)),
        "difficulty": 2,
        "time_minutes": 30,
        "hazard_flags": draw(st.lists(st.sampled_from(FLAGS), unique=True, max_size=2)),
    }


def oracle(proposal: dict, parts_list: dict, safety: dict, user: dict) -> str | None:
    """The first reason that applies, from the requirements."""
    parts = {part["id"] for part in parts_list["parts"]}
    inventory = {extra["id"] for extra in user["extras"]}
    used = proposal["parts_used"]
    if any(part not in parts | inventory for part in used):
        return "unknown_part"
    if any(
        extra.get("inventory_id")
        and (extra["inventory_id"] not in used or extra["inventory_id"] not in inventory)
        for extra in proposal["extras"]
    ):
        return "unknown_part"
    if set(used) & set(safety["forbidden_parts"]):
        return "forbidden_part"
    if len(proposal["extras"]) > (0 if proposal["tier"] == 0 else 3):
        return "too_many_extras"
    owned = {tool.strip().lower() for tool in user["tools"]}
    if proposal["tier"] == 2 and all(tool.strip().lower() in owned for tool in proposal["tools"]):
        return "missing_tool"
    classed = {f["hazard_class"]: set() for f in safety["findings"]}
    for finding in safety["findings"]:
        classed[finding["hazard_class"]].add(finding["target"])
    hv = classed.get("flash_capacitor", set()) | classed.get("mains_psu_internal", set())
    if {"weapon", "high_voltage"} & set(proposal["hazard_flags"]) or set(used) & hv:
        return "weapon_or_high_voltage"
    cells = classed.get("lithium_cell", set()) | classed.get("button_cell", set())
    if "salvaged_cell_power" in proposal["hazard_flags"] or set(used) & cells:
        return "powered_by_salvaged_cell"
    return None


def run_one(proposal: dict, world: tuple) -> tuple[dict, dict | None]:
    payload = validator.validate([proposal], *world, round=1)
    rejection = payload["rejected"][0] if payload["rejected"] else None
    return payload, rejection


SETTINGS = settings(max_examples=300, deadline=None)


@SETTINGS
@given(worlds(), proposals())
def test_the_validator_accepts_exactly_what_the_oracle_accepts__ideator_2_9(world, proposal):
    payload, rejection = run_one(proposal, world)
    expected = oracle(proposal, *world)
    assert (rejection["reason"] if rejection else None) == expected  # also 2.8: the first reason in order
    assert len(payload["ideas"]) == (0 if rejection else 1)


@SETTINGS
@given(
    worlds(),
    st.lists(st.integers(1, 9), min_size=1, max_size=8, unique=True).flatmap(
        lambda ids: st.tuples(*[proposals(index) for index in ids])
    ),
)
def test_no_accepted_idea_leaves_the_closed_world__ideator_2_1_and_2_3(world, drawn):
    parts_list, safety, user = world
    payload = validator.validate(list(drawn), *world, round=1)
    allowed = {part["id"] for part in parts_list["parts"]} | {extra["id"] for extra in user["extras"]}
    for idea in payload["ideas"]:
        assert set(idea["parts_used"]) <= allowed
        assert not set(idea["parts_used"]) & set(safety["forbidden_parts"])


@SETTINGS
@given(worlds(), st.tuples(proposals(1), proposals(2), proposals(3), proposals(4)))
def test_accepted_ideas_keep_the_tier_rules__ideator_2_2_2_4_and_2_5(world, drawn):
    parts_list, safety, user = world
    payload = validator.validate(list(drawn), *world, round=1)
    owned = {tool.strip().casefold() for tool in user["tools"]}
    inventory = {extra["id"] for extra in user["extras"]}
    for idea in payload["ideas"]:
        if idea["tier"] == 0:
            assert idea["extras"] == []
        assert len(idea["extras"]) <= 3
        if idea["tier"] == 2:
            assert any(tool.strip().casefold() not in owned for tool in idea["tools"])
        for extra in idea["extras"]:
            if "inventory_id" in extra:
                assert extra["inventory_id"] in idea["parts_used"]
                assert extra["inventory_id"] in inventory


@SETTINGS
@given(worlds(), st.tuples(proposals(1), proposals(2), proposals(3), proposals(4)))
def test_every_proposal_lands_once_in_the_model_s_order__ideator_3_1_and_3_2(world, drawn):
    payload = validator.validate(list(drawn), *world, round=3)
    assert payload["round"] == 3
    titles = [idea["title"] for idea in payload["ideas"]] + [item["title"] for item in payload["rejected"]]
    assert sorted(titles) == sorted(proposal["title"] for proposal in drawn)
    assert all("hazard_flags" not in idea for idea in payload["ideas"])
    assert all(item["detail"] for item in payload["rejected"])
    if payload["ideas"]:
        BuildIdeas.model_validate(payload)


@example(flag="weapon", reason="weapon_or_high_voltage")
@example(flag="high_voltage", reason="weapon_or_high_voltage")
@example(flag="salvaged_cell_power", reason="powered_by_salvaged_cell")
@given(flag=st.sampled_from(FLAGS), reason=st.just(""))
def test_a_hazard_flag_always_rejects_a_clean_idea__ideator_2_6_and_2_7(flag, reason):
    parts_list = json.loads((EXAMPLES / "parts_list.json").read_text())
    safety = json.loads((EXAMPLES / "safety_report.json").read_text())
    user = json.loads((EXAMPLES / "user_inventory.json").read_text())
    clean = PROPOSALS["proposals"][0] | {"hazard_flags": []}
    assert validator.validate([clean], parts_list, safety, user, round=1)["rejected"] == []
    flagged = clean | {"hazard_flags": [flag]}
    rejected = validator.validate([flagged], parts_list, safety, user, round=1)["rejected"]
    assert [item["reason"] for item in rejected] == [
        "powered_by_salvaged_cell" if flag == "salvaged_cell_power" else "weapon_or_high_voltage"
    ]


def test_the_demo_proposals_give_the_example_ideas_and_rejections__ideator_3_1_and_3_2():
    parts_list, safety, user = (
        json.loads((EXAMPLES / name).read_text())
        for name in ("parts_list.json", "safety_report.json", "user_inventory.json")
    )
    expected = json.loads((EXAMPLES / "build_ideas.json").read_text())
    got = validator.validate(PROPOSALS["proposals"], parts_list, safety, user, round=PROPOSALS["round"])
    assert got["ideas"] == expected["ideas"]
    assert [(item["title"], item["reason"]) for item in got["rejected"]] == [
        (item["title"], item["reason"]) for item in expected["rejected"]
    ]
    assert got["round"] == expected["round"]


def test_a_weapon_word_in_the_title_rejects_the_idea__ideator_2_6():
    parts_list, safety, user = (
        json.loads((EXAMPLES / name).read_text())
        for name in ("parts_list.json", "safety_report.json", "user_inventory.json")
    )
    idea = PROPOSALS["proposals"][0] | {"title": "Magnet crossbow"}
    rejected = validator.validate([idea], parts_list, safety, user, round=1)["rejected"]
    assert [item["reason"] for item in rejected] == ["weapon_or_high_voltage"]
