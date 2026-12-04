"""What the Ideator sends the model: its three input artifacts and the lists code worked out (ideator 1.1).

Each artifact goes as JSON with sorted keys and whole floats written as integers, so the request, and with it
the fixture key, is the same whether a payload came from an example file or from the database. Pure: no
Django,
nothing from the model layer beyond the block types.
"""

import json
from collections.abc import Mapping
from typing import Any

from agents.llm.blocks import Block, Text

from .validator import World

ARTIFACTS = (
    ("PartsList", "parts_list"),
    ("SafetyReport", "safety_report"),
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


def _names(ids: frozenset[str]) -> str:
    return ", ".join(sorted(ids)) or "none"


def worked_out(known: World) -> str:
    """The lists code derived, so the model does not have to read the ids out of the artifacts."""
    lines = [
        "Worked out by code from the artifacts above:",
        "- Part ids an idea may list in parts_used: " + _names(known.part_ids),
        "- Inventory ids an idea may list in parts_used: " + _names(known.inventory_ids),
        "- Forbidden ids, never in parts_used: " + _names(known.forbidden),
        "- Parts of a high-voltage kind, never in a build: " + _names(known.high_voltage_parts),
        "- Parts that are a cell from the device, never a power source: " + _names(known.salvaged_cell_parts),
        "- Tools the user has: " + _names(known.owned_tools),
    ]
    return "\n".join(lines)


def blocks(artifacts: Mapping[str, Any], known: World) -> list[Block]:
    """The user turn: one text block per input artifact, then the lists code worked out."""
    content: list[Block] = [Text(f"{heading}:\n{as_json(artifacts[field])}") for heading, field in ARTIFACTS]
    content.append(Text(worked_out(known)))
    return content
