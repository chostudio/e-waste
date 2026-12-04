"""The safety gate's rule table (safety-gate spec input, requirements 1, 5 and 6).

Pure: no Django and no model call. `evaluate` takes a PartsList and the hazards of its category template (or
none) and returns the SafetyReport without its disposal card.

ROWS is the table in .kiro/steering/safety-policy.md, one row per hazard class; a test compares the two. A
rule fires in three places, in this order:

1. a hazard the category template lists, for `device` or for a part this PartsList has. A template covers the
   variants of its category (a mouse with a coin cell or with a rechargeable cell), so a hazard of a part this
   device lacks gives no finding;
2. the free text of a PartsList hazard (`kind`);
3. a part's name.

One finding is kept per target and hazard class, the first that fired, so a template's own `required_step`
wins over the row's text. A lithium cell on a part whose basis is template or inference, with no
lithium chemistry in what the PartsList says of it, keeps its outcome (requirement 1.7) but says "Possible
... check" in its step and has rule_id `lithium_cell_unconfirmed`; it is never dropped. A cell that a hazard
kind or a part name calls swollen, punctured, leaking or hot is
`damaged_lithium`, which replaces `lithium_cell` on that target.

The patterns below are a short list of plain names. They err towards a finding: a word about damage beside a
battery blocks the job even in a sentence that denies it ("not swollen"), because a missed block is the worse
mistake. What they miss is the model pass's to catch (requirements 2 and 3), which is not built.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

Payload = dict[str, Any]

DEVICE = "device"
LITHIUM_CELL = "lithium_cell"
DAMAGED_LITHIUM = "damaged_lithium"
BLOCK_JOB = "block_job"
# The outcomes that keep a part out of every build (requirement 5).
FORBIDS = ("block_part", "warn_constrain")
# Outcomes from the most severe to the least (the table's order, and requirement 3's meaning of "lower").
SEVERITY = (BLOCK_JOB, "block_part", "warn_constrain", "warn", "note")


@dataclass(frozen=True)
class Row:
    outcome: str
    required_step: str


ROWS: dict[str, Row] = {
    "crt": Row(BLOCK_JOB, "Do not open. Hand off to Oregon E-Cycles or a certified recycler."),
    "microwave": Row(BLOCK_JOB, "Hand off the whole unit."),
    "refrigerant": Row(BLOCK_JOB, "Appliance recycler only."),
    "ionization_smoke_detector": Row(
        BLOCK_JOB, "Remove the battery. Household garbage or a community program."
    ),
    DAMAGED_LITHIUM: Row(
        BLOCK_JOB, "Stop charging. Isolate it. Contact the manufacturer. Never a collection box."
    ),
    "beryllium_oxide": Row("block_part", "Leave it intact. Never cut or grind."),
    "mains_psu_internal": Row("block_part", "Reuse only as a sealed unit."),
    LITHIUM_CELL: Row(
        "warn_constrain",
        "Plastic tools. Tape and bag it, and take it to hazardous-waste collection. It never powers a build.",
    ),
    "flash_capacitor": Row("warn_constrain", "Remove the battery. Do not touch the leads. No reuse."),
    "ccfl_mercury": Row(
        "warn_constrain", "Leave the lamps in place. If one breaks: air out the room, no vacuum."
    ),
    "toner": Row("warn_constrain", "Do not open it. No household vacuum."),
    "button_cell": Row("warn", "Remove and tape it. Keep it away from children."),
    "loose_magnets": Row("warn", "Keep away from children, and 15 cm (6 in) from medical implants."),
    "lead_solder": Row("note", "Wash hands. No food at the bench."),
    "data_bearing_media": Row(
        "note", "Wipe the data before teardown, or warn that the data remains on the platters or chips."
    ),
    "magnets_sharp_glass": Row("note", "Show the warning on the steps that touch the part."),
}


def _pattern(*alternatives: str) -> re.Pattern[str]:
    return re.compile("|".join(alternatives), re.IGNORECASE)


_BUTTON_CELL = _pattern(r"\b(button|coin)[- ](cell|battery)\b", r"\b(cr|lr|sr)\d{2,4}\b")
# Chemistry or cell sizes that are lithium whatever else the text says.
_LITHIUM = _pattern(
    r"\bli[- ]?(ion|po|poly)\b",
    r"\blithium[- ](ion|polymer|iron)\b",
    r"\blipo\b",
    r"\blifepo4?\b",
    r"\b(14500|18650|21700)\b",
)
# Words that mean a lithium cell unless the text is about a coin cell, which has its own row.
_LITHIUM_UNLESS_COIN = _pattern(
    r"\blithium\b", r"\brechargeable (battery|cell|pack)\b", r"\b(battery|cell) pack\b"
)

_ENDS_THE_CLAUSE = r"\b(?=\s*([,(]|$))"

# What a part name or a hazard kind says, by hazard class and in the table's order. Lithium is decided by
# _names_lithium and damage by says_damaged.
_NAMED: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("crt", _pattern(r"\bcrts?\b", r"\bcathode[- ]ray\b", r"\bpicture tube\b")),
    ("microwave", _pattern(r"\bmagnetron\b", r"\bmicrowave (oven|transformer|capacitor)\b")),
    (
        "refrigerant",
        _pattern(r"\brefrigerant\b", r"\brefrigeration\b", r"\bfreon\b", r"\br-?(134a|410a|600a)\b"),
    ),
    (
        "ionization_smoke_detector",
        _pattern(
            r"\bioni[sz]ation\b",
            r"\bamericium\b",
            r"\bam-241\b",
            # A smoke detector of unknown type counts as an ionization one.
            r"^(?!.*\b(photoelectric|optical)\b).*\bsmoke (detector|alarm)\b",
        ),
    ),
    (
        "beryllium_oxide",
        _pattern(r"\bberyllium\b", r"\bbeo\b", r"\brf (power )?transistor\b", r"\bmagnetron\b"),
    ),
    (
        # The inside of a supply, never the sealed unit: an adapter kept whole is a part a build may use.
        "mains_psu_internal",
        _pattern(
            r"\bmains\b",
            r"\bline[- ]voltage\b",
            r"\bprimary[- ]side\b",
            r"\b(power supply|psu|adapter|charger) (board|pcb|circuit|internals)\b",
            r"\binverter\b",
            r"\bswitch(ed)?[- ]mode\b",
            r"\bsmps\b",
        ),
    ),
    (
        "flash_capacitor",
        _pattern(r"\b(photo)?flash[- ](capacitor|tube|unit)\b", r"\bphotoflash\b", r"\bxenon (flash|tube)\b"),
    ),
    (
        "ccfl_mercury",
        _pattern(r"\bccfls?\b", r"\bcold[- ]cathode\b", r"\b(fluorescent|backlight) (lamp|tube)s?\b"),
    ),
    ("toner", _pattern(r"\btoner\b")),
    ("button_cell", _BUTTON_CELL),
    ("loose_magnets", _pattern(r"\bmagnets?\b")),
    ("lead_solder", _pattern(r"\b(de)?solder(s|ed|ing)?\b", r"\bleaded\b")),
    (
        # The medium itself: the words must end the name or its first clause, so that "SSD case", "SIM card
        # tray" and "Top cover (hard drive)" are not media.
        "data_bearing_media",
        _pattern(
            rf"\b(hard[- ](drive|disk)|hdd|ssd|solid[- ]state drive){_ENDS_THE_CLAUSE}",
            rf"\b(memory|sd|sim) cards?{_ENDS_THE_CLAUSE}",
            r"\bflash (memory|storage)\b",
            r"\bemmc\b",
            r"\bstorage chips?\b",
        ),
    ),
    (
        "magnets_sharp_glass",
        _pattern(r"\bsharp\b", r"\bglass\b", r"\bpinch(es|ing)?\b", r"\bblades?\b", r"\bshatters?\b"),
    ),
)
_ORDER = {name: index for index, name in enumerate(ROWS)}

# "Swollen, punctured, leaking or hot" (the policy's row), with the words the category templates use for the
# same thing. Hot glue and hot air are tools, not a hot cell.
_DAMAGE = _pattern(
    r"\b(swollen|swelling|swelled|bulging|bulged|bulges?|puffy|puffed)\b",
    r"\b(punctured|pierced|dented)\b",
    r"\b(leaking|leaked|leaks?)\b",
    r"\bhot\b(?![- ](glue|melt|air|swap|plug))",
    r"\b(overheating|overheated|overheats?|hissing|hisses|smoking|smokes)\b",
    r"\bbad[- ]smelling\b",
)
_BATTERY = _pattern(
    r"\bbatter(y|ies)\b",
    r"\blithium\b",
    r"(?<!solar )(?<!peltier )(?<!load )(?<!fuel )(?<!photo )\bcells?\b",
)


def _names_lithium(text: str) -> bool:
    return bool(
        _LITHIUM.search(text) or (_LITHIUM_UNLESS_COIN.search(text) and not _BUTTON_CELL.search(text))
    )


def classes_named(text: str) -> list[str]:
    """The hazard classes a part name or a hazard kind names, in the table's order; never damaged_lithium."""
    found = [name for name, pattern in _NAMED if pattern.search(text)]
    if _names_lithium(text):
        found.append(LITHIUM_CELL)
    return sorted(found, key=_ORDER.__getitem__)


def says_damaged(text: str) -> bool:
    """True when the text has one of the words for a swollen, punctured, leaking or hot cell."""
    return bool(_DAMAGE.search(text))


def names_battery(text: str) -> bool:
    return bool(_BATTERY.search(text) or _names_lithium(text))


UNCONFIRMED_RULE_ID = "lithium_cell_unconfirmed"
UNCONFIRMED_PREFIX = "Possible lithium cell, not confirmed for this device: check before you open it. "


def _unconfirmed_lithium(parts_list: Payload) -> set[str]:
    """The parts whose battery is a guess: it came from a template or an inference (basis), and nothing the
    PartsList says about the part (name, notes, hazard kinds) names a lithium chemistry or cell size.

    shortcut: the evidence is the PartsList's own text; the specs and label text of the product are not an
    input of the stage yet. Upgrade when the stage reads the VerifiedProduct.
    """
    said: dict[str, list[str]] = {}
    for part in parts_list["parts"]:
        said.setdefault(part["id"], []).extend([part["name"], part.get("notes", "")])
    for hazard in parts_list["hazards"]:
        said.setdefault(hazard["part"], []).append(hazard["kind"])
    return {
        part["id"]
        for part in parts_list["parts"]
        if part.get("basis") in ("template", "inference") and not _LITHIUM.search(" ".join(said[part["id"]]))
    }


def _finding(target: str, hazard_class: str, own_step: str | None, unconfirmed: bool = False) -> Payload:
    row = ROWS[hazard_class]
    step = own_step if own_step and own_step.strip() else row.required_step
    finding = {
        "target": target,
        "hazard_class": hazard_class,
        "outcome": row.outcome,
        "required_step": UNCONFIRMED_PREFIX + step if unconfirmed else step,
        "origin": "rule",
        "rule_id": UNCONFIRMED_RULE_ID if unconfirmed else hazard_class,
    }
    return finding


def evaluate(parts_list: Payload, template_hazards: Sequence[Payload] | None = None) -> Payload:
    """The SafetyReport of a PartsList: `job_outcome`, `findings` and `forbidden_parts`.

    `template_hazards` is the `hazards` list of the category template the PartsList names, or None when the
    user picked "none of these". A blocked report still needs its `disposal` card (handoff.py).
    """
    present = {part["id"] for part in parts_list["parts"]} | {DEVICE}
    said = [(hazard["part"], hazard["kind"]) for hazard in parts_list["hazards"]]
    said += [(part["id"], part["name"]) for part in parts_list["parts"]]

    # Every rule that fired, in order: (target, hazard class, the template's own step if it gave one).
    fired: list[tuple[str, str, str | None]] = [
        (hazard["part"], hazard["hazard_class"], hazard.get("required_step"))
        for hazard in template_hazards or ()
        if hazard["part"] in present
    ]
    fired += [(target, name, None) for target, text in said for name in classes_named(text)]
    lithium = {target for target, name, _ in fired if name == LITHIUM_CELL}
    fired += [
        (target, DAMAGED_LITHIUM, None)
        for target, text in said
        if says_damaged(text) and (target in lithium or names_battery(text))
    ]

    # On a damaged target, lithium_cell becomes damaged_lithium where it stood. The intact cell's step tells
    # the user to work around the cell, so it is dropped with the class.
    guessed = _unconfirmed_lithium(parts_list)
    damaged_step: dict[str, str | None] = {}
    for target, name, step in fired:
        if name == DAMAGED_LITHIUM:
            damaged_step.setdefault(target, step)
    findings: dict[tuple[str, str], Payload] = {}
    for target, name, step in fired:
        if target in damaged_step and name in (LITHIUM_CELL, DAMAGED_LITHIUM):
            name, step = DAMAGED_LITHIUM, damaged_step[target]
        guess = name == LITHIUM_CELL and target in guessed
        findings.setdefault((target, name), _finding(target, name, step, guess))

    return _report(list(findings.values()))


def _report(kept: list[Payload]) -> Payload:
    forbidden = [finding["target"] for finding in kept if finding["outcome"] in FORBIDS]
    return {
        "job_outcome": "blocked" if any(finding["outcome"] == BLOCK_JOB for finding in kept) else "proceed",
        "findings": kept,
        "forbidden_parts": list(dict.fromkeys(forbidden)),
    }


def merge_model_findings(report: Payload, model_findings: Sequence[Payload]) -> Payload:
    """The report with the model pass's findings added (requirements 2 and 3), as a new dict.

    A model finding is dropped only when it repeats a (target, class) already in the report. Its outcome and
    its `required_step` are its class's row, whatever the model wrote: a model cannot clear a lithium cell,
    block a job with a class that has no card, or pass a blank or weaker step. A finding of a class the target
    does not have yet is added next to the rule findings, even when its row is below theirs (a lithium cell
    and loose magnets on one part keeps both). A model `damaged_lithium` replaces a `lithium_cell` on its
    target, as a rule one does. `model_findings` must be valid findings (hazard class from the contract). A
    report that becomes blocked still needs its `disposal` card (handoff.py).
    """
    kept = [dict(finding) for finding in report["findings"]]
    for model in model_findings:
        target, name = model["target"], model["hazard_class"]
        have = {entry["hazard_class"] for entry in kept if entry["target"] == target}
        if name in have or (name == LITHIUM_CELL and DAMAGED_LITHIUM in have):
            continue
        if name == DAMAGED_LITHIUM:
            kept = [e for e in kept if (e["target"], e["hazard_class"]) != (target, LITHIUM_CELL)]
        row = ROWS[name]
        kept.append(
            {
                "target": target,
                "hazard_class": name,
                "outcome": row.outcome,
                "required_step": row.required_step,
                "origin": "model",
            }
        )
    return report | _report(kept)
