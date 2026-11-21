"""What the Modeler sends the model: what it reads, cut to what placing parts needs, and what code worked out.

The model gets the product (with its dimensions), the PartsList's parts, the StepGraph's steps without their
instructions and warnings, the dimension table, and the list of parts the plan must hold (modeler 1, 2). So a
reworded instruction in the Manual leaves this request, and its fixture key, as it was.

Every payload goes as JSON with sorted keys, and a float with a whole value goes as an integer: the StepGraph
arrives through the Manual's output model, which turns a vector [0, 0, 100] into [0.0, 0.0, 100.0], and the
request must be the same as the one built from the example files. Pure: no Django.
"""

import json
from typing import Any

from agents.llm.blocks import Block, Text

from .rules import Inputs, envelope, needs

PART_FIELDS = ("id", "name", "qty", "access_path", "notes")
STEP_FIELDS = ("id", "phase", "title", "parts", "tool", "anim", "camera")
NO_TABLE = "Dimension table: none. The PartsList records no category template, or the template names none."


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


def _only(payload: Any, fields: tuple[str, ...]) -> dict[str, Any]:
    return {field: payload[field] for field in fields if field in payload}


def _names(ids: tuple[str, ...]) -> str:
    return ", ".join(ids) if ids else "none"


def envelope_text(inputs: Inputs) -> str:
    size = envelope(inputs.verified_product, inputs.dimensions)
    if size is None:
        return (
            "- No envelope applies: the product has no dimensions_mm and there is no dimension table with an "
            "envelope. Size the parts from the table or from what you know of the device."
        )
    own = (inputs.verified_product.get("product") or {}).get("dimensions_mm")
    where = "VerifiedProduct.product.dimensions_mm" if own else f"the envelope of {inputs.dimensions_ref}"
    w, h, d = (plain(float(value)) for value in size)
    return f"- The envelope is {w} x {h} x {d} mm (w x h x d), from {where}."


def needs_text(inputs: Inputs) -> str:
    need = needs(inputs.parts_list, inputs.step_graph)
    lines = [
        "What the plan holds, worked out by code from the inputs above:",
        "- One part for each PartsList part the steps use, with its PartsList id: " + _names(need.device),
        "- One part for each inventory item the steps animate, on the bench: " + _names(need.inventory),
        "- One cached_asset part for each tool the tool table maps, with its asset_ref as its id: "
        + _names(need.tools),
        "- PartsList parts that no step uses, which you may add as static context parts: "
        + _names(need.context),
        envelope_text(inputs),
    ]
    return "\n".join(lines)


def blocks(inputs: Inputs) -> list[Block]:
    """The user turn: the product, the parts, the steps, the dimension table, then what the plan holds."""
    product = inputs.verified_product.get("product") or {}
    parts = [_only(part, PART_FIELDS) for part in inputs.parts_list["parts"]]
    steps = [_only(step, STEP_FIELDS) for step in inputs.step_graph["steps"]]
    content: list[Block] = [
        Text("VerifiedProduct.product:\n" + as_json(product)),
        Text("PartsList.parts:\n" + as_json(parts)),
        Text("StepGraph.steps, without their instructions and warnings:\n" + as_json(steps)),
    ]
    if inputs.dimensions is None:
        content.append(Text(NO_TABLE))
    else:
        content.append(Text(f"Dimension table {inputs.dimensions_ref}:\n" + as_json(inputs.dimensions)))
    content.append(Text(needs_text(inputs)))
    return content
