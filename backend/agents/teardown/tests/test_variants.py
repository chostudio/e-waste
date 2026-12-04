"""Variant rules (teardown requirement 11): the template parts a device lacks, and what goes with them."""

import copy
import json
import re
from typing import Any

import pytest
from django.conf import settings
from hypothesis import assume, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents.teardown import rules, variants
from agents.teardown.run import find
from agents.teardown.tests.test_rules import valid_cases
from agents.tools import ifixit
from agents.tools.records import write_record
from jobs.models import Job

TEMPLATES = settings.DATA_ROOT / "templates" / "categories"


def template(category: str) -> dict[str, Any]:
    return json.loads((TEMPLATES / f"{category}.json").read_text())


def product(category: str, model: str = "X1", **specs: str) -> dict[str, Any]:
    return {"brand": "Acme", "model": model, "category": category, "specs": specs}


def gone(name: str, **kwargs: Any) -> set[str]:
    return variants.dropped(template(name), product(**kwargs))


# The rules of the three templates that have variant notes (requirement 11.1, 8.3)


@pytest.mark.parametrize("spec", [{"speed": "5400 rpm"}, {"speed": "7200rpm"}, {"type": "SSHD hybrid"}])
def test_a_drive_with_a_spindle_speed_or_a_hard_drive_word_is_a_hard_drive__teardown_11_1(spec):
    assert gone("drive_25", category="2.5in SATA drive", **spec) == variants.SSD_ONLY


@pytest.mark.parametrize("text", ["2.5in SATA SSD", "2.5in solid state drive", "2.5in solid-state drive"])
def test_a_drive_that_says_ssd_and_has_no_hard_drive_word_is_an_ssd__teardown_11_1(text):
    assert gone("drive_25", category=text) == variants.HARD_DRIVE_ONLY
    assert gone("drive_25", category="2.5in SATA drive", model="Z", flash="NAND") == variants.HARD_DRIVE_ONLY


def test_a_hard_drive_word_outranks_ssd_and_the_plain_hard_drive_phrase_comes_last__teardown_11_1():
    assert gone("drive_25", category="hybrid SSD drive") == variants.SSD_ONLY
    assert gone("drive_25", category="2.5in SATA hard drive") == variants.SSD_ONLY
    # The plain phrase comes last among the words of one line or of the specs.
    assert gone("drive_25", category="2.5in SATA drive", note="SSD, hard drive") == variants.HARD_DRIVE_ONLY


def test_the_category_and_model_line_outranks_the_specs__teardown_11_5():
    # This asserted HARD_DRIVE_ONLY before: it let an "SSD cache" spec turn a hard drive into an SSD and
    # drop its platters, heads and motor (requirement 11.5 replaces it).
    assert gone("drive_25", category="2.5in SATA hard drive", note="SSD cache") == variants.SSD_ONLY
    # An SSD line with a spindle speed in the specs is a disagreement: drop nothing (requirement 11.7).
    assert gone("drive_25", category="2.5in SATA SSD", note="no platters, 5400 rpm class") == set()
    assert gone("drive_25", category="2.5in SATA drive", model="WD Blue SSD", rpm="5400 rpm") == set()
    assert gone("drive_25", category="2.5in SATA drive", model="WD", note="SSD cache") == (
        variants.HARD_DRIVE_ONLY
    )  # neither word on the line: the specs decide


@pytest.mark.parametrize(
    "spec",
    [
        {"speed": "faster than any HDD"},
        {"type": "not a hybrid"},
        {"note": "no platters"},
        {"note": "without moving platters"},
        {"note": "unlike a 5400 rpm drive"},
    ],
)
def test_a_negated_hard_drive_word_does_not_make_a_hard_drive__teardown_11_5(spec):
    assert gone("drive_25", category="2.5in SATA drive", flash="NAND", **spec) == variants.HARD_DRIVE_ONLY
    # Alone it is no evidence either way.
    assert gone("drive_25", category="2.5in SATA drive", **spec) == set()


def test_a_denial_does_not_reach_across_a_clause__teardown_11_5():
    assert gone("drive_25", category="2.5in SATA drive", note="not an SSD, 5400 rpm") == variants.SSD_ONLY
    assert gone("drive_25", category="2.5in SATA drive", note="SSD (not a hybrid)") == (
        variants.HARD_DRIVE_ONLY
    )


def test_a_drive_with_no_such_word_keeps_every_part__teardown_11_3():
    assert gone("drive_25", category="2.5in SATA drive") == set()


@pytest.mark.parametrize(
    ("category", "specs", "expected"),
    [
        ("wi-fi router", {"power": "12V DC adapter"}, {"backup_battery"}),
        ("wi-fi router", {}, set()),  # the specs do not give the power input
        ("wi-fi router", {"power": "12V DC adapter", "backup": "battery"}, set()),
        ("wi-fi router", {"power": "12V DC adapter", "battery": "3000 mAh"}, set()),
        ("wi-fi router", {"power": "12V DC adapter", "ports": "2 telephone ports"}, set()),
        ("4G LTE router", {"power": "12V DC adapter"}, set()),
        ("portable wi-fi router", {"power": "5V DC"}, set()),
        ("wi-fi router", {"power": "USB-C 5V"}, set()),
    ],
)
def test_the_backup_battery_goes_only_for_a_dc_adapter_and_no_battery_word__teardown_11_1_11_3(
    category, specs, expected
):
    assert gone("wifi_router", category=category, **specs) == expected


@pytest.mark.parametrize(
    ("specs", "expected"),
    [
        ({"antennas": "4 internal antennas"}, {"antennas"}),
        ({"design": "fixed antennas"}, {"antennas"}),
        ({"design": "non-detachable antennas"}, {"antennas"}),
        ({"antennas": "4 external detachable antennas"}, set()),
        ({"design": "internal storage"}, set()),  # "internal" without an antenna on the same line
    ],
)
def test_the_antennas_go_when_they_are_said_to_be_fixed__teardown_11_1_11_3(specs, expected):
    assert gone("wifi_router", category="wi-fi router", **specs) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("runs on 1 AA battery", {"coin_cell", "rechargeable_cell"}),
        ("non-rechargeable, 1 AA", {"coin_cell", "rechargeable_cell"}),
        ("CR2032 coin cell, not rechargeable", {"batteries", "rechargeable_cell"}),
        ("AA-100 receiver", set()),
        ("2 AAA cells", {"coin_cell", "rechargeable_cell"}),
        ("CR2032 coin cell", {"batteries", "rechargeable_cell"}),
        ("built-in battery, USB charging", {"batteries", "coin_cell"}),
        ("rechargeable", {"batteries", "coin_cell"}),
        ("a wireless mouse", set()),
        ("AA or a CR2032", set()),  # two disagree
    ],
)
def test_a_mouse_keeps_the_one_power_source_it_names__teardown_11_1_11_3(text, expected):
    assert gone("wireless_mouse", category="wireless mouse", power=text) == expected


@pytest.mark.parametrize("model", ["AA-100", "AAA2", "CR2032 Pro", "Rechargeable Max", "coin cell edition"])
def test_a_mouse_model_name_drops_no_cell__teardown_11_6(model):
    assert gone("wireless_mouse", category="wireless mouse", model=model) == set()
    assert gone("wireless_mouse", category=f"wireless mouse {model}", model=model, bluetooth="5.0") == set()


@pytest.mark.parametrize(
    ("model", "power"),
    [("CR2032 Pro", "1 AA"), ("Rechargeable Mouse R1", "AA"), ("Mouse", "AA and rechargeable")],
)
def test_a_mouse_whose_name_and_specs_name_other_power_sources_drops_nothing__teardown_11_7(model, power):
    assert gone("wireless_mouse", category="wireless mouse", model=model, power=power) == set()


@pytest.mark.parametrize("text", ["AA-size", "AA-type", "AA-sized cell"])
def test_aa_with_a_hyphen_and_no_model_code_is_an_aa__teardown_11_8(text):
    assert gone("wireless_mouse", category="wireless mouse", power=text) == {"coin_cell", "rechargeable_cell"}


@pytest.mark.parametrize(
    "text",
    ["1 x AA-size 14500 Li-ion", "AA lithium cell", "AAA LiPo", "AA 18650", "rechargeable Li-ion", "14500"],
)
def test_a_mouse_whose_specs_name_lithium_drops_no_cell__teardown_11_9(text):
    assert gone("wireless_mouse", category="wireless mouse", power=text) == set()


def test_a_negated_lithium_mention_still_lets_an_aa_mouse_drop_the_other_cells__teardown_11_9():
    assert gone("wireless_mouse", category="wireless mouse", power="1 AA, no lithium") == {
        "coin_cell",
        "rechargeable_cell",
    }


@hypothesis_settings(max_examples=100, deadline=None)
@given(
    power=st.sampled_from(["AA", "AAA", "CR2032", "coin cell", "rechargeable", "usb charging"]),
    lithium=st.sampled_from(["lithium", "Li-ion", "LiPo", "14500", "18650", "Li-Po"]),
    before=st.booleans(),
)
def test_a_mouse_never_drops_the_lithium_part_when_its_specs_name_lithium__teardown_11_9(
    power, lithium, before
):
    text = f"{lithium} {power}" if before else f"{power} {lithium}"
    assert "rechargeable_cell" not in gone("wireless_mouse", category="wireless mouse", power=text)


def test_an_ssd_line_with_a_spindle_speed_drops_nothing__teardown_11_7():
    assert gone("drive_25", category="2.5in SATA SSD", spindle="7200 rpm") == set()


def test_a_template_with_no_variant_rule_drops_nothing__teardown_11_3():
    assert variants.dropped(template("hdd_35"), product("3.5in SATA hard drive", rpm="7200 rpm")) == set()
    assert variants.dropped(None, product("wireless mouse", power="1 AA")) == set()
    assert variants.dropped(template("wireless_mouse"), None) == set()


# The notes and the table of rules agree (requirement 11.4)


def variant_notes() -> list[tuple[str, dict[str, Any]]]:
    return [
        (path.stem, part)
        for path in sorted(TEMPLATES.glob("*.json"))
        for part in json.loads(path.read_text())["parts"]
        if "Variant rule" in part.get("notes", "")
    ]


def test_every_template_with_a_variant_note_has_a_rule_and_the_parts_it_names__teardown_11_4():
    notes = variant_notes()
    assert {category for category, _ in notes} == set(variants.RULES) == set(variants.DROPPABLE)
    for category, part in notes:
        ids = {entry["id"] for entry in template(category)["parts"]}
        assert variants.DROPPABLE[category] <= ids, f"{category}: a rule names a part the template lacks"
        assert part["id"] in variants.DROPPABLE[category], f"{category}: {part['id']} carries a variant note"
        named = re.findall(r"\(([a-z_0-9, ]+)\)", part["notes"][part["notes"].index("Variant rule") :])
        listed = {name for group in named for name in group.split(", ") if name in ids}
        assert listed <= variants.DROPPABLE[category], f"{category}: the note lists a part the rule lacks"


WORDS = [
    "ssd",
    "hdd",
    "hybrid",
    "5400 rpm",
    "nand",
    "hard drive",
    "battery",
    "dc adapter",
    "antennas",
    "fixed",
    "internal",
    "aa",
    "aaa",
    "cr2032",
    "rechargeable",
    "usb charging",
    "lte",
    "mah",
    "wireless mouse",
]


def battery_parts(category: str) -> set[str]:
    kinds = {"lithium_cell", "button_cell", "damaged_lithium"}
    return {entry["part"] for entry in template(category)["hazards"] if entry["hazard_class"] in kinds}


@hypothesis_settings(max_examples=200, deadline=None)
@given(
    category=st.sampled_from(sorted(variants.RULES)),
    name=st.lists(st.sampled_from(WORDS), max_size=8).map(" ".join),
)
def test_no_part_with_a_battery_hazard_is_dropped_by_a_name_alone__teardown_11_6(category, name):
    # No specs at all: only the category and model say anything, and that is a guess.
    names = variants.dropped(template(category), product("device " + name, model=name))
    assert not names & battery_parts(category)


@hypothesis_settings(max_examples=150, deadline=None)
@given(
    category=st.sampled_from(sorted(variants.RULES)),
    text=st.lists(st.sampled_from(WORDS), max_size=6).map(" ".join),
    key=st.sampled_from(["power", "type", "notes"]),
)
def test_a_rule_names_only_parts_of_its_template_and_never_the_whole_list__teardown_11_1_11_4(
    category, text, key
):
    names = variants.dropped(template(category), product("device " + text, **{key: text}))
    ids = {entry["id"] for entry in template(category)["parts"]}
    assert names <= variants.DROPPABLE[category] <= ids
    assert names < ids
    if category == "drive_25":
        assert not (names & variants.HARD_DRIVE_ONLY and names & variants.SSD_ONLY)


# Dropping (requirement 11.2)


@hypothesis_settings(max_examples=80, deadline=None)
@given(case=valid_cases(), data=st.data())
def test_dropping_parts_removes_every_reference_and_leaves_a_list_that_follows_the_rules__teardown_11_2(
    case, data
):
    parts_list, found = case
    before_call = copy.deepcopy(parts_list)
    names = [entry["id"] for entry in parts_list["parts"]]
    assume(len(names) > 1)
    out = set(data.draw(st.lists(st.sampled_from(names), unique=True, max_size=len(names) - 1)))
    after = variants.apply(parts_list, out)
    assert [entry["id"] for entry in after["parts"]] == [name for name in names if name not in out]
    assert not any(set(entry["access_path"]) & out for entry in after["parts"])
    assert not any(entry["for"] in out for entry in after["fasteners"])
    assert not any(entry["part"] in out for entry in after["hazards"])
    # What stays is what was: the other hazards, fasteners and every field of the kept parts.
    assert len(after["hazards"]) == sum(entry["part"] not in out for entry in parts_list["hazards"])
    assert len(after["fasteners"]) == sum(entry["for"] not in out for entry in parts_list["fasteners"])
    for kept, before in zip(
        after["parts"], [e for e in parts_list["parts"] if e["id"] not in out], strict=True
    ):
        assert {k: v for k, v in kept.items() if k != "access_path"} == {
            k: v for k, v in before.items() if k != "access_path"
        }
    assert rules.problems(after, found) == []
    assert variants.apply(after, out) == after
    assert parts_list == before_call  # apply works on a copy


def test_settle_drops_what_the_variant_rule_names_for_the_confirmed_product__teardown_11_1_11_2():
    mouse = template("wireless_mouse")
    ids = [entry["id"] for entry in mouse["parts"]]
    parts = [
        {
            "id": name,
            "name": name,
            "qty": 1,
            "salvage_value": "low",
            "reusable_as": [],
            "access_path": ["battery_door"] if name in variants.MOUSE_POWER else [],
            "source": "T1",
            "basis": "template",
        }
        for name in ids
    ]
    parts_list = {
        "device": {"brand": "Acme", "model": "X1", "source_match": "template"},
        "sources": [{"id": "T1", "kind": "template", "ref": rules.template_ref("wireless_mouse")}],
        "parts": parts,
        "fasteners": [{"type": "Phillips", "count": 1, "for": "coin_cell", "source": "T1"}],
        "tools_required": [],
        "hazards": [
            {"part": "coin_cell", "kind": "swallow", "severity": "high", "source": "T1"},
            {"part": "batteries", "kind": "leak", "severity": "low", "source": "T1"},
        ],
    }
    found = rules.Found(template=mouse, product=product("wireless mouse", power="1 AA battery"))
    assert rules.problems(parts_list, found) == []
    settled = rules.settle(parts_list, found)
    assert [entry["id"] for entry in settled["parts"]] == [
        n for n in ids if n not in {"coin_cell", "rechargeable_cell"}
    ]
    assert settled["fasteners"] == []
    assert [entry["part"] for entry in settled["hazards"]] == ["batteries"]
    # With no evidence the same list keeps every part.
    unchanged = rules.settle(parts_list, rules.Found(template=mouse, product=product("wireless mouse")))
    assert [entry["id"] for entry in unchanged["parts"]] == ids


def test_find_carries_the_confirmed_product_to_the_rules__teardown_11_1(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    verified = {"verdict": "match", "product": product("wireless mouse", power="1 AA"), "sources": []}
    arguments = {"brand": "Acme", "model": "X1", "category": "wireless mouse"}
    record = {"seeded": True, "match": "none", "guideids": []}
    write_record(ifixit.FIND_TOOL, arguments, record, ifixit_texts=())
    found = find(Job(replay=True, template_category="wireless_mouse"), verified)
    assert found.product == verified["product"] and found.guides == {}
    assert variants.dropped(found.template, found.product) == {"coin_cell", "rechargeable_cell"}
