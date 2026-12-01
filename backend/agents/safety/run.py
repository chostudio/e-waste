"""The safety stage: a PartsList in, a SafetyReport out, and a DisposalHandoff with it when the job is blocked
(safety-gate spec input, requirements 1, 4, 5, 6 and 7).

run(job, inputs) reads the hazards of the category template that the PartsList names in its source of kind
"template", runs the rule table (rules.py) and, for a blocked report, writes the disposal card (handoff.py)
with the job's ZIP code. The orchestrator moves the job to `blocked` when the card is among the outputs.

No model is called. The spec's short model pass over the parts the rules missed (requirements 2 and 3) is not
built, so every finding has `origin: "rule"`.
"""

import json
from pathlib import Path
from typing import Any

from django.conf import settings

from jobs.models import Job, Kind
from jobs.validation import validate

from . import handoff, rules


class TemplateError(RuntimeError):
    """The PartsList names a category template that cannot be read."""


def _template(ref: str | None) -> dict[str, Any]:
    """The category template at `ref`, a path from the repository root, which must lie in
    templates/categories/."""
    root = Path(settings.DATA_ROOT).resolve()
    path = (root / ref).resolve() if ref else root
    if not path.is_relative_to(root / "templates" / "categories") or not path.is_file():
        raise TemplateError(f"the PartsList's template source {ref!r} is not a file in templates/categories/")
    return json.loads(path.read_text(encoding="utf-8"))


def template_hazards(parts_list: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The hazards of the template the PartsList records, or None after "none of these".

    A template source that cannot be read stops the stage: going on without its hazards would pass a device
    that the template calls dangerous.
    """
    refs = [source.get("ref") for source in parts_list["sources"] if source["kind"] == "template"]
    if not refs:
        return None
    return [hazard for ref in refs for hazard in _template(ref)["hazards"]]


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    parts_list = inputs[Kind.PARTS_LIST]
    report = rules.evaluate(parts_list, template_hazards(parts_list))
    outputs: dict[str, Any] = {Kind.SAFETY_REPORT: report}
    if report["job_outcome"] == "blocked":
        card = handoff.card(report["findings"], parts_list, job.zip)
        validate(Kind.DISPOSAL_HANDOFF, card)
        report["disposal"] = card
        outputs[Kind.DISPOSAL_HANDOFF] = card
    validate(Kind.SAFETY_REPORT, report)
    return outputs
