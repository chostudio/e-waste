"""Variant rules: the parts of a category template that one device does not have (teardown requirement 11).

Some template parts carry a note with a "Variant rule" in it. The note says which parts a device drops and
what evidence decides it: the VerifiedProduct's category, model name and specs, never a photo. `RULES` holds
one function for each template that has such notes; each returns the ids to drop, or an empty set when the
evidence supports no rule or two that disagree. `apply` removes them, and every access_path entry, fastener
and hazard that names one. The notes are the source of the rules; test_variants.py fails when a note and
`RULES` disagree.

Two rules keep the rules safe. A part that carries a battery hazard is never dropped on a guess, so the mouse
rule reads the specs, and drops nothing when the model line names another power source, or when the specs name
a lithium cell. When the name and the specs disagree, no rule drops anything. The drive rule reads the
category and model line before the specs, and skips a mention that a negator precedes ("not a hybrid",
"faster than any HDD").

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


# A word that turns the next few words of its clause into a denial or a comparison: "not a hybrid", "faster
# than any HDD", "non-rechargeable", "no platters".
_NEGATOR = re.compile(r"\b(not|no|never|without|than|unlike|except|instead of)\b|\bnon-?$")


def _says(pattern: str, text: str) -> bool:
    """True when some line of `text` has a match of `pattern` that no negator precedes in its clause.

    shortcut: the clause is cut at punctuation and only its last four words are read; a denial that is worded
    some other way ("lacks", "replaces") still counts as a mention. Upgrade when a real spec shows one.
    """
    for line in text.splitlines():
        for found in re.finditer(pattern, line):
            clause = re.split(r"[,;:.()]", line[: found.start()])[-1]
            if not _NEGATOR.search(" ".join(clause.split()[-4:])):
                return True
    return False


def _kind(text: str) -> str | None:
    """ "hard" or "ssd" when the lines of `text` say so, else None. A spindle speed or a hard drive word beats
    SSD, and the plain phrase "hard drive" comes last."""
    if _says(r"\d\s*rpm\b|\brpm\b|\b(hdd|sshd|hybrid|platters?)\b", text):
        return "hard"
    if _says(r"\bssd\b|\bsolid[- ]state\b|\bnand\b", text):
        return "ssd"
    if _says(r"\bhard (drive|disk)\b", text):
        return "hard"
    return None


def _drive(text: str, specs: Mapping[str, str]) -> set[str]:
    # The category and model line outranks the specs: a "2.5in SATA hard drive" with "SSD cache" in its specs
    # is a hard drive. The specs decide only when that line says neither.
    category_and_model, _, spec_lines = text.partition("\n")
    kind = _kind(category_and_model) or _kind(spec_lines)
    if _kind(category_and_model) == "ssd" and _kind(spec_lines) == "hard":
        return set()  # an SSD whose specs give a spindle speed: the two disagree, so drop nothing
    return {"hard": SSD_ONLY, "ssd": HARD_DRIVE_ONLY}.get(kind or "", set())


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


# A lithium cell in the specs: bare "lithium", a chemistry, or the lithium cell sizes (as in safety/rules.py).
_LITHIUM = r"\blithium\b|\bli[- ]?(ion|po|poly)\b|\blipo\b|\b(14500|18650)\b"


def _power_kinds(text: str) -> list[str]:
    # An AA that a digit, or a hyphen and a word with a digit, follows is a name ("AA-100"); "AA-size" is not.
    kinds = {
        "batteries": _says(r"\baaa?\b(?!\d|-\w*\d)", text),
        "coin_cell": _says(r"\bcr\d{4}\b|\bcoin[- ]cell\b|\bbutton[- ]cell\b", text),
        "rechargeable_cell": _says(r"\brechargeable\b|\bbuilt-in battery\b|\busb charging\b", text),
    }
    return [kind for kind, present in kinds.items() if present]


def _mouse(text: str, specs: Mapping[str, str]) -> set[str]:
    # The specs decide, but a model line that names another power source disagrees with them, and then nothing
    # is dropped: a wrong drop of a cell would hide its warning (the model name "AA-100" names no source).
    name, _, spec_lines = text.partition("\n")
    if _says(_LITHIUM, spec_lines):
        return set()  # rechargeable_cell is the only lithium_cell part: keep every cell
    named = _power_kinds(spec_lines)
    if len(named) != 1 or _power_kinds(name) not in ([], named):
        return set()
    return MOUSE_POWER - set(named)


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
    return "\n".join(" ".join(line.split()) for line in lines).lower(), specs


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
