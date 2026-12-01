"""The Modeler stage: VerifiedProduct, PartsList, StepGraph and a dimension table in, one ScenePlan out.

docs/kiro-inputs/modeler.md, requirements 1, 2 and 3; requirement 5, the pre-baked demo scene, is the bpy
worker's bake in fixtures/demo/model/. run(job, inputs) asks the model through llm.run with
replay=job.replay, so the demo job replays its fixture whatever LLM_PROVIDER says. The answer is checked twice
(contracts.md): by the generated ScenePlan model, which Plan extends with the rules of rules.py, and then,
after rules.tidy, against the JSON Schema.

The dimension table is the one that the category template's dimensions_ref names. The template is the
`kind: "template"` source of the PartsList, and both paths are relative to settings.DATA_ROOT; the file name
is never guessed from the category (.kiro/steering/blender.md, "Parametric first").
"""

import json
import logging
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Self

from django.conf import settings
from pydantic import model_validator

from agents import llm
from agents.llm.blocks import Block
from contracts.scene_plan_schema import ScenePlan
from jobs.models import Job, Kind
from jobs.validation import validate

from . import request, rules

STAGE = "modeler"

logger = logging.getLogger(__name__)


class TemplateError(RuntimeError):
    """The PartsList points at a category template or dimension table that is not in templates/."""


# The inputs of the call in progress. Most rules compare the answer with them, and the answer is validated
# inside llm.run, so run() sets this around that call. seed_fixture validates the example without it, and then
# only the rules that read the plan alone run.
_INPUTS: ContextVar[rules.Inputs | None] = ContextVar("modeler_inputs", default=None)


# The generated ScenePlan plus the Modeler's rules, so a live answer that breaks one gets the repair retry
# (llm-replay requirement 2) and a replayed one fails the stage. No docstring: Pydantic would put it in the
# output schema, which goes to the model and into the fixture key.
class Plan(ScenePlan):
    @model_validator(mode="after")
    def follow_the_rules(self) -> Self:
        found = rules.problems(self.model_dump(mode="json", by_alias=True, exclude_unset=True), _INPUTS.get())
        if found:
            raise ValueError("; ".join(found))
        return self


# The output model that seed_fixture and the status document use to compute this stage's fixture key.
OUTPUT = Plan


def _read(ref: str, folder: str) -> dict[str, Any]:
    """A JSON file named by its path from the repository root, which must lie in templates/<folder>/."""
    root = Path(settings.DATA_ROOT).resolve()
    path = (root / ref).resolve()
    if not path.is_relative_to(root / "templates" / folder) or not path.is_file():
        raise TemplateError(f"{ref!r} is not a file in templates/{folder}/")
    return json.loads(path.read_text(encoding="utf-8"))


def dimension_table(parts_list: dict[str, Any]) -> tuple[str | None, dict[str, Any] | None]:
    """(dimensions_ref, the table) of the category template that the PartsList records, or (None, None)."""
    template = next((source for source in parts_list["sources"] if source["kind"] == "template"), None)
    if template is None or not template.get("ref"):
        return None, None
    ref = _read(template["ref"], "categories").get("dimensions_ref")
    if not ref:
        return None, None
    return ref, _read(ref, "dimensions")


def _inputs(inputs: dict[str, Any]) -> rules.Inputs:
    ref, table = dimension_table(inputs[Kind.PARTS_LIST])
    return rules.Inputs(
        verified_product=inputs[Kind.VERIFIED_PRODUCT],
        parts_list=inputs[Kind.PARTS_LIST],
        step_graph=inputs[Kind.STEP_GRAPH],
        dimensions=table,
        dimensions_ref=ref,
    )


def prompt_inputs(job: Job, inputs: dict[str, Any]) -> list[Block]:
    """The user turn of the Modeler's request."""
    return request.blocks(_inputs(inputs))


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    checked = _inputs(inputs)
    if rules.envelope(checked.verified_product, checked.dimensions) is None:
        # Requirement 2: with no envelope the parts are sized from the table or by inference, and noted.
        logger.warning("job %s: no envelope applies; the scene plan's device parts are not bounded", job.pk)
    token = _INPUTS.set(checked)
    try:
        answer = llm.run(STAGE, request.blocks(checked), Plan, replay=job.replay)
    finally:
        _INPUTS.reset(token)
    payload = rules.tidy(answer.model_dump(mode="json", by_alias=True, exclude_unset=True))
    validate(Kind.SCENE_PLAN, payload)
    return {Kind.SCENE_PLAN: payload}
