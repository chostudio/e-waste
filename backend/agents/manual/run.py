"""The Manual stage: PartsList, ChosenBuild, SafetyReport and UserInventory in, one StepGraph out.

docs/kiro-inputs/manual.md, requirements 1 to 6. run(job, inputs) asks the model through llm.run with
replay=job.replay, so the demo job replays its fixture whatever LLM_PROVIDER says. The answer is checked twice
(contracts.md): by the generated StepGraph model, which Manual extends with the rules of rules.py, and then,
after rules.tidy, against the JSON Schema.
"""

from contextvars import ContextVar
from typing import Any, Self

from pydantic import model_validator

from agents import llm
from agents.llm.blocks import Block
from contracts.step_graph_schema import StepGraph
from jobs.models import Job, Kind
from jobs.validation import validate

from . import request, rules

STAGE = "manual"

# The inputs of the call in progress. Most rules compare the answer with them, and the answer is validated
# inside llm.run, so run() sets this around that call. seed_fixture validates the example without it, and then
# only the rules that read the StepGraph alone run.
_INPUTS: ContextVar[rules.Inputs | None] = ContextVar("manual_inputs", default=None)


# The generated StepGraph plus the Manual's rules, so a live answer that breaks one gets the repair retry
# (llm-replay requirement 2) and a replayed one fails the stage. No docstring: Pydantic would put it in the
# output schema, which goes to the model and into the fixture key.
class Manual(StepGraph):
    @model_validator(mode="after")
    def follow_the_rules(self) -> Self:
        step_graph = self.model_dump(mode="json", by_alias=True, exclude_unset=True)
        found = rules.problems(step_graph, _INPUTS.get())
        # Requirement 7 and invariant 5 of contracts.md are checked here, once checks.py exists (it is
        # built separately, in Kiro): when the inputs are set, add the problems of
        # checks.check_step_graph(step_graph, inputs.parts_list, inputs.safety_report) to `found`. A live
        # answer with its teardown out of order then gets the one repair retry ("the Manual reruns once
        # with the error"), and a replayed one fails the job with the problems in its error.
        if found:
            raise ValueError("; ".join(found))
        return self


# The output model that seed_fixture and the status document use to compute this stage's fixture key.
OUTPUT = Manual


def _inputs(inputs: dict[str, Any]) -> rules.Inputs:
    return rules.Inputs(
        parts_list=inputs[Kind.PARTS_LIST],
        chosen_build=inputs[Kind.CHOSEN_BUILD],
        safety_report=inputs[Kind.SAFETY_REPORT],
        user_inventory=inputs[Kind.USER_INVENTORY],
    )


def prompt_inputs(job: Job, inputs: dict[str, Any]) -> list[Block]:
    """The user turn of the Manual's request: the four artifacts it reads and the salvage plan."""
    return request.blocks(_inputs(inputs))


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    checked = _inputs(inputs)
    token = _INPUTS.set(checked)
    try:
        answer = llm.run(STAGE, request.blocks(checked), Manual, replay=job.replay)
    finally:
        _INPUTS.reset(token)
    payload = rules.tidy(answer.model_dump(mode="json", by_alias=True, exclude_unset=True))
    validate(Kind.STEP_GRAPH, payload)
    return {Kind.STEP_GRAPH: payload}
