"""What the Teardown sends the model: the confirmed product, the iFixit guides found for it, and the settled
category template (teardown spec input, requirements 3, 4 and 9).

Each guide goes under a source id S1, S2, ... in the order the search ranked it, and the template under T1.
A guide appears as our own lines naming its references and what code parsed from it: its tools list and the
lines that carry a caution icon, which are hazard candidates (requirement 3). A record with a revision id also
gets a Guide block, which carries the guide's text in a live call and is keyed by (guideid, revisionid)
(requirement 4). A seeded record names no revision and has no text, so it gets none.

This module is pure: no Django, nothing from the model layer beyond the block types.
"""

import json
from collections.abc import Mapping
from typing import Any

from agents.llm.blocks import Block, Guide, Text

from .rules import Found, template_ref

TEMPLATE_ID = "T1"
# The template fields the model needs. The aliases served the match, and the photo request comes later.
TEMPLATE_FIELDS = ("category", "label", "parts", "fasteners_typical", "tools_typical", "hazards")
FOUND_FOR = {"exact": "the exact model", "family": "the product family", "category": "the product's category"}
NO_GUIDE = "No iFixit guide was found for the exact model, its product family or its category."
NO_TEMPLATE = "The user picked none of the category templates, so there is no template source."


def guide_sources(found: Found) -> dict[str, int]:
    """The source id of each guide: S1, S2, ... in the order the search ranked them."""
    return {f"S{number}": guideid for number, guideid in enumerate(found.guides, start=1)}


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False)


def _product(verified: Mapping[str, Any]) -> Text:
    product = verified.get("product")
    if product is None:
        hint = f" Hint: {verified['hint']}" if verified.get("hint") else ""
        return Text(f"The Researcher confirmed no product (verdict: {verified['verdict']}).{hint}")
    return Text("The confirmed product, from the Researcher:\n" + _json(product))


def _cautions(steps: list[Mapping[str, Any]] | None) -> str:
    if steps is None or any("lines" not in step for step in steps):
        return "Lines with a caution icon: not recorded."
    found = [
        f"step {number} line {line['lineid']}"
        for number, step in enumerate(steps, start=1)
        for line in step["lines"]
        if line["caution"]
    ]
    if not found:
        return "Lines with a caution icon: none."
    return "Lines with a caution icon, each a hazard candidate: " + "; ".join(found) + "."


def _tools(tools: list[str] | None) -> str:
    if tools is None:
        return "Tools list: not recorded."
    return f"Tools list: {'; '.join(tools)}." if tools else "Tools list: empty."


def _guide(source_id: str, record: Mapping[str, Any], match: str) -> Text:
    steps = record.get("steps")
    lines = [
        f"Source {source_id}: iFixit guide {record['guideid']}, found for {FOUND_FOR[match]}.",
        f"URL: {record['url']}",
        f"Authors: {', '.join(record['authors'])}. License: {record['license']}.",
        f"Revision: {record['revisionid']}." if "revisionid" in record else "Revision: not recorded.",
        f"Steps: {len(steps)}." if steps is not None else "Steps: not recorded.",
        _tools(record.get("tools")),
        _cautions(steps),
    ]
    return Text("\n".join(lines))


def _template(found: Found) -> Text:
    if found.template is None:
        return Text(NO_TEMPLATE)
    ref = template_ref(found.template["category"])
    body = {name: found.template[name] for name in TEMPLATE_FIELDS if name in found.template}
    heading = f"Category template {TEMPLATE_ID}, {ref}, settled at the product-confirm pause"
    return Text(f"{heading}. It is our own wording:\n{_json(body)}")


def blocks(verified: Mapping[str, Any], found: Found, texts: Mapping[int, str] | None = None) -> list[Block]:
    """The user turn: the product, each guide, then the template. `texts` holds each guide's text by guide
    id; only the live iFixit client, which is not built yet, has any."""
    content: list[Block] = [_product(verified)]
    if not found.guides:
        content.append(Text(NO_GUIDE))
    for source_id, guideid in guide_sources(found).items():
        record = found.guides[guideid]
        content.append(_guide(source_id, record, found.match))
        if "revisionid" in record:
            content.append(Guide(guideid, record["revisionid"], (texts or {}).get(guideid, "")))
    content.append(_template(found))
    return content
