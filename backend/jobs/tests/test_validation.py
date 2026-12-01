"""What a contract error says. The text is stored on a failed job and shown to the user."""

import pytest

from jobs.validation import ContractError, validate


def message(kind: str, payload: object) -> str:
    with pytest.raises(ContractError) as caught:
        validate(kind, payload)
    return str(caught.value)


def test_a_valid_payload_passes__orchestrator_2():
    validate("user_inventory", {"extras": [], "tools": ["spudger"], "constraints": []})


def test_the_error_names_the_kind_the_place_and_the_fault__orchestrator_2():
    payload = {"extras": "a drawer full", "tools": [], "constraints": []}
    assert message("user_inventory", payload) == (
        "user_inventory does not match its schema: $.extras: 'a drawer full' is not of type 'array'"
    )


def test_three_faults_are_all_listed__orchestrator_2():
    text = message("user_inventory", {"extras": 1, "tools": 2, "constraints": 3})
    assert text == (
        "user_inventory does not match its schema: $.constraints: 3 is not of type 'array'; "
        "$.extras: 1 is not of type 'array'; $.tools: 2 is not of type 'array'"
    )


def test_past_three_faults_the_rest_are_counted__orchestrator_2():
    step = {"id": 7, "title": 8, "kind": 9, "depends_on": 10}
    text = message("step_graph", {"steps": [step, step]})
    assert text.count("; ") == 2
    listed = text.split(": ", 1)[1].count("$.steps")
    more = int(text.rsplit("(and ", 1)[1].removesuffix(" more)"))
    assert listed == 3
    assert more >= 5
