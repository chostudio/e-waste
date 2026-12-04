"""An optional field a live model fills with null is left out before the schema check (live eval)."""

import copy
import json

from django.conf import settings

from jobs.validation import validate, without_forbidden_nulls


def example() -> dict:
    return json.loads((settings.DATA_ROOT / "schemas/examples/hdd_demo/parts_list.json").read_text())


def test_a_null_fastener_note_is_left_out_and_the_parts_list_passes__teardown_live_nulls():
    payload = example()
    for fastener in payload["fasteners"][:3]:
        fastener["notes"] = None
    fixed = without_forbidden_nulls("parts_list", payload)
    validate("parts_list", fixed)
    assert all("notes" not in fastener for fastener in fixed["fasteners"][:3])


def test_a_valid_payload_comes_back_unchanged__teardown_live_nulls():
    payload = example()
    before = copy.deepcopy(payload)
    assert without_forbidden_nulls("parts_list", payload) == before


def test_a_null_in_a_required_field_stays_for_validate_to_refuse__teardown_live_nulls():
    payload = example()
    payload["parts"][0]["id"] = None
    assert without_forbidden_nulls("parts_list", payload)["parts"][0]["id"] is None
