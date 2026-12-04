"""The Teardown stage (teardown spec input, requirements 1, 3, 4, 9 and source priorities 1, 2 and 5; S2 of
SLICE.md)."""

import copy
import json
import shutil
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from pydantic import ValidationError

from agents import llm
from agents.llm import providers
from agents.llm.canonical import canonical_request
from agents.llm.tests.helpers import FakeClient
from agents.teardown import request, rules
from agents.teardown.run import Teardown, find, prompt_inputs, run
from agents.tools import ifixit
from agents.tools.records import MissingToolRecord, write_record
from jobs import demo
from jobs.models import Job

EXAMPLE = demo.recorded_output("parts_list")
VERIFIED = demo.recorded_output("verified_product")
INPUTS = {"verified_product": VERIFIED}
COMMITTED = Path(settings.FIXTURES_ROOT)
DEMO_JOB = {"replay": True, "template_category": "hdd_35"}


@pytest.fixture
def fixtures(settings, tmp_path) -> Path:
    """An empty fixtures folder holding only the committed tool records."""
    shutil.copytree(COMMITTED / "tools", tmp_path / "tools")
    settings.FIXTURES_ROOT = tmp_path
    return tmp_path


def texts(blocks) -> list[str]:
    return [block.text for block in blocks if isinstance(block, llm.Text)]


# Requirement 1 and the demo job


def test_the_demo_job_replays_the_seeded_example__teardown_1():
    """The committed seeded fixture (`seed_fixture teardown`) is the demo's answer; code leaves it as is."""
    assert run(Job(**DEMO_JOB), INPUTS) == {"parts_list": EXAMPLE}


def test_the_demo_guides_come_from_seeded_reference_records__teardown_1():
    found = find(Job(**DEMO_JOB), VERIFIED)
    assert (found.match, list(found.guides)) == ("family", [159818, 168938])
    # The iFixit records only: the Researcher's tool records are recorded, not seeded.
    records = [
        json.loads(path.read_text())
        for path in (COMMITTED / "tools").rglob("*.json")
        if "ifixit" in path.parent.name
    ]
    assert len(records) == 3 and all(record["seeded"] is True for record in records)


def test_a_job_that_is_not_a_replay_job_cannot_read_a_guide_yet__teardown_1(settings):
    settings.LLM_PROVIDER = "bedrock"
    with pytest.raises(ifixit.LiveIfixitNotBuilt):
        run(Job(replay=False, template_category="hdd_35"), INPUTS)


def test_a_product_with_no_search_record_fails_naming_the_tool__teardown_1(fixtures):
    other = copy.deepcopy(VERIFIED)
    other["product"]["model"] = "WD5000AAKS"
    with pytest.raises(MissingToolRecord, match="tool ifixit_find"):
        run(Job(**DEMO_JOB), {"verified_product": other})


# Requirement 3: what code parses from a guide goes into the request


GUIDE = {
    "guideid": 1001,
    "revisionid": 7,
    "url": "https://www.ifixit.com/Guide/1001",
    "authors": ["A. Fixer", "B. Mender"],
    "license": "CC BY-NC-SA 3.0",
    "tools": ["Spudger", "TR8 Torx Screwdriver"],
    "steps": [
        {"stepid": 501, "lines": [{"lineid": 11, "caution": False}, {"lineid": 12, "caution": True}]},
        {"stepid": 502, "lines": [{"lineid": 21, "caution": True}]},
    ],
}
ON_GUIDE = rules.Found(guides={1001: GUIDE}, match="exact")


def test_the_tools_list_and_the_caution_lines_reach_the_request__teardown_3():
    (_, guide_text, *_) = texts(request.blocks(VERIFIED, ON_GUIDE))
    assert "Source S1: iFixit guide 1001, found for the exact model." in guide_text
    assert "Tools list: Spudger; TR8 Torx Screwdriver." in guide_text
    assert "Lines with a caution icon, each a hazard candidate: step 1 line 12; step 2 line 21." in guide_text


def test_the_demo_request_says_what_its_seeded_records_do_not_know__teardown_3():
    blocks = prompt_inputs(Job(**DEMO_JOB), INPUTS)
    s1, s2 = texts(blocks)[1:3]
    assert "Steps: 15." in s1 and "Tools list: empty." in s1 and "Revision: not recorded." in s1
    assert "Steps: not recorded." in s2 and "Tools list: not recorded." in s2
    # No revision means no Guide block: there is no text to carry and no (guideid, revisionid) to key it by.
    assert not any(isinstance(block, llm.Guide) for block in blocks)


# Requirement 4: one model call; the guide text goes only to the live request


def test_a_guide_is_keyed_by_its_ids_and_its_text_goes_only_to_the_live_request__teardown_4(
    settings, monkeypatch
):
    line = "Lift the cover off slowly from the left edge."
    blocks = request.blocks(VERIFIED, ON_GUIDE, {1001: line})
    assert llm.Guide(1001, 7) in blocks
    call = llm.make_call("teardown", blocks, Teardown)
    assert line not in json.dumps(canonical_request(call))
    reworded = llm.make_call("teardown", request.blocks(VERIFIED, ON_GUIDE, {1001: "Other words."}), Teardown)
    assert llm.call_key(reworded) == llm.call_key(call)
    revised = rules.Found(guides={1001: GUIDE | {"revisionid": 8}}, match="exact")
    new_revision = llm.make_call("teardown", request.blocks(VERIFIED, revised), Teardown)
    assert llm.call_key(new_revision) != llm.call_key(call)
    client = FakeClient(Teardown.model_validate(EXAMPLE))
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(providers, "make_client", lambda call: client)
    llm.run("teardown", blocks, Teardown)
    (sent,) = client.calls
    sent_texts = [block["text"] for block in sent["messages"][0]["content"]]
    assert f"iFixit guide 1001, revision 7:\n{line}" in sent_texts


def test_an_answer_that_breaks_a_rule_against_the_request_fails_the_replay__teardown_4_5(fixtures):
    job = Job(**DEMO_JOB)
    broken = copy.deepcopy(EXAMPLE)
    broken["parts"][0]["source"] = "S1#step16"
    llm.seed(llm.make_call("teardown", prompt_inputs(job, INPUTS), Teardown), broken)
    with pytest.raises(ValidationError, match="names a step that guide 159818 lacks"):
        run(job, INPUTS)
    # The same answer passes the checks that need no request, as when seed_fixture checks an example.
    Teardown.model_validate(broken)


# Requirement 9 and source priority 5: the settled template


def test_the_request_carries_the_jobs_settled_template__teardown_9():
    template = texts(prompt_inputs(Job(replay=True, template_category="drive_25"), INPUTS))[-1]
    assert template.startswith("Category template T1, templates/categories/drive_25.json, settled at the")
    assert '"category": "drive_25"' in template and "aliases" not in template


def test_after_none_of_these_the_request_carries_no_template__teardown_9():
    blocks = prompt_inputs(Job(replay=True, template_category="none"), INPUTS)
    assert texts(blocks)[-1] == request.NO_TEMPLATE


def test_the_demo_request_seed_fixture_computes_is_the_one_the_demo_job_makes__teardown_9():
    """jobs/demo.py computes the demo's request with an unsaved Job that has no template settled."""
    assert prompt_inputs(Job(replay=True), INPUTS) == prompt_inputs(Job(**DEMO_JOB), INPUTS)


def test_with_no_guide_found_the_template_is_the_only_source__teardown_priority_5(fixtures):
    write_record(
        ifixit.FIND_TOOL,
        {"brand": "Acme", "model": "X1", "category": "3.5in SATA hard drive"},
        {"seeded": True, "match": "none", "guideids": []},
        ifixit_texts=(),
    )
    verified = copy.deepcopy(VERIFIED)
    verified["product"] |= {"brand": "Acme", "model": "X1"}
    found = find(Job(**DEMO_JOB), verified)
    assert (found.guides, found.match) == ({}, "none")
    assert texts(request.blocks(verified, found))[1] == request.NO_GUIDE
    # An answer that still cites a guide is rejected.
    assert any("which the request did not carry" in problem for problem in rules.problems(EXAMPLE, found))


# seed_fixture (SLICE.md, S2)


def test_seed_fixture_stores_the_example_under_the_demo_request_key__slice_s2(fixtures):
    call_command("seed_fixture", "teardown")
    (path,) = (fixtures / "teardown").glob("*.json")
    assert path.stem == llm.call_key(demo.model_request("teardown"))
    fixture = json.loads(path.read_text())
    assert (fixture["seeded"], fixture["response"], fixture["model_id"]) == (True, EXAMPLE, None)
    # The committed fixture is the one the command writes today: rerun it after a prompt or schema change.
    assert path.read_bytes() == (COMMITTED / "teardown" / path.name).read_bytes()
