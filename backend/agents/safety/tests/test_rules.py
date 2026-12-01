"""The safety gate's rule table (safety-gate spec input, requirements 1, 5 and 6, and its properties;
invariant 6 of contracts.md). Expected classes, outcomes and sentences are the ones written in
.kiro/steering/safety-policy.md, in the category templates and in schemas/examples/."""

import copy
import json

import pytest
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents.safety import rules
from contracts.safety_report_schema import SafetyReport

from .helpers import (
    KINDS,
    LITHIUM_NAMES,
    ROOT,
    SCENARIOS,
    as_set,
    cases,
    classes,
    example,
    finding,
    hazard,
    named_template_hazards,
    outcomes,
    part,
    parts_list,
    policy_rows,
    template,
)

DAMAGED_STEP = "Stop charging. Isolate it. Contact the manufacturer. Never a collection box."
LITHIUM_STEP = (
    "Plastic tools. Tape and bag it, and take it to hazardous-waste collection. It never powers a build."
)


# The table itself


def test_the_rows_are_the_policy_table__safety_1():
    written = policy_rows()
    assert len(written) == 16
    assert {name: (row.outcome, row.required_step) for name, row in rules.ROWS.items()} == written


def test_every_hazard_class_of_the_contract_has_a_row__safety_1():
    schema = json.loads((ROOT / "schemas" / "safety_report.schema.json").read_text())
    listed = schema["properties"]["findings"]["items"]["properties"]["hazard_class"]["enum"]
    assert sorted(rules.ROWS) == sorted(listed)


# The four worked examples


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_the_rules_give_the_examples_report__safety_1_5_6(scenario):
    listed = example(scenario, "parts_list")
    expected = example(scenario, "safety_report")
    report = rules.evaluate(listed, named_template_hazards(listed))
    assert as_set(report["findings"]) == as_set(expected["findings"])
    assert len(report["findings"]) == len(expected["findings"])
    assert report["forbidden_parts"] == expected["forbidden_parts"]
    assert report["job_outcome"] == expected["job_outcome"]


def test_the_demo_drive_gets_one_finding_for_each_template_hazard__safety_1_6():
    listed = example("hdd_demo", "parts_list")
    report = rules.evaluate(listed, template("hdd_35")["hazards"])
    assert outcomes(report) == {
        ("device", "data_bearing_media"): "note",
        ("platter_1", "data_bearing_media"): "note",
        ("vcm_top_plate", "magnets_sharp_glass"): "note",
        ("vcm_top_plate", "loose_magnets"): "warn",
        ("head_arm", "magnets_sharp_glass"): "note",
        ("vcm_magnet_bottom", "magnets_sharp_glass"): "note",
        ("vcm_magnet_bottom", "loose_magnets"): "warn",
    }
    assert report["forbidden_parts"] == []
    assert report["job_outcome"] == "proceed"


# Template hazards


def test_a_template_hazard_without_its_own_step_gets_the_rows_text__safety_1():
    listed = parts_list(part("mains_board", "Board"), part("shell", "Shell"))
    hazards = [{"part": "mains_board", "hazard_class": "mains_psu_internal", "note": "Do not open."}]
    report = rules.evaluate(listed, hazards)
    assert report["findings"] == [
        finding("mains_board", "mains_psu_internal", "block_part", "Reuse only as a sealed unit.")
    ]


def test_a_template_hazard_with_its_own_step_keeps_it__safety_1():
    listed = parts_list(part("driver", "Driver"))
    own = "Keep the driver's magnet away from children, and 15 cm (6 in) from medical implants."
    report = rules.evaluate(
        listed, [{"part": "driver", "hazard_class": "loose_magnets", "required_step": own}]
    )
    assert report["findings"] == [finding("driver", "loose_magnets", "warn", own)]


def test_a_device_wide_template_hazard_targets_the_device__safety_6():
    listed = parts_list(part("board", "Board"))
    report = rules.evaluate(listed, [{"part": "device", "hazard_class": "data_bearing_media"}])
    wipe = "Wipe the data before teardown, or warn that the data remains on the platters or chips."
    assert report["findings"] == [finding("device", "data_bearing_media", "note", wipe)]


def test_a_template_hazard_for_a_part_this_device_lacks_gives_no_finding__safety_1():
    # templates/categories/wireless_mouse.json lists a coin cell and a rechargeable cell; a mouse has one.
    mouse = parts_list(part("coin_cell", "Cell"), part("microswitches", "Switches"))
    report = rules.evaluate(mouse, template("wireless_mouse")["hazards"])
    assert "rechargeable_cell" not in {entry["target"] for entry in report["findings"]}
    assert classes(report, "coin_cell") == ["button_cell"]


def test_the_mouse_with_a_coin_cell_gets_a_warning_and_goes_on__safety_test_devices():
    mouse = parts_list(part("coin_cell", "Coin cell"), part("microswitches", "Microswitches"))
    report = rules.evaluate(mouse, template("wireless_mouse")["hazards"])
    assert outcomes(report)[("coin_cell", "button_cell")] == "warn"
    assert (report["job_outcome"], report["forbidden_parts"]) == ("proceed", [])


def test_one_finding_per_target_and_class_and_the_templates_step_wins__safety_1():
    # The template, the hazard kind and the part name all say that the battery is a lithium cell.
    listed = parts_list(part("battery", "Lithium-ion cell"), hazards=(hazard("battery", "lithium-ion cell"),))
    own = "Handle the cell with plastic tools only."
    report = rules.evaluate(
        listed, [{"part": "battery", "hazard_class": "lithium_cell", "required_step": own}]
    )
    assert report["findings"] == [finding("battery", "lithium_cell", "warn_constrain", own)]


def test_findings_follow_the_template_then_the_hazards_then_the_parts():
    listed = parts_list(
        part("lamp", "CCFL backlight lamp"),
        part("board", "Board"),
        part("cell", "Cell"),
        hazards=(hazard("board", "leaded solder joints"),),
    )
    report = rules.evaluate(listed, [{"part": "cell", "hazard_class": "button_cell"}])
    assert [(entry["target"], entry["hazard_class"]) for entry in report["findings"]] == [
        ("cell", "button_cell"),
        ("board", "lead_solder"),
        ("lamp", "ccfl_mercury"),
    ]


# Damaged lithium replaces lithium cell


@pytest.mark.parametrize("word", ["swollen", "punctured", "leaking", "hot"])
def test_a_cell_the_hazards_call_damaged_blocks_the_job__safety_1_4(word):
    listed = parts_list(
        part("cell_pack", "Lithium-ion cell pack"),
        part("spare", "Lithium-ion cell"),
        hazards=(hazard("cell_pack", f"{word} lithium-ion pack"),),
    )
    report = rules.evaluate(listed)
    assert report["findings"] == [
        finding("cell_pack", "damaged_lithium", "block_job", DAMAGED_STEP),
        finding("spare", "lithium_cell", "warn_constrain", LITHIUM_STEP),
    ]
    assert report["job_outcome"] == "blocked"
    assert report["forbidden_parts"] == ["spare"]


def test_damaged_lithium_does_not_carry_the_templates_step_for_an_intact_cell__safety_1():
    listed = example("bluetooth_speaker", "parts_list")
    listed["hazards"].append(hazard("battery", "cell is swollen"))
    report = rules.evaluate(listed, template("bluetooth_speaker")["hazards"])
    battery = [entry for entry in report["findings"] if entry["target"] == "battery"]
    assert battery == [finding("battery", "damaged_lithium", "block_job", DAMAGED_STEP)]
    assert "battery" not in report["forbidden_parts"]


def test_a_damage_word_alone_blocks_when_the_template_calls_the_part_a_cell__safety_1():
    # The kind names no battery; the power bank's template is what makes cell_pack a lithium cell.
    listed = parts_list(part("cell_pack", "Pack"), hazards=(hazard("cell_pack", "case domed and bulging"),))
    report = rules.evaluate(listed, template("power_bank")["hazards"])
    assert classes(report, "cell_pack") == ["damaged_lithium"]
    assert report["job_outcome"] == "blocked"


def test_a_damage_word_alone_blocks_when_another_hazard_calls_the_part_a_cell__safety_1():
    listed = parts_list(
        part("pack", "Pack"), hazards=(hazard("pack", "Li-ion pack"), hazard("pack", "runs hot"))
    )
    assert classes(rules.evaluate(listed), "pack") == ["damaged_lithium"]


def test_a_templates_own_step_for_a_damaged_cell_wins_over_the_rows__safety_1():
    own = "Do not touch the pack: leave the room and call the fire department."
    listed = parts_list(part("pack", "Li-ion pack"), hazards=(hazard("pack", "battery is leaking"),))
    report = rules.evaluate(
        listed, [{"part": "pack", "hazard_class": "damaged_lithium", "required_step": own}]
    )
    assert report["findings"] == [finding("pack", "damaged_lithium", "block_job", own)]


def test_one_text_names_its_classes_in_the_tables_order__safety_1():
    # lithium_cell is the eighth row of the policy table and lead_solder the fourteenth.
    named = rules.classes_named("Leaded solder on the tabs of the lithium-ion cell")
    assert named == ["lithium_cell", "lead_solder"]


def test_a_damaged_battery_that_no_rule_calls_lithium_still_blocks__safety_1():
    listed = parts_list(part("pack", "Power pack"), hazards=(hazard("pack", "battery is leaking"),))
    assert rules.evaluate(listed)["findings"] == [
        finding("pack", "damaged_lithium", "block_job", DAMAGED_STEP)
    ]


@pytest.mark.parametrize(
    "kind",
    [
        "bulging capacitor on the board",  # no cell is named, and the part is not a cell
        "hot glue holds the connector",
        "heat sink gets hot",
    ],
)
def test_a_damage_word_about_something_else_is_not_damaged_lithium__safety_1(kind):
    listed = parts_list(part("board", "Main board"), hazards=(hazard("board", kind),))
    assert "damaged_lithium" not in classes(rules.evaluate(listed), "board")


def test_softening_the_adhesive_with_hot_air_does_not_make_a_cell_damaged__safety_1():
    listed = parts_list(
        part("battery", "Lithium-ion cell"), hazards=(hazard("battery", "glued in: soften with hot air"),)
    )
    assert classes(rules.evaluate(listed), "battery") == ["lithium_cell"]


# No template: part names and hazard kinds alone

NAMED = [
    ("CRT picture tube", "crt"),
    ("Cathode-ray tube", "crt"),
    ("Magnetron", "microwave"),
    ("Microwave oven transformer", "microwave"),
    ("Compressor with refrigerant lines", "refrigerant"),
    ("Ionization chamber", "ionization_smoke_detector"),
    ("Smoke detector sensor", "ionization_smoke_detector"),
    ("RF power transistor (beryllium oxide)", "beryllium_oxide"),
    ("Mains power supply board", "mains_psu_internal"),
    ("Backlight inverter", "mains_psu_internal"),
    ("Li-ion battery pack", "lithium_cell"),
    ("18650 cell", "lithium_cell"),
    ("Rechargeable battery", "lithium_cell"),
    ("Camera flash capacitor", "flash_capacitor"),
    ("CCFL backlight lamp", "ccfl_mercury"),
    ("Toner cartridge", "toner"),
    ("CR2032 coin cell", "button_cell"),
    ("Button cell", "button_cell"),
    ("Lower voice-coil magnet", "loose_magnets"),
    ("Leaded solder joints", "lead_solder"),
    ("2.5-inch SSD", "data_bearing_media"),
    ("Hard drive", "data_bearing_media"),
    ("Cracked glass panel", "magnets_sharp_glass"),
    ("Sharp fin edges", "magnets_sharp_glass"),
]


@pytest.mark.parametrize(("text", "hazard_class"), NAMED)
def test_a_part_name_gives_its_rows_class_outcome_and_step__safety_1(text, hazard_class):
    outcome, step = policy_rows()[hazard_class]
    report = rules.evaluate(parts_list(part("thing", text)))
    assert finding("thing", hazard_class, outcome, step) in report["findings"]


@pytest.mark.parametrize(("text", "hazard_class"), NAMED)
def test_a_hazard_kind_gives_its_rows_class_outcome_and_step__safety_1(text, hazard_class):
    outcome, step = policy_rows()[hazard_class]
    report = rules.evaluate(parts_list(part("thing", "Thing"), hazards=(hazard("thing", text),)))
    assert finding("thing", hazard_class, outcome, step) in report["findings"]


@pytest.mark.parametrize(
    ("name", "never"),
    [
        ("Fan lead (black, red, yellow wires)", "lead_solder"),
        ("Silicone button pad", "button_cell"),
        ("Main board (Bluetooth, amplifier and charging)", "mains_psu_internal"),
        ("Flash memory chip", "flash_capacitor"),
        ("Condenser microphone", "refrigerant"),
        ("Microwave motion sensor", "microwave"),
        ("Photoelectric smoke detector sensor", "ionization_smoke_detector"),
        ("Fiberglass board", "magnets_sharp_glass"),
        ("Magnetron", "loose_magnets"),
        ("Lithium coin cell (CR2032)", "lithium_cell"),
        # The row is about opening a supply: a sealed adapter is reused whole (wifi_router's power_adapter).
        ("External power adapter, kept whole", "mains_psu_internal"),
        # A part that only belongs to a drive or holds a card is not the medium (drive_25, smartphone).
        ("Top cover (hard drive)", "data_bearing_media"),
        ("SSD case, top half", "data_bearing_media"),
        ("SIM card tray", "data_bearing_media"),
    ],
)
def test_a_name_that_only_looks_like_a_hazard_is_not_one__safety_1(name, never):
    assert never not in classes(rules.evaluate(parts_list(part("thing", name))), "thing")


@pytest.mark.parametrize(
    "path", sorted((ROOT / "templates" / "categories").glob("*.json")), ids=lambda p: p.stem
)
def test_a_templates_own_part_names_add_nothing_to_its_hazards__safety_1(path):
    """A template says which of its parts are hazards; a rule that reads more into their names is wrong."""
    written = json.loads(path.read_text())
    listed = parts_list(*(part(entry["id"], entry["name"]) for entry in written["parts"]))
    report = rules.evaluate(listed, written["hazards"])
    assert set(outcomes(report)) == {(entry["part"], entry["hazard_class"]) for entry in written["hazards"]}


def test_a_plain_part_gives_no_finding__safety_1():
    report = rules.evaluate(parts_list(part("lid", "Top cover"), part("base", "Base casting")))
    assert report == {"job_outcome": "proceed", "findings": [], "forbidden_parts": []}


def test_a_crt_with_no_template_blocks_the_job__safety_test_devices():
    crt = parts_list(
        part("rear_cover", "Rear cover"),
        part("tube", "CRT picture tube"),
        part("chassis", "Chassis board"),
        hazards=(hazard("tube", "CRT holds a high-voltage charge and can implode"),),
    )
    report = rules.evaluate(crt)
    step = "Do not open. Hand off to Oregon E-Cycles or a certified recycler."
    assert report["findings"] == [finding("tube", "crt", "block_job", step)]
    assert (report["job_outcome"], report["forbidden_parts"]) == ("blocked", [])


def test_a_laptop_power_brick_with_no_template_is_a_blocked_part__safety_test_devices():
    brick = parts_list(
        part("shell", "Glued plastic shell"),
        part("supply", "Mains power supply board"),
        part("dc_cable", "DC output cable"),
    )
    report = rules.evaluate(brick)
    assert report["findings"] == [
        finding("supply", "mains_psu_internal", "block_part", "Reuse only as a sealed unit.")
    ]
    assert (report["job_outcome"], report["forbidden_parts"]) == ("proceed", ["supply"])


# forbidden_parts and job_outcome


def test_forbidden_parts_are_the_block_part_and_warn_constrain_targets__safety_5():
    listed = parts_list(
        part("supply", "Mains power supply board"),  # block_part
        part("battery", "Li-ion battery pack"),  # warn_constrain
        part("coin", "CR2032 coin cell"),  # warn
        part("board", "Board with leaded solder joints"),  # note
        part("tube", "CRT picture tube"),  # block_job
    )
    assert rules.evaluate(listed)["forbidden_parts"] == ["supply", "battery"]


def test_a_part_is_forbidden_once__safety_5():
    listed = parts_list(part("lamp_unit", "CCFL backlight lamp with toner dust"))
    report = rules.evaluate(listed)
    assert classes(report, "lamp_unit") == ["ccfl_mercury", "toner"]
    assert report["forbidden_parts"] == ["lamp_unit"]


def test_the_input_is_left_as_it_was():
    listed = example("swollen_power_bank", "parts_list")
    hazards = template("power_bank")["hazards"]
    before = copy.deepcopy((listed, hazards))
    rules.evaluate(listed, hazards)
    assert (listed, hazards) == before


# Properties, on lists drawn through the generated models

SEVERE = {"warn_constrain", "block_job"}


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_a_report_is_always_a_safety_report__safety_1(case):
    report = rules.evaluate(*case)
    SafetyReport.model_validate(report)
    keys = [(entry["target"], entry["hazard_class"]) for entry in report["findings"]]
    assert len(keys) == len(set(keys))
    assert all(entry["origin"] == "rule" for entry in report["findings"])
    assert all(entry["rule_id"] == entry["hazard_class"] for entry in report["findings"])


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_a_lithium_cell_is_never_below_warn_constrain__invariant_6(case):
    listed, hazards = case
    report = rules.evaluate(listed, hazards)
    for entry in listed["parts"]:
        if entry["name"] in LITHIUM_NAMES:
            found = [
                finding["outcome"]
                for finding in report["findings"]
                if finding["target"] == entry["id"]
                and finding["hazard_class"] in ("lithium_cell", "damaged_lithium")
            ]
            assert len(found) == 1 and found[0] in SEVERE
    for entry in report["findings"]:
        if entry["hazard_class"] == "lithium_cell":
            assert entry["outcome"] == "warn_constrain"
        if entry["hazard_class"] == "damaged_lithium":
            assert entry["outcome"] == "block_job"


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_the_job_is_blocked_exactly_when_a_finding_blocks_it__safety_4(case):
    report = rules.evaluate(*case)
    blocking = any(entry["outcome"] == "block_job" for entry in report["findings"])
    assert report["job_outcome"] == ("blocked" if blocking else "proceed")


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_forbidden_parts_equal_the_constrained_targets__safety_5(case):
    report = rules.evaluate(*case)
    constrained = {
        entry["target"]
        for entry in report["findings"]
        if entry["outcome"] in ("block_part", "warn_constrain")
    }
    assert set(report["forbidden_parts"]) == constrained
    assert len(report["forbidden_parts"]) == len(constrained)


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_every_template_hazard_of_a_present_part_yields_a_rule_finding__safety_1(case):
    listed, hazards = case
    report = rules.evaluate(listed, hazards)
    present = {entry["id"] for entry in listed["parts"]} | {"device"}
    found = {(entry["target"], entry["hazard_class"]): entry for entry in report["findings"]}
    for entry in hazards or []:
        key = (entry["part"], entry["hazard_class"])
        if entry["part"] not in present:
            continue
        if key not in found:
            # Only damaged_lithium may stand in, and only for lithium_cell on the same target.
            assert entry["hazard_class"] == "lithium_cell"
            assert (entry["part"], "damaged_lithium") in found
        elif entry == next(e for e in hazards if (e["part"], e["hazard_class"]) == key):
            own = entry.get("required_step") or rules.ROWS[entry["hazard_class"]].required_step
            assert found[key]["required_step"] == own
    for target, hazard_class in found:
        assert not (hazard_class == "lithium_cell" and (target, "damaged_lithium") in found)


@hypothesis_settings(max_examples=200)
@given(case=cases(), extra=st.sampled_from(KINDS), data=st.data())
def test_one_more_hazard_never_unblocks_a_job_or_frees_a_part__safety_1(case, extra, data):
    listed, hazards = case
    before = rules.evaluate(listed, hazards)
    more = copy.deepcopy(listed)
    target = data.draw(st.sampled_from([entry["id"] for entry in listed["parts"]]))
    more["hazards"].append(hazard(target, extra))
    after = rules.evaluate(more, hazards)
    if before["job_outcome"] == "blocked":
        assert after["job_outcome"] == "blocked"
    blocked_now = {entry["target"] for entry in after["findings"] if entry["outcome"] == "block_job"}
    assert set(before["forbidden_parts"]) <= set(after["forbidden_parts"]) | blocked_now
