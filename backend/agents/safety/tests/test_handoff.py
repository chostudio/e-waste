"""The disposal card of a blocked job (safety-gate spec input, requirements 4 and 7; the `block_job` outcome
in .kiro/steering/safety-policy.md). The wording is the card's own; what a card must hold comes from the
policy, and every link from the sources of docs/research/10-safety-impact.md."""

import json
import re

import pytest
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents.safety import handoff, rules
from contracts.disposal_handoff_schema import DisposalHandoff
from jobs.validation import validate

from .helpers import ROOT, cases, example, hazard, part, parts_list, template

OREGON_ECYCLES = "https://www.oregon.gov/deq/ecycles/Pages/default.aspx"
# One part per block_job row of the policy, named so that its rule fires.
BLOCKING = {
    "crt": "CRT picture tube",
    "microwave": "Magnetron",
    "refrigerant": "Refrigerant line set",
    "ionization_smoke_detector": "Ionization chamber",
    "damaged_lithium": "Leaking lithium-ion cell",
}


def swollen_card(zip_code: str = "97331") -> dict:
    listed = example("swollen_power_bank", "parts_list")
    report = rules.evaluate(listed, template("power_bank")["hazards"])
    return handoff.card(report["findings"], listed, zip_code)


def card_for(name: str, zip_code: str = "", brand: str = "Acme") -> dict:
    listed = parts_list(part("thing", name), part("lid", "Top cover"), brand=brand)
    return handoff.card(rules.evaluate(listed)["findings"], listed, zip_code)


def text_of(lines: list[str]) -> str:
    return " ".join(lines).lower()


def researched_links() -> set[str]:
    research = (ROOT / "docs" / "research" / "10-safety-impact.md").read_text(encoding="utf-8")
    return set(re.findall(r"https://[^\s)]+", research.split("## Sources")[1]))


# The swollen power bank


def test_the_swollen_power_bank_gets_a_card_shaped_like_the_example__safety_9_2():
    card = swollen_card()
    written = example("swollen_power_bank", "disposal_handoff")
    validate("disposal_handoff", card)
    assert set(card) == set(written)
    assert card["zip"] == "97331"
    assert {option["kind"] for option in card["dropoff_options"]} == {
        option["kind"] for option in written["dropoff_options"]
    }


def test_the_reason_names_the_blocking_part_and_its_class_in_one_sentence__safety_4_3():
    reason = swollen_card()["reason"]
    assert "Lithium-ion cell pack" in reason
    assert "swollen, punctured, leaking or hot" in reason  # the policy's words for damaged_lithium
    assert reason.endswith(".") and ". " not in reason


def test_the_card_says_what_the_policy_row_says_to_do__safety_4_4():
    # "Stop charging. Isolate it. Contact the manufacturer. Never a collection box."
    card = swollen_card()
    now, never = text_of(card["do_now"]), text_of(card["do_not"])
    assert "stop charging" in now and "manufacturer" in now
    assert "collection box" in never


def test_the_card_rules_out_trash_curbside_bin_and_mail__safety_4_5():
    never = text_of(swollen_card()["do_not"])
    assert "trash" in never and "curbside" in never and "mail" in never


def test_the_oregon_option_carries_the_programs_page_and_phone__safety_7_2():
    options = {option["kind"]: option for option in swollen_card()["dropoff_options"]}
    assert options["oregon_ecycles"]["url"] == OREGON_ECYCLES
    assert options["oregon_ecycles"]["phone"] == "888-769-0149"
    assert "97331" in options["oregon_ecycles"]["label"]
    assert "97331" in options["household_hazardous_waste"]["label"]


# The manufacturer contact


def test_a_damaged_battery_of_a_known_brand_names_the_brand__safety_4_7():
    assert "Acme" in card_for("Leaking lithium-ion cell", brand="Acme")["manufacturer_contact"]


@pytest.mark.parametrize("brand", ["Unbranded", "unbranded", "Unknown", "unknown (no label)", "", " "])
def test_a_damaged_battery_of_no_known_brand_sends_the_user_to_the_seller__safety_4_7(brand):
    contact = card_for("Leaking lithium-ion cell", brand=brand)["manufacturer_contact"]
    assert "seller" in contact
    assert brand.strip() == "" or brand not in contact


@pytest.mark.parametrize("hazard_class", sorted(set(BLOCKING) - {"damaged_lithium"}))
def test_only_a_damaged_battery_gets_a_manufacturer_contact__safety_4_7(hazard_class):
    assert "manufacturer_contact" not in card_for(BLOCKING[hazard_class])


# Every block_job row


@pytest.mark.parametrize("zip_code", ["", "97331", "10001"])
@pytest.mark.parametrize("hazard_class", sorted(BLOCKING))
def test_every_blocking_class_gets_a_valid_card_that_names_the_part__safety_4_3(hazard_class, zip_code):
    card = card_for(BLOCKING[hazard_class], zip_code)
    validate("disposal_handoff", card)
    assert BLOCKING[hazard_class] in card["reason"]
    assert card["reason"].endswith(".") and ". " not in card["reason"]


def test_the_rows_with_a_card_are_the_block_job_rows__safety_4_10():
    assert set(BLOCKING) == {name for name, row in rules.ROWS.items() if row.outcome == "block_job"}
    for name in BLOCKING:
        listed = parts_list(part("thing", BLOCKING[name]))
        assert name in [entry["hazard_class"] for entry in rules.evaluate(listed)["findings"]]


@pytest.mark.parametrize("hazard_class", ["crt", "microwave", "refrigerant", "damaged_lithium"])
def test_a_blocked_device_stays_out_of_trash_curbside_bin_and_mail__safety_4_5(hazard_class):
    never = text_of(card_for(BLOCKING[hazard_class])["do_not"])
    assert "trash" in never and "curbside" in never and "mail" in never


def test_an_ionization_smoke_detector_may_go_in_the_household_garbage__safety_4_5():
    # The policy row: "Remove the battery. Household garbage or a community program."
    card = card_for(BLOCKING["ionization_smoke_detector"])
    now, never = text_of(card["do_now"]), text_of(card["do_not"])
    assert "remove the battery" in now and "household garbage" in now and "community" in now
    assert "trash" not in never and "garbage" not in never
    assert "open" in never


def test_a_crt_is_handed_off_unopened__safety_4_4():
    # The policy row: "Do not open. Hand off to Oregon E-Cycles or a certified recycler."
    card = card_for(BLOCKING["crt"], "97331")
    assert "open" in text_of(card["do_not"])
    assert [option["kind"] for option in card["dropoff_options"]] == ["oregon_ecycles", "certified_recycler"]


def test_a_device_wide_finding_is_about_the_device__safety_4_3():
    listed = parts_list(part("lid", "Top cover"))
    report = rules.evaluate(listed, [{"part": "device", "hazard_class": "microwave"}])
    assert "this device" in handoff.card(report["findings"], listed, "")["reason"]


def test_the_most_urgent_block_writes_the_card__safety_4_6():
    # A CRT is safe while it sits closed; a damaged battery can catch fire where it lies.
    listed = parts_list(
        part("tube", "CRT picture tube"),
        part("pack", "Backup battery"),
        hazards=(hazard("pack", "swollen battery"),),
    )
    report = rules.evaluate(listed)
    assert [entry["hazard_class"] for entry in report["findings"]] == ["crt", "damaged_lithium"]
    card = handoff.card(report["findings"], listed, "")
    assert "Backup battery" in card["reason"] and "manufacturer_contact" in card


def test_a_report_that_blocks_nothing_has_no_card__safety_4_8():
    listed = example("hdd_demo", "parts_list")
    report = rules.evaluate(listed, template("hdd_35")["hazards"])
    with pytest.raises(ValueError, match="no block_job finding"):
        handoff.card(report["findings"], listed, "97331")


# The ZIP code and the links


def test_without_a_zip_the_card_has_none_and_still_has_drop_off_options__safety_7_3():
    card = swollen_card("")
    validate("disposal_handoff", card)
    assert "zip" not in card
    assert "ZIP" not in json.dumps(card)
    assert card["dropoff_options"]


def test_oregon_e_cycles_is_offered_only_where_it_can_be_reached__safety_7_2():
    def kinds(zip_code: str) -> list[str]:
        return [option["kind"] for option in swollen_card(zip_code)["dropoff_options"]]

    assert "oregon_ecycles" in kinds("97331")
    assert "oregon_ecycles" in kinds("")  # the ZIP is not known yet
    assert "oregon_ecycles" not in kinds("10001")  # New York


@pytest.mark.parametrize("zip_code", ["", "97331", "10001"])
@pytest.mark.parametrize("hazard_class", sorted(BLOCKING))
def test_every_drop_off_option_is_a_researched_link__safety_7_1(hazard_class, zip_code):
    known = researched_links()
    for option in card_for(BLOCKING[hazard_class], zip_code)["dropoff_options"]:
        assert option["url"] in known


digits = st.text(alphabet="0123456789", min_size=3, max_size=3)


@given(first=digits, second=digits, hazard_class=st.sampled_from(sorted(BLOCKING)), oregon=st.booleans())
def test_a_card_holds_nothing_about_a_zip_but_the_zip_itself__safety_7_4(first, second, hazard_class, oregon):
    """Two ZIP codes of one region get the same card, the code aside: no locator data is kept or cached."""
    region = "97" if oregon else "10"
    one, other = (
        card_for(BLOCKING[hazard_class], region + first),
        card_for(BLOCKING[hazard_class], region + second),
    )
    assert json.loads(json.dumps(one).replace(region + first, region + second)) == other


# Properties, on the reports the rules give


@hypothesis_settings(max_examples=200)
@given(case=cases(), zip_code=st.one_of(st.just(""), st.from_regex(r"[0-9]{5}", fullmatch=True)))
def test_every_blocked_report_gets_a_valid_card__safety_4_2(case, zip_code):
    listed, hazards = case
    report = rules.evaluate(listed, hazards)
    if report["job_outcome"] != "blocked":
        with pytest.raises(ValueError):
            handoff.card(report["findings"], listed, zip_code)
        return
    card = handoff.card(report["findings"], listed, zip_code)
    validate("disposal_handoff", card)
    DisposalHandoff.model_validate(card)
    assert card.get("zip", "") == zip_code
    assert all(option.get("url") for option in card["dropoff_options"])
    blocking = {entry["hazard_class"] for entry in report["findings"] if entry["outcome"] == "block_job"}
    assert ("manufacturer_contact" in card) == ("damaged_lithium" in blocking)
