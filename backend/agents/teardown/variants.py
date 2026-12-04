"""Variant rules: the parts of a category template that one device does not have (teardown requirement 11).

Some template parts carry a note that starts with "Variant rule". The note says which parts a device drops and
what evidence decides it: the VerifiedProduct's category, model name and specs, never a photo. `RULES` holds
one function for each template that has such notes; each returns the ids to drop, or an empty set when the
evidence supports no rule or two that disagree. `apply` removes them, and every access_path entry, fastener
and hazard that names one. The notes are the source of the rules; test_variants.py fails when a note and
`RULES` disagree.

shortcut: a rule is written in code for each template, so a new variant rule needs an entry here; upgrade to a
structured field in category_template.schema.json when a fourth template needs one.
"""

import copy
import re
from collections.abc import Callable, Mapping
from typing import Any

Rule = Callable[[str, Mapping[str, str]], set[str]]

# drive_25: the parts only a hard drive has, and the parts only an SSD has.
HARD_DRIVE_ONLY = {
    "pcb",
    "lid",
    "head_dock",
    "vcm_top_plate",
    "head_flex_block",
    "head_arm",
    "platter_clamp",
    "platter_1",
    "vcm_magnet_bottom",
    "spindle_motor",
    "base",
}
SSD_ONLY = {"ssd_case_top", "ssd_board", "ssd_case_bottom"}
MOUSE_POWER = {"batteries", "coin_cell", "rechargeable_cell"}


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None


def _drive(text: str, specs: Mapping[str, str]) -> set[str]:
    if _has(r"\d\s*rpm\b|\brpm\b|\b(hdd|sshd|hybrid|platters?)\b", text):
        return SSD_ONLY
    if _has(r"\bssd\b|\bsolid[- ]state\b|\bnand\b", text):
        return HARD_DRIVE_ONLY
    if _has(r"\bhard (drive|disk)\b", text):
        return SSD_ONLY
    return set()


def _dc_adapter(specs: Mapping[str, str]) -> bool:
    return any("power" in key.lower() and _has(r"\bdc\b", value.lower()) for key, value in specs.items())


def _router_battery(text: str, specs: Mapping[str, str]) -> set[str]:
    mentions = (
        r"battery|\bmah\b|\bphone\b|\bvoice\b|\btelephone\b"
        r"|\b(portable|pocket|travel|mobile)\b|\b(4g|5g|lte)\b"
    )
    return {"backup_battery"} if _dc_adapter(specs) and not _has(mentions, text) else set()


def _router_antennas(text: str, specs: Mapping[str, str]) -> set[str]:
    fixed = r"\binternal\b|\bfixed\b|\bnon[- ]?detachable\b"
    lines = text.splitlines()  # one line each for category and model, and for every spec
    return (
        {"antennas"} if any(_has(r"\bantennas?\b", line) and _has(fixed, line) for line in lines) else set()
    )


def _mouse(text: str, specs: Mapping[str, str]) -> set[str]:
    kinds = {
        "batteries": _has(r"\baaa?\b", text),
        "coin_cell": _has(r"\bcr\d{4}\b|\bcoin[- ]cell\b|\bbutton[- ]cell\b", text),
        "rechargeable_cell": _has(r"\brechargeable\b|\bbuilt-in battery\b|\busb charging\b", text),
    }
    named = [kind for kind, present in kinds.items() if present]
    return MOUSE_POWER - set(named) if len(named) == 1 else set()


def _router(text: str, specs: Mapping[str, str]) -> set[str]:
    return _router_battery(text, specs) | _router_antennas(text, specs)


# Template category -> the rule that names the parts to drop, and every part it can ever name.
RULES: dict[str, Rule] = {"drive_25": _drive, "wifi_router": _router, "wireless_mouse": _mouse}
DROPPABLE: dict[str, set[str]] = {
    "drive_25": HARD_DRIVE_ONLY | SSD_ONLY,
    "wifi_router": {"backup_battery", "antennas"},
    "wireless_mouse": MOUSE_POWER,
}


def evidence(product: Mapping[str, Any]) -> tuple[str, Mapping[str, str]]:
    """The lower-cased text of the product's category and model on one line and each spec on its own, and the
    specs."""
    specs = product.get("specs") or {}
    lines = [f"{product['category']} {product['model']}", *(f"{key} {value}" for key, value in specs.items())]
    return "\n".join(lines).lower(), specs


def dropped(template: Mapping[str, Any] | None, product: Mapping[str, Any] | None) -> set[str]:
    """The ids of the template's parts that the product's evidence drops."""
    if template is None or product is None or template["category"] not in RULES:
        return set()
    text, specs = evidence(product)
    return RULES[template["category"]](text, specs)


def apply(parts_list: Mapping[str, Any], gone: set[str]) -> dict[str, Any]:
    """A copy of `parts_list` without the parts in `gone`, and without what names them (requirement 11.2)."""
    result = copy.deepcopy(dict(parts_list))
    if not gone:
        return result
    result["parts"] = [part for part in result["parts"] if part["id"] not in gone]
    for part in result["parts"]:
        part["access_path"] = [before for before in part["access_path"] if before not in gone]
    result["fasteners"] = [entry for entry in result["fasteners"] if entry["for"] not in gone]
    result["hazards"] = [entry for entry in result["hazards"] if entry["part"] not in gone]
    return result
