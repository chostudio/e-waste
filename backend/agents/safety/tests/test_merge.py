"""The model pass's findings and what the gate does with them (safety-gate requirements 2 and 3, and the
SafetyReport contract's "never lowers an outcome set by a rule"). The model call itself is not built, so the
findings here are drawn, not asked for."""

import pytest
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents.safety import handoff, rules
from contracts.safety_report_schema import SafetyReport
from jobs.validation import validate

from .helpers import HAZARD_CLASSES, PART_IDS, cases, finding, part, parts_list

SEVERITY = rules.SEVERITY


def rank(entry: dict) -> int:
    return SEVERITY.index(entry["outcome"])


@st.composite
def model_findings(draw: st.DrawFn) -> list[dict]:
    """Findings as a model could write them: any class, target and outcome, even a wrong one."""
    return [
        {
            "target": draw(st.sampled_from(PART_IDS + ["device"])),
            "hazard_class": draw(st.sampled_from(HAZARD_CLASSES)),
            "outcome": draw(st.sampled_from(SEVERITY)),
            "required_step": draw(st.sampled_from(["Mind the cell.", "Wear gloves."])),
            "origin": "model",
        }
        for _ in range(draw(st.integers(0, 6)))
    ]


def merged(case, model):
    report = rules.evaluate(*case)
    return report, rules.merge_model_findings(report, model)


@hypothesis_settings(max_examples=300)
@given(case=cases(), model=model_findings())
def test_a_model_finding_never_lowers_the_outcome_a_rule_set__safety_3_1(case, model):
    report, after = merged(case, model)
    strongest: dict[str, int] = {}
    for entry in report["findings"]:
        strongest[entry["target"]] = min(rank(entry), strongest.get(entry["target"], rank(entry)))
    # What a target's most severe outcome was, it still is, or more.
    for target, was in strongest.items():
        assert min(rank(e) for e in after["findings"] if e["target"] == target) <= was


@hypothesis_settings(max_examples=300)
@given(case=cases(), model=model_findings())
def test_a_model_finding_changes_no_rule_finding_but_lithium_cell__safety_3_2(case, model):
    report, after = merged(case, model)
    kept = {(e["target"], e["hazard_class"]): e for e in after["findings"]}
    for entry in report["findings"]:
        key = (entry["target"], entry["hazard_class"])
        if key in kept:
            assert kept[key] == entry
        else:
            assert entry["hazard_class"] == "lithium_cell"
            assert kept[(entry["target"], "damaged_lithium")]["origin"] == "model"


@hypothesis_settings(max_examples=300)
@given(case=cases(), model=model_findings())
def test_a_model_finding_has_its_rows_outcome_whatever_the_model_wrote__safety_3_3(case, model):
    _, after = merged(case, model)
    for entry in after["findings"]:
        assert entry["outcome"] == rules.ROWS[entry["hazard_class"]].outcome


@hypothesis_settings(max_examples=300)
@given(case=cases(), model=model_findings())
def test_a_model_finding_has_its_rows_step_whatever_the_model_wrote__safety_3_5(case, model):
    _, after = merged(case, model)
    for entry in after["findings"]:
        if entry["origin"] == "model":
            assert entry["required_step"] == rules.ROWS[entry["hazard_class"]].required_step


@hypothesis_settings(max_examples=300)
@given(case=cases(), model=model_findings())
def test_model_findings_join_the_report_once_for_each_target_and_class__safety_2_1(case, model):
    report, after = merged(case, model)
    keys = [(e["target"], e["hazard_class"]) for e in after["findings"]]
    assert len(keys) == len(set(keys))
    assert all(("damaged_lithium" not in c or (t, "lithium_cell") not in keys) for t, c in keys)
    for entry in after["findings"]:
        if entry["origin"] == "model":
            assert "rule_id" not in entry
    old = {(e["target"], e["hazard_class"]) for e in report["findings"]}
    for entry in model:
        key = (entry["target"], entry["hazard_class"])
        if key not in old and entry["hazard_class"] != "lithium_cell":
            assert key in keys


@hypothesis_settings(max_examples=300)
@given(case=cases(), model=model_findings())
def test_the_merged_report_keeps_the_outcome_and_forbidden_rules__safety_2_2(case, model):
    _, after = merged(case, model)
    SafetyReport.model_validate(after)
    if after["job_outcome"] == "blocked":  # every block_job a model can reach has a card (4.10)
        validate("disposal_handoff", handoff.card(after["findings"], case[0], "97331"))
    assert (after["job_outcome"] == "blocked") == any(e["outcome"] == "block_job" for e in after["findings"])
    constrained = {e["target"] for e in after["findings"] if e["outcome"] in ("block_part", "warn_constrain")}
    assert set(after["forbidden_parts"]) == constrained
    assert len(after["forbidden_parts"]) == len(constrained)


def test_a_model_note_beside_a_rules_block_part_keeps_both__safety_3_1_3_4():
    listed = parts_list(part("supply", "Mains power supply board"))
    report = rules.evaluate(listed)
    note = finding("supply", "lead_solder", "note", "Wash hands.") | {"origin": "model"}
    after = rules.merge_model_findings(report, [note])
    assert [(e["hazard_class"], e["origin"]) for e in after["findings"]] == [
        ("mains_psu_internal", "rule"),
        ("lead_solder", "model"),
    ]
    assert after["forbidden_parts"] == ["supply"]


def test_a_model_loose_magnets_beside_a_rules_lithium_cell_keeps_both__safety_3_4():
    report = rules.evaluate(parts_list(part("cell", "Lithium-ion cell")))
    magnets = finding("cell", "loose_magnets", "warn", "x") | {"origin": "model"}
    after = rules.merge_model_findings(report, [magnets])
    assert [(e["hazard_class"], e["origin"]) for e in after["findings"]] == [
        ("lithium_cell", "rule"),
        ("loose_magnets", "model"),
    ]
    assert after["findings"][1]["required_step"] == rules.ROWS["loose_magnets"].required_step
    assert after["forbidden_parts"] == ["cell"]


@pytest.mark.parametrize("text", ["", "   ", "Mind it.", "Be careful."])
def test_a_model_finding_carries_its_rows_step_not_its_own_text__safety_3_5(text):
    report = rules.evaluate(parts_list(part("lid", "Top cover")))
    for name in ("lithium_cell", "damaged_lithium", "lead_solder"):
        model = finding("lid", name, "note", text) | {"origin": "model"}
        after = rules.merge_model_findings(report, [model])
        assert [e["required_step"] for e in after["findings"]] == [rules.ROWS[name].required_step]


def test_a_model_finding_for_a_part_the_rules_passed_is_added__safety_2_1():
    report = rules.evaluate(parts_list(part("lid", "Top cover")))
    note = finding("lid", "lead_solder", "note", "Wash hands.") | {"origin": "model"}
    del note["rule_id"]
    after = rules.merge_model_findings(report, [note])
    # The step is the row's (3.5); this test kept the model's own text before 3.5 existed.
    assert after["findings"] == [note | {"required_step": rules.ROWS["lead_solder"].required_step}]
    assert report["findings"] == []


def test_a_model_that_calls_a_cell_a_note_gets_the_rows_outcome__safety_3_3():
    report = rules.evaluate(parts_list(part("lid", "Top cover")))
    weak = finding("lid", "lithium_cell", "note", "Mind it.") | {"origin": "model"}
    after = rules.merge_model_findings(report, [weak])
    assert [(e["outcome"], e["origin"]) for e in after["findings"]] == [("warn_constrain", "model")]
    assert after["forbidden_parts"] == ["lid"]


def test_a_model_damaged_cell_replaces_the_rules_intact_one__safety_3_2():
    report = rules.evaluate(parts_list(part("cell", "Lithium-ion cell")))
    swollen = finding("cell", "damaged_lithium", "block_job", "Stop.") | {"origin": "model"}
    after = rules.merge_model_findings(report, [swollen])
    assert [(e["hazard_class"], e["origin"]) for e in after["findings"]] == [("damaged_lithium", "model")]
    assert (after["job_outcome"], after["forbidden_parts"]) == ("blocked", [])


def test_a_model_intact_cell_after_its_damaged_one_is_dropped__safety_2_1():
    report = rules.evaluate(parts_list(part("lid", "Top cover")))
    swollen = finding("lid", "damaged_lithium", "block_job", "Stop.") | {"origin": "model"}
    intact = finding("lid", "lithium_cell", "warn_constrain", "Tape it.") | {"origin": "model"}
    after = rules.merge_model_findings(report, [swollen, intact])
    assert [e["hazard_class"] for e in after["findings"]] == ["damaged_lithium"]
