"""The Ideator stage: PartsList, SafetyReport and UserInventory in, one BuildIdeas out (ideator spec input).

run(job, inputs) asks the model once through llm.run with replay=job.replay, which gives raw proposals. The
validator (validator.py) then splits them into `ideas` and `rejected`: the model proposes, code decides. The
answer is checked twice (contracts.md): by the generated BuildIdea model, which Proposal extends, and then, on
the payload, against the JSON Schema.
"""

import json
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Literal, Self

from django.conf import settings
from pydantic import BaseModel, Field, model_validator

from agents import llm
from agents.llm.blocks import Block
from contracts import build_ideas_schema
from jobs.models import Job, Kind
from jobs.validation import validate as validate_schema

from . import request, validator

STAGE = "ideator"
HazardFlag = Literal["weapon", "high_voltage", "salvaged_cell_power"]


# No docstrings on the two output classes: Pydantic would put them in the output schema, which goes to the
# model and into the fixture key.
class Proposal(build_ideas_schema.BuildIdea):
    # The validator, not the schema, refuses a fourth extra, and records the reason.
    extras: list[build_ideas_schema.Extra]  # type: ignore[assignment]
    hazard_flags: list[HazardFlag] = Field(default_factory=list)


@dataclass(frozen=True)
class Inputs:
    parts_list: dict[str, Any]
    safety_report: dict[str, Any]
    user_inventory: dict[str, Any]
    round: int


# The inputs of the call in progress. The answer is validated inside llm.run, so run() sets this around that
# call. seed_fixture and the replay of a recorded answer without it run no rule that needs the inputs.
_INPUTS: ContextVar[Inputs | None] = ContextVar("ideator_inputs", default=None)


class Ideator(BaseModel):
    proposals: list[Proposal] = Field(min_length=1)

    @model_validator(mode="after")
    def follow_the_rules(self) -> Self:
        given = _INPUTS.get()
        if given is not None:
            found = answer_problems(dump(self.proposals), given)
            if found:
                raise ValueError("; ".join(found))
        return self


# The output model that the status document and the demo request use to compute this stage's fixture key.
OUTPUT = Ideator


def dump(proposals: list[Proposal]) -> list[dict[str, Any]]:
    return [proposal.model_dump(mode="json", by_alias=True, exclude_unset=True) for proposal in proposals]


def answer_problems(proposals: list[dict[str, Any]], given: Inputs) -> list[str]:
    payload = validator.validate(
        proposals, given.parts_list, given.safety_report, given.user_inventory, round=given.round
    )
    return validator.answer_problems(proposals, payload, first_round=given.round == 1)


def _demo_proposals() -> dict[str, Any]:
    path = settings.DATA_ROOT / "fixtures" / "demo" / "ideator_round1_proposals.json"
    return json.loads(path.read_text(encoding="utf-8"))


def demo_round() -> int:
    """The round of the demo's recorded proposals: 2, as the example chain is the full demo's second."""
    return _demo_proposals()["round"]


def demo_answer() -> dict[str, Any]:
    """The answer `seed_fixture ideator` stores: the demo file's hand-written proposals."""
    return {"proposals": _demo_proposals()["proposals"]}


def round_of(job: Job) -> int:
    """A replay job takes the demo's round; any other job's is one more than its latest build_ideas, or 1."""
    if job.replay:
        return demo_round()
    latest = job.latest(Kind.BUILD_IDEAS)
    return latest.payload["round"] + 1 if latest else 1


def _given(inputs: dict[str, Any], round_: int) -> Inputs:
    return Inputs(
        parts_list=inputs[Kind.PARTS_LIST],
        safety_report=inputs[Kind.SAFETY_REPORT],
        user_inventory=inputs[Kind.USER_INVENTORY],
        round=round_,
    )


def _blocks(given: Inputs) -> list[Block]:
    known = validator.world(given.parts_list, given.safety_report, given.user_inventory)
    artifacts = {
        "parts_list": given.parts_list,
        "safety_report": given.safety_report,
        "user_inventory": given.user_inventory,
    }
    return request.blocks(artifacts, known)


def prompt_inputs(job: Job, inputs: dict[str, Any]) -> list[Block]:
    """The user turn of the Ideator's request. The round is not in it: the same request, the same fixture."""
    return _blocks(_given(inputs, 0))


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    given = _given(inputs, round_of(job))
    token = _INPUTS.set(given)
    try:
        answer = llm.run(STAGE, _blocks(given), Ideator, replay=job.replay)
    finally:
        _INPUTS.reset(token)
    payload = validator.validate(
        dump(answer.proposals),
        given.parts_list,
        given.safety_report,
        given.user_inventory,
        round=given.round,
    )
    validate_schema(Kind.BUILD_IDEAS, payload)
    return {Kind.BUILD_IDEAS: payload}
