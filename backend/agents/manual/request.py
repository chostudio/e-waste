"""What the Manual sends the model: its four input artifacts and the salvage plan code worked out (manual 1).

Each artifact goes as JSON with sorted keys, and a float with a whole value goes as an integer. So the
request, and with it the fixture key, stays the same whether a payload was read from an example file or from
the database, which may store 100 as 100.0 or reorder keys. Pure: no Django, nothing from the model layer
beyond the block types.
"""

import json
from typing import Any

from agents.llm.blocks import Block, Text

from .rules import Inputs, SalvagePlan, salvage_plan

ARTIFACTS = (
    ("PartsList", "parts_list"),
    ("SafetyReport", "safety_report"),
    ("ChosenBuild", "chosen_build"),
    ("UserInventory", "user_inventory"),
)


def plain(value: Any) -> Any:
    """`value` with every float that holds a whole number turned into an int."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [plain(item) for item in value]
    return value


def as_json(value: Any) -> str:
    return json.dumps(plain(value), indent=2, sort_keys=True, ensure_ascii=False)


def _names(ids: tuple[str, ...]) -> str:
    return ", ".join(ids) if ids else "none"


def plan_text(plan: SalvagePlan) -> str:
    lines = [
        "Salvage plan, worked out by code from the artifacts above:",
        "- Parts the build uses. Free each one, or use it in place and list it in the build steps: "
        + _names(plan.build),
        "- Other parts to take out, because a cited source shows how: " + _names(plan.take_out),
        "- Parts that may come out only because they are on the access path of a part above: "
        + _names(plan.in_the_way),
        "- Parts that stay in the device: " + _names(plan.stay),
        "- Forbidden parts, never used in a build step: " + _names(plan.forbidden),
        "- block_part targets, never opened or moved: " + _names(plan.blocked),
        "- Parts behind a block_part target, left in place: " + _names(plan.behind_blocked),
    ]
    return "\n".join(lines)


def blocks(inputs: Inputs) -> list[Block]:
    """The user turn: one text block per input artifact, then the salvage plan."""
    content: list[Block] = [
        Text(f"{heading}:\n{as_json(getattr(inputs, field))}") for heading, field in ARTIFACTS
    ]
    plan = salvage_plan(inputs.parts_list, inputs.chosen_build, inputs.safety_report)
    content.append(Text(plan_text(plan)))
    return content
