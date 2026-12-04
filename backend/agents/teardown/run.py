"""The Teardown stage: a confirmed product in, one PartsList out (teardown spec input).

run(job, inputs) finds the iFixit guides that cover the product (source priorities 1 and 2), reads the job's
settled category template (priority 5), and asks the model once through llm.run with replay=job.replay. The
answer is checked twice (contracts.md): by the generated Pydantic model, which Teardown extends with the rules
of rules.py, and then, after rules.settle, against the JSON Schema.

The iFixit client reads its records in fixtures/tools/ in replay mode and makes no call. Its live side is not
built, so a job that is not a replay job fails here with LiveIfixitNotBuilt.
"""

import json
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Self

from django.conf import settings
from pydantic import model_validator

from agents import llm
from agents.llm.blocks import Block
from agents.tools import ifixit
from agents.tools.template_match import load_templates, match_template
from contracts.parts_list_schema import PartsList
from jobs.models import Job, Kind
from jobs.validation import validate, without_forbidden_nulls

from . import request, rules

STAGE = "teardown"
# Job.template_category after the user picked "none of these" at the product-confirm pause.
NO_TEMPLATE = "none"

# What the request gave the model, for the rules that check an answer against it. run() sets it around
# llm.run, so a live answer that breaks one of them gets the repair retry too. Where it is unset, as when
# seed_fixture checks the example, only the rules that need no request run.
_found: ContextVar[rules.Found | None] = ContextVar("teardown_found", default=None)


# The generated PartsList plus the Teardown's rules. No docstring: Pydantic would put it in the output schema,
# which goes to the model and into the fixture key.
class Teardown(PartsList):
    @model_validator(mode="after")
    def follow_the_rules(self) -> Self:
        found = rules.problems(self.model_dump(mode="json", by_alias=True), _found.get())
        if found:
            raise ValueError("; ".join(found))
        return self


# The output model that seed_fixture and the status document use to compute this stage's fixture key.
OUTPUT = Teardown


def templates_dir() -> Path:
    return Path(settings.DATA_ROOT) / "templates" / "categories"


def template_category(job: Job, verified: dict[str, Any]) -> str:
    """The category template settled for the job, or "none" (teardown requirement 9).

    The product-confirm pause settles it before the Teardown runs, so a running job always has one. The one
    Job without it is the unsaved one that jobs/demo.py builds to compute the demo's request for seed_fixture
    and the status document. For it this returns what the matcher gives for the confirmed product's category,
    which for the demo drive is the template its confirm pause settles.
    """
    if job.template_category:
        return job.template_category
    product = verified.get("product")
    matched = match_template(product["category"], load_templates(templates_dir())) if product else None
    return (matched and matched.template_category) or NO_TEMPLATE


def find(job: Job, verified: dict[str, Any]) -> rules.Found:
    """The guides and the template that the request carries."""
    product = verified.get("product")
    guides: dict[int, dict[str, Any]] = {}
    level = "none"
    if product is not None:
        brand, model, category = product["brand"], product["model"], product["category"]
        search = ifixit.find_guides(brand, model, category, replay=job.replay)
        level = search["match"]
        guides = {guideid: ifixit.guide(guideid, replay=job.replay) for guideid in search["guideids"]}
    name = template_category(job, verified)
    template = None
    if name != NO_TEMPLATE:
        template = json.loads((templates_dir() / f"{name}.json").read_text(encoding="utf-8"))
    return rules.Found(guides=guides, match=level, template=template, product=product)


def prompt_inputs(job: Job, inputs: dict[str, Any]) -> list[Block]:
    """The user turn of the Teardown's request."""
    verified = inputs[Kind.VERIFIED_PRODUCT]
    return request.blocks(verified, find(job, verified))


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    verified = inputs[Kind.VERIFIED_PRODUCT]
    found = find(job, verified)
    token = _found.set(found)
    try:
        answer = llm.run(STAGE, request.blocks(verified, found), Teardown, replay=job.replay)
    finally:
        _found.reset(token)
    payload = rules.settle(answer.model_dump(mode="json", by_alias=True, exclude_unset=True), found)
    payload = without_forbidden_nulls(Kind.PARTS_LIST, payload)
    validate(Kind.PARTS_LIST, payload)
    return {Kind.PARTS_LIST: payload}
