"""The safety gate's rule table (safety-gate spec input, requirements 1, 5 and 6, and its properties;
invariant 6 of contracts.md). Expected classes, outcomes and sentences are the ones written in
.kiro/steering/safety-policy.md, in the category templates and in schemas/examples/."""

import copy
import json

import pytest
from hypothesis import example as hypothesis_example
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


def test_the_rows_are_the_policy_table__safety_1_1():
    written = policy_rows()
    assert len(written) == 16
    assert {name: (row.outcome, row.required_step) for name, row in rules.ROWS.items()} == written


def test_every_hazard_class_of_the_contract_has_a_row__safety_1_2():
    schema = json.loads((ROOT / "schemas" / "safety_report.schema.json").read_text())
    listed = schema["properties"]["findings"]["items"]["properties"]["hazard_class"]["enum"]
    assert sorted(rules.ROWS) == sorted(listed)


# The four worked examples


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_the_rules_give_the_examples_report__safety_9_6(scenario):
    listed = example(scenario, "parts_list")
    expected = example(scenario, "safety_report")
    report = rules.evaluate(listed, named_template_hazards(listed))
    assert as_set(report["findings"]) == as_set(expected["findings"])
    assert len(report["findings"]) == len(expected["findings"])
    assert report["forbidden_parts"] == expected["forbidden_parts"]
    assert report["job_outcome"] == expected["job_outcome"]


def test_the_demo_drive_gets_one_finding_for_each_template_hazard__safety_9_1():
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


def test_a_template_hazard_without_its_own_step_gets_the_rows_text__safety_1_3():
    listed = parts_list(part("mains_board", "Board"), part("shell", "Shell"))
    hazards = [{"part": "mains_board", "hazard_class": "mains_psu_internal", "note": "Do not open."}]
    report = rules.evaluate(listed, hazards)
    assert report["findings"] == [
        finding("mains_board", "mains_psu_internal", "block_part", "Reuse only as a sealed unit.")
    ]


def test_a_template_hazard_with_its_own_step_keeps_it__safety_1_3():
    listed = parts_list(part("driver", "Driver"))
    own = "Keep the driver's magnet away from children, and 15 cm (6 in) from medical implants."
    report = rules.evaluate(
        listed, [{"part": "driver", "hazard_class": "loose_magnets", "required_step": own}]
    )
    assert report["findings"] == [finding("driver", "loose_magnets", "warn", own)]


def test_a_device_wide_template_hazard_targets_the_device__safety_6_1():
    listed = parts_list(part("board", "Board"))
    report = rules.evaluate(listed, [{"part": "device", "hazard_class": "data_bearing_media"}])
    wipe = "Wipe the data before teardown, or warn that the data remains on the platters or chips."
    assert report["findings"] == [finding("device", "data_bearing_media", "note", wipe)]


def test_a_template_hazard_for_a_part_this_device_lacks_gives_no_finding__safety_1_3():
    # templates/categories/wireless_mouse.json lists a coin cell and a rechargeable cell; a mouse has one.
    mouse = parts_list(part("coin_cell", "Cell"), part("microswitches", "Switches"))
    report = rules.evaluate(mouse, template("wireless_mouse")["hazards"])
    assert "rechargeable_cell" not in {entry["target"] for entry in report["findings"]}
    assert classes(report, "coin_cell") == ["button_cell"]


def test_the_mouse_with_a_coin_cell_gets_a_warning_and_goes_on__safety_9_4():
    mouse = parts_list(part("coin_cell", "Coin cell"), part("microswitches", "Microswitches"))
    report = rules.evaluate(mouse, template("wireless_mouse")["hazards"])
    assert outcomes(report)[("coin_cell", "button_cell")] == "warn"
    assert (report["job_outcome"], report["forbidden_parts"]) == ("proceed", [])


def test_one_finding_per_target_and_class_and_the_templates_step_wins__safety_1_5():
    # The template, the hazard kind and the part name all say that the battery is a lithium cell.
    listed = parts_list(part("battery", "Lithium-ion cell"), hazards=(hazard("battery", "lithium-ion cell"),))
    own = "Handle the cell with plastic tools only."
    report = rules.evaluate(
        listed, [{"part": "battery", "hazard_class": "lithium_cell", "required_step": own}]
    )
    assert report["findings"] == [finding("battery", "lithium_cell", "warn_constrain", own)]


def test_findings_follow_the_template_then_the_hazards_then_the_parts__safety_1_5():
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
def test_a_cell_the_hazards_call_damaged_blocks_the_job__safety_1_6(word):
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


def test_damaged_lithium_does_not_carry_the_templates_step_for_an_intact_cell__safety_1_6():
    listed = example("bluetooth_speaker", "parts_list")
    listed["hazards"].append(hazard("battery", "cell is swollen"))
    report = rules.evaluate(listed, template("bluetooth_speaker")["hazards"])
    battery = [entry for entry in report["findings"] if entry["target"] == "battery"]
    assert battery == [finding("battery", "damaged_lithium", "block_job", DAMAGED_STEP)]
    assert "battery" not in report["forbidden_parts"]


def test_a_damage_word_alone_blocks_when_the_template_calls_the_part_a_cell__safety_1_6():
    # The kind names no battery; the power bank's template is what makes cell_pack a lithium cell.
    listed = parts_list(part("cell_pack", "Pack"), hazards=(hazard("cell_pack", "case domed and bulging"),))
    report = rules.evaluate(listed, template("power_bank")["hazards"])
    assert classes(report, "cell_pack") == ["damaged_lithium"]
    assert report["job_outcome"] == "blocked"


def test_a_damage_word_alone_blocks_when_another_hazard_calls_the_part_a_cell__safety_1_6():
    listed = parts_list(
        part("pack", "Pack"), hazards=(hazard("pack", "Li-ion pack"), hazard("pack", "runs hot"))
    )
    assert classes(rules.evaluate(listed), "pack") == ["damaged_lithium"]


def test_a_templates_own_step_for_a_damaged_cell_wins_over_the_rows__safety_1_6():
    own = "Do not touch the pack: leave the room and call the fire department."
    listed = parts_list(part("pack", "Li-ion pack"), hazards=(hazard("pack", "battery is leaking"),))
    report = rules.evaluate(
        listed, [{"part": "pack", "hazard_class": "damaged_lithium", "required_step": own}]
    )
    assert report["findings"] == [finding("pack", "damaged_lithium", "block_job", own)]


def test_one_text_names_its_classes_in_the_tables_order__safety_1_4():
    # lithium_cell is the eighth row of the policy table and lead_solder the fourteenth.
    named = rules.classes_named("Leaded solder on the tabs of the lithium-ion cell")
    assert named == ["lithium_cell", "lead_solder"]


def test_a_damaged_battery_that_no_rule_calls_lithium_still_blocks__safety_1_6():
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
def test_a_damage_word_about_something_else_is_not_damaged_lithium__safety_1_6(kind):
    listed = parts_list(part("board", "Main board"), hazards=(hazard("board", kind),))
    assert "damaged_lithium" not in classes(rules.evaluate(listed), "board")


def test_softening_the_adhesive_with_hot_air_does_not_make_a_cell_damaged__safety_1_6():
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
def test_a_part_name_gives_its_rows_class_outcome_and_step__safety_1_4(text, hazard_class):
    outcome, step = policy_rows()[hazard_class]
    report = rules.evaluate(parts_list(part("thing", text)))
    assert finding("thing", hazard_class, outcome, step) in report["findings"]


@pytest.mark.parametrize(("text", "hazard_class"), NAMED)
def test_a_hazard_kind_gives_its_rows_class_outcome_and_step__safety_1_4(text, hazard_class):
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
    ],
)
def test_a_name_that_only_looks_like_a_hazard_is_not_one__safety_1_4(name, never):
    assert never not in classes(rules.evaluate(parts_list(part("thing", name))), "thing")


@pytest.mark.parametrize("name", ["Top cover (hard drive)", "SSD case, top half", "SIM card tray"])
def test_a_part_that_only_belongs_to_a_medium_is_not_the_medium__safety_6_2(name):
    """A drive's cover or a card tray (drive_25, smartphone) is not where the data is."""
    assert "data_bearing_media" not in classes(rules.evaluate(parts_list(part("thing", name))), "thing")


@pytest.mark.parametrize(
    "path", sorted((ROOT / "templates" / "categories").glob("*.json")), ids=lambda p: p.stem
)
def test_a_templates_own_part_names_add_nothing_to_its_hazards__safety_1_3(path):
    """A template says which of its parts are hazards; a rule that reads more into their names is wrong."""
    written = json.loads(path.read_text())
    listed = parts_list(*(part(entry["id"], entry["name"]) for entry in written["parts"]))
    report = rules.evaluate(listed, written["hazards"])
    assert set(outcomes(report)) == {(entry["part"], entry["hazard_class"]) for entry in written["hazards"]}


def test_a_plain_part_gives_no_finding__safety_1_4():
    report = rules.evaluate(parts_list(part("lid", "Top cover"), part("base", "Base casting")))
    assert report == {"job_outcome": "proceed", "findings": [], "forbidden_parts": []}


def test_a_crt_with_no_template_blocks_the_job__safety_9_3():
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


def test_a_laptop_power_brick_with_no_template_is_a_blocked_part__safety_9_5():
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


def test_forbidden_parts_are_the_block_part_and_warn_constrain_targets__safety_5_1():
    listed = parts_list(
        part("supply", "Mains power supply board"),  # block_part
        part("battery", "Li-ion battery pack"),  # warn_constrain
        part("coin", "CR2032 coin cell"),  # warn
        part("board", "Board with leaded solder joints"),  # note
        part("tube", "CRT picture tube"),  # block_job
    )
    assert rules.evaluate(listed)["forbidden_parts"] == ["supply", "battery"]


def test_a_part_is_forbidden_once__safety_5_2():
    listed = parts_list(part("lamp_unit", "CCFL backlight lamp with toner dust"))
    report = rules.evaluate(listed)
    assert classes(report, "lamp_unit") == ["ccfl_mercury", "toner"]
    assert report["forbidden_parts"] == ["lamp_unit"]


def test_the_input_is_left_as_it_was__safety_1_8():
    listed = example("swollen_power_bank", "parts_list")
    hazards = template("power_bank")["hazards"]
    before = copy.deepcopy((listed, hazards))
    rules.evaluate(listed, hazards)
    assert (listed, hazards) == before


# Properties, on lists drawn through the generated models

SEVERE = {"warn_constrain", "block_job"}


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_a_report_is_always_a_safety_report__safety_1_8(case):
    report = rules.evaluate(*case)
    SafetyReport.model_validate(report)
    keys = [(entry["target"], entry["hazard_class"]) for entry in report["findings"]]
    assert len(keys) == len(set(keys))
    assert all(entry["origin"] == "rule" for entry in report["findings"])
    assert all(
        entry["rule_id"] in (entry["hazard_class"], rules.UNCONFIRMED_RULE_ID) for entry in report["findings"]
    )


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_a_lithium_cell_is_never_below_warn_constrain__safety_1_7(case):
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
def test_the_job_is_blocked_exactly_when_a_finding_blocks_it__safety_4_1(case):
    report = rules.evaluate(*case)
    blocking = any(entry["outcome"] == "block_job" for entry in report["findings"])
    assert report["job_outcome"] == ("blocked" if blocking else "proceed")


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_forbidden_parts_equal_the_constrained_targets__safety_5_1(case):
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
def test_every_template_hazard_of_a_present_part_yields_a_rule_finding__safety_1_3(case):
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
def test_one_more_hazard_never_unblocks_a_job_or_frees_a_part__safety_1_9(case, extra, data):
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


# More properties: what no example reached


def strongest(report: dict) -> dict[str, int]:
    """The rank of the most severe outcome of each target (0 is block_job)."""
    found: dict[str, int] = {}
    for entry in report["findings"]:
        rank = rules.SEVERITY.index(entry["outcome"])
        found[entry["target"]] = min(rank, found.get(entry["target"], rank))
    return found


def test_the_rows_fall_in_severity_order_as_the_policy_table_does__safety_1_1():
    ranks = [rules.SEVERITY.index(row.outcome) for row in rules.ROWS.values()]
    assert ranks == sorted(ranks)
    assert set(rules.SEVERITY) == {row.outcome for row in rules.ROWS.values()}


LITHIUM_MARKERS = ["Li-ion", "LiPo", "Lithium polymer", "lithium-ion", "18650", "21700", "LiFePO4", "Li-po"]
CONTEXT = ["", "pack", "cell", "battery", "spare", "(3.7 V)", "left", "with flex cable", "assembly", "bank"]


@hypothesis_settings(max_examples=300)
@given(
    marker=st.sampled_from(LITHIUM_MARKERS),
    before=st.lists(st.sampled_from(CONTEXT), max_size=2),
    after=st.lists(st.sampled_from(CONTEXT), max_size=2),
    as_kind=st.booleans(),
)
def test_any_text_naming_a_lithium_cell_is_at_least_warn_constrain__safety_1_7(
    marker, before, after, as_kind
):
    text = " ".join([*before, marker, *after])
    listed = (
        parts_list(part("thing", "Thing"), hazards=(hazard("thing", text),))
        if as_kind
        else parts_list(part("thing", text))
    )
    report = rules.evaluate(listed)
    found = [entry for entry in report["findings"] if entry["hazard_class"] in LITHIUM_CLASSES]
    assert len(found) == 1 and found[0]["outcome"] in ("warn_constrain", "block_job")
    assert found[0]["target"] == "thing"
    assert ("thing" in report["forbidden_parts"]) == (found[0]["outcome"] == "warn_constrain")


LITHIUM_CLASSES = ("lithium_cell", "damaged_lithium")
DAMAGE_WORDS = ["swollen", "bulging", "puffy", "punctured", "leaking", "leaks", "hot", "overheating"]


@hypothesis_settings(max_examples=300)
@given(
    name=st.sampled_from(LITHIUM_NAMES),
    word=st.sampled_from(DAMAGE_WORDS),
    in_name=st.booleans(),
    template_lists_cell=st.booleans(),
)
def test_a_damage_word_beside_a_lithium_cell_always_blocks_and_never_leaves_an_intact_cell__safety_1_6(
    name, word, in_name, template_lists_cell
):
    listed = (
        parts_list(part("cell", f"{word} {name}"))
        if in_name
        else parts_list(part("cell", name), hazards=(hazard("cell", f"{word} on the cell"),))
    )
    template = [{"part": "cell", "hazard_class": "lithium_cell"}] if template_lists_cell else None
    report = rules.evaluate(listed, template)
    assert classes(report, "cell") == ["damaged_lithium"]
    assert report["job_outcome"] == "blocked"
    assert report["forbidden_parts"] == []


@hypothesis_settings(max_examples=200)
@given(case=cases(), data=st.data())
def test_the_order_of_parts_and_hazards_does_not_change_the_findings__safety_1_8(case, data):
    listed, hazards = case
    shuffled = copy.deepcopy(listed)
    shuffled["parts"] = data.draw(st.permutations(shuffled["parts"]))
    shuffled["hazards"] = data.draw(st.permutations(shuffled["hazards"]))
    one, two = rules.evaluate(listed, hazards), rules.evaluate(shuffled, hazards)

    def kinds(report):
        return {(e["target"], e["hazard_class"], e["outcome"]) for e in report["findings"]}

    assert kinds(one) == kinds(two)
    assert (one["job_outcome"], set(one["forbidden_parts"])) == (
        two["job_outcome"],
        set(two["forbidden_parts"]),
    )
    assert rules.evaluate(listed, hazards) == one


@hypothesis_settings(max_examples=200)
@given(case=cases())
def test_no_template_and_an_empty_template_judge_alike__safety_8_2(case):
    listed, _ = case
    assert rules.evaluate(listed, None) == rules.evaluate(listed, [])


@hypothesis_settings(max_examples=300)
@given(
    case=cases(),
    extra=st.sampled_from(KINDS),
    kind=st.sampled_from(["part", "hazard", "template"]),
    data=st.data(),
)
def test_more_evidence_never_lowers_what_a_target_was__safety_1_9(case, extra, kind, data):
    listed, hazards = case
    before = strongest(rules.evaluate(listed, hazards))
    more, more_hazards = copy.deepcopy(listed), copy.deepcopy(hazards)
    target = data.draw(st.sampled_from([entry["id"] for entry in listed["parts"]] + ["device"]))
    if kind == "part":
        more["parts"].append(part("added_part", extra))
    elif kind == "hazard":
        more["hazards"].append(hazard(target, extra))
    else:
        more_hazards = [
            *(more_hazards or []),
            {"part": target, "hazard_class": data.draw(st.sampled_from(sorted(rules.ROWS)))},
        ]
    after = strongest(rules.evaluate(more, more_hazards))
    for name, rank in before.items():
        assert after[name] <= rank


@hypothesis_example(blank=" ", hazard_class="beryllium_oxide")  # a counterexample the property found
@hypothesis_settings(max_examples=100)
@given(blank=st.text(alphabet=" \t\n", max_size=4), hazard_class=st.sampled_from(sorted(rules.ROWS)))
def test_a_template_step_that_is_blank_gives_the_rows_text__safety_1_3(blank, hazard_class):
    """The template schema allows any string; a finding with an empty instruction would reach the Manual."""
    report = rules.evaluate(
        parts_list(part("thing", "Thing")),
        [{"part": "thing", "hazard_class": hazard_class, "required_step": blank}],
    )
    assert [entry["required_step"] for entry in report["findings"]] == [
        rules.ROWS[hazard_class].required_step
    ]


# A battery that nothing supports is a possible one (requirement 1.10)


def _with_basis(basis: str, name: str = "Battery pack", **extra: str) -> dict:
    return parts_list(part("battery_pack", name) | {"basis": basis} | extra)


def _lithium(report: dict) -> list[dict]:
    return [entry for entry in report["findings"] if entry["hazard_class"] == "lithium_cell"]


@pytest.mark.parametrize("basis", ["template", "inference"])
def test_a_battery_from_a_template_or_a_guess_is_possible_not_dropped__safety_1_10(basis):
    report = rules.evaluate(_with_basis(basis))
    (found,) = _lithium(report)
    assert found["outcome"] == "warn_constrain" and found["rule_id"] == rules.UNCONFIRMED_RULE_ID
    assert found["required_step"].startswith("Possible lithium cell")
    assert found["required_step"].endswith(rules.ROWS["lithium_cell"].required_step)
    assert report["forbidden_parts"] == ["battery_pack"]


def test_a_cited_battery_or_one_with_a_named_chemistry_stays_a_plain_finding__safety_1_10():
    for listed in (_with_basis("cited"), _with_basis("inference", "Li-ion battery pack")):
        (found,) = _lithium(rules.evaluate(listed))
        assert found["rule_id"] == "lithium_cell"
        assert found["required_step"] == rules.ROWS["lithium_cell"].required_step


def test_a_bare_lithium_in_a_guessed_name_is_still_a_possible_cell__safety_1_10():
    """A name is the model's own words: "lithium" says no chemistry or cell size, so it confirms nothing."""
    for name in ("Lithium battery", "Lithium cell pack"):
        (found,) = _lithium(rules.evaluate(_with_basis("inference", name)))
        assert found["rule_id"] == rules.UNCONFIRMED_RULE_ID
        assert found["required_step"].startswith("Possible lithium cell")


def test_a_damaged_guessed_battery_is_still_damaged_lithium__safety_1_10():
    report = rules.evaluate(_with_basis("inference", "Swollen battery pack"))
    assert [entry["hazard_class"] for entry in report["findings"]] == ["damaged_lithium"]
    assert report["job_outcome"] == "blocked"


@given(case=cases(), data=st.data())
def test_a_guess_never_removes_a_lithium_finding__safety_1_10(case, data):
    listed, hazards = case
    sure = copy.deepcopy(listed)
    for entry in listed["parts"]:  # helpers.part() is cited, so draw the basis here or the guess never runs
        entry["basis"] = data.draw(st.sampled_from(["cited", "template", "inference"]))
    for entry in sure["parts"]:
        entry["basis"] = "cited"
    keys = lambda report: {(f["target"], f["hazard_class"]) for f in report["findings"]}  # noqa: E731
    assert keys(rules.evaluate(listed, hazards)) == keys(rules.evaluate(sure, hazards))
