"""The Ideator stage in replay mode (ideator spec requirements 1, 3 and 4)."""

import copy

import pytest
from pydantic import ValidationError

from agents import llm
from agents.ideator import run as stage
from agents.ideator.run import Ideator, Inputs, prompt_inputs, run
from jobs import demo
from jobs.models import Job

EXAMPLE = demo.recorded_output("build_ideas")
INPUTS = {kind: demo.recorded_output(kind) for kind in ("parts_list", "safety_report", "user_inventory")}
DEMO_JOB = {"replay": True, "template_category": "hdd_35"}


def given(round_: int = 1) -> Inputs:
    return Inputs(INPUTS["parts_list"], INPUTS["safety_report"], INPUTS["user_inventory"], round_)


def proposals(*tiers: int, ids: list[str] | None = None) -> dict:
    """A proposal set of the given tiers, each a copy of the demo's tier 0 idea with the tier changed."""
    base = stage._demo_proposals()["proposals"][0]
    ids = ids or [f"idea_{n}" for n in range(1, len(tiers) + 1)]
    return {
        "proposals": [
            base | {"idea_id": idea_id, "tier": tier} for idea_id, tier in zip(ids, tiers, strict=True)
        ]
    }


def check(answer: dict, round_: int = 1) -> None:
    token = stage._INPUTS.set(given(round_))
    try:
        Ideator.model_validate(answer)
    finally:
        stage._INPUTS.reset(token)


def test_the_demo_job_replays_its_seeded_fixture_into_the_example__ideator_4_3_and_4_4():
    out = run(Job(**DEMO_JOB), INPUTS)["build_ideas"]
    assert out["round"] == EXAMPLE["round"] == 2
    assert out["ideas"] == EXAMPLE["ideas"]
    assert [(r["title"], r["reason"]) for r in out["rejected"]] == [
        (r["title"], r["reason"]) for r in EXAMPLE["rejected"]
    ]
    assert all(r["detail"] for r in out["rejected"])


def test_the_demo_fixture_is_seeded_and_the_stage_replays_it__ideator_1_4_and_4_4():
    with llm.collect_replays() as replays:
        run(Job(**DEMO_JOB), INPUTS)
    assert [replay.seeded for replay in replays] == [True]


def test_a_changed_input_has_no_fixture_and_fails_naming_the_stage__ideator_1_4():
    other = copy.deepcopy(INPUTS)
    other["user_inventory"]["tools"].append("hammer")
    with pytest.raises(llm.MissingFixture, match="ideator"):
        run(Job(**DEMO_JOB), other)


def test_the_request_holds_the_artifacts_and_the_lists_code_worked_out__ideator_1_1():
    texts = [block.text for block in prompt_inputs(Job(**DEMO_JOB), INPUTS) if isinstance(block, llm.Text)]
    assert [text.split(":")[0] for text in texts] == [
        "PartsList",
        "SafetyReport",
        "UserInventory",
        "Worked out by code from the artifacts above",
    ]
    assert "Forbidden ids, never in parts_used: none" in texts[-1]
    assert "inv_clock_movement" in texts[-1]


def test_the_prompt_asks_for_one_model_and_one_effort__ideator_1_3():
    prompt = llm.load_prompt("ideator")
    assert (prompt.model, prompt.effort) == ("sonnet-5.5", "medium")


def test_an_answer_that_lacks_a_tier_is_refused_in_the_first_round__ideator_1_2():
    with pytest.raises(ValidationError, match="each tier"):
        check(proposals(0, 1))


def test_a_later_round_may_skip_a_tier__ideator_1_2():
    check(proposals(0, 1), round_=2)


def test_an_answer_that_repeats_an_idea_id_is_refused__ideator_1_2():
    with pytest.raises(ValidationError, match="unique"):
        check(proposals(0, 1, 2, ids=["idea_1", "idea_2", "idea_2"]))


def test_an_answer_with_no_accepted_idea_is_refused_with_the_reasons__ideator_3_4():
    answer = proposals(0, 1, 2)
    for proposal in answer["proposals"]:
        proposal["parts_used"] = ["ghost_part"]
    with pytest.raises(ValidationError, match="unknown_part"):
        check(answer)


def test_a_rejected_idea_alone_is_not_an_error__ideator_3_2():
    answer = proposals(0, 1, 2)
    answer["proposals"][0]["parts_used"] = ["ghost_part"]
    check(answer)


@pytest.mark.django_db
def test_a_live_job_starts_at_round_one_and_counts_on__ideator_3_3():
    job = Job.objects.create()
    assert stage.round_of(job) == 1
    job.add_artifact("build_ideas", EXAMPLE)
    assert stage.round_of(job) == EXAMPLE["round"] + 1
