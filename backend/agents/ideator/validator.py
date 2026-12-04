"""The Ideator's closed-world validator (ideator spec requirements 2 and 3; contracts.md invariants 1 and 2).

`validate` takes the model's raw proposals, as plain dicts, and the three artifacts the Ideator reads. It
returns one BuildIdeas payload: each proposal that breaks no rule in `ideas`, each one that breaks a rule in
`rejected` with the first reason that applies and a sentence that names what is at fault. The UI shows the
rejected ideas, so the sentences are written for the user.

A proposal has the fields of a BuildIdea but may break its limits (a fourth extra), and may carry
`hazard_flags`, the model's evidence for the two reasons that only a reading of the idea can find. Code
decides:
a flag can only add a rejection, and code reads the SafetyReport for the same two reasons without any flag.

Pure: plain dicts, no Django and nothing from the model layer, so the property tests need no database.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

Payload = Mapping[str, Any]

# The order in which a reason is reported when several apply (SLICE.md, "the Ideator's validator").
REASON_ORDER = (
    "unknown_part",
    "forbidden_part",
    "too_many_extras",
    "missing_tool",
    "weapon_or_high_voltage",
    "powered_by_salvaged_cell",
)
# Extras a tier allows. The schema allows 3 at most for every tier, so a tier 2 idea gets the same limit.
MAX_EXTRAS = {0: 0, 1: 3, 2: 3}
WEAPON_FLAGS = frozenset({"weapon", "high_voltage"})
CELL_FLAG = "salvaged_cell_power"
# SafetyReport hazard classes that make a part a high-voltage one, or a salvaged cell.
HIGH_VOLTAGE_CLASSES = frozenset(
    {"mains_psu_internal", "flash_capacitor", "crt", "microwave", "ccfl_mercury"}
)
CELL_CLASSES = frozenset({"lithium_cell", "damaged_lithium", "button_cell"})
# shortcut: a short word list over the title and the pitch, a net behind the model's own flag; extend it
# when a review finds a weapon idea that both the flag and the list missed.
WEAPON_WORDS = re.compile(
    r"\b(weapon|taser|stun[ -]?gun|crossbow|firearm|explosive|grenade|flamethrower|coil[ -]?gun|rail[ -]?gun"
    r"|tesla coil|mains voltage|high[ -]voltage)\b",
    re.IGNORECASE,
)


def normal(tool: str) -> str:
    """A tool name as compared with the user's tools: trimmed, without case."""
    return tool.strip().casefold()


@dataclass(frozen=True)
class World:
    """What an idea may use and what it may not, worked out once from the three artifacts."""

    part_ids: frozenset[str]
    inventory_ids: frozenset[str]
    forbidden: frozenset[str]
    owned_tools: frozenset[str]
    high_voltage_parts: frozenset[str]
    salvaged_cell_parts: frozenset[str]


def world(parts_list: Payload, safety_report: Payload, user_inventory: Payload) -> World:
    classed = [
        (finding["hazard_class"], finding["target"])
        for finding in safety_report.get("findings", [])
        if finding["target"] != "device"
    ]
    return World(
        part_ids=frozenset(part["id"] for part in parts_list["parts"]),
        inventory_ids=frozenset(extra["id"] for extra in user_inventory["extras"]),
        forbidden=frozenset(safety_report["forbidden_parts"]),
        owned_tools=frozenset(normal(tool) for tool in user_inventory["tools"]),
        high_voltage_parts=frozenset(target for kind, target in classed if kind in HIGH_VOLTAGE_CLASSES),
        salvaged_cell_parts=frozenset(target for kind, target in classed if kind in CELL_CLASSES),
    )


@dataclass(frozen=True)
class Rejection:
    reason: str
    detail: str


def _ids(ids: Iterable[str]) -> str:
    return ", ".join(sorted(set(ids)))


def check(proposal: Payload, known: World) -> Rejection | None:
    """The first reason, in REASON_ORDER, that keeps the proposal out; None when it breaks no rule."""
    used = list(proposal["parts_used"])
    extras = list(proposal["extras"])
    tier = proposal["tier"]

    unknown = [part for part in used if part not in known.part_ids | known.inventory_ids]
    if unknown:
        return Rejection(
            "unknown_part",
            f"Needs {_ids(unknown)}, which is neither in this device's parts nor in your inventory.",
        )
    stray = [
        extra["inventory_id"]
        for extra in extras
        if extra.get("inventory_id") is not None
        and (extra["inventory_id"] not in used or extra["inventory_id"] not in known.inventory_ids)
    ]
    if stray:
        return Rejection(
            "unknown_part",
            f"Lists an extra for {_ids(stray)}, missing from the idea's parts or from your inventory.",
        )
    forbidden = [part for part in used if part in known.forbidden]
    if forbidden:
        return Rejection(
            "forbidden_part",
            f"Uses {_ids(forbidden)}, which the safety review does not allow in a build.",
        )
    if len(extras) > MAX_EXTRAS[tier]:
        limit = MAX_EXTRAS[tier]
        allowed = "tier 0 allows none" if limit == 0 else f"tier {tier} allows {limit}"
        return Rejection(
            "too_many_extras",
            f"Needs {len(extras)} bought extras ({', '.join(extra['name'] for extra in extras)}); {allowed}.",
        )
    if tier == 2 and not [tool for tool in proposal["tools"] if normal(tool) not in known.owned_tools]:
        return Rejection(
            "missing_tool",
            "Is a tier 2 idea, which needs a tool you lack, but every tool it names is in your tool list.",
        )
    flags = set(proposal.get("hazard_flags") or ())
    high_voltage = [part for part in used if part in known.high_voltage_parts]
    if (
        flags & WEAPON_FLAGS
        or high_voltage
        or WEAPON_WORDS.search(f"{proposal['title']} {proposal['pitch']}")
    ):
        what = f" It uses {_ids(high_voltage)}, a high-voltage part." if high_voltage else ""
        return Rejection(
            "weapon_or_high_voltage",
            f"Would be a weapon or a high-voltage build, and the app does not offer those.{what}",
        )
    cells = [part for part in used if part in known.salvaged_cell_parts]
    if CELL_FLAG in flags or cells:
        what = f" It uses {_ids(cells)}, a cell from the device." if cells else ""
        return Rejection(
            "powered_by_salvaged_cell",
            f"Would run on a cell taken from the device; use a new cell instead.{what}",
        )
    return None


def validate(
    proposals: Sequence[Payload],
    parts_list: Payload,
    safety_report: Payload,
    user_inventory: Payload,
    *,
    round: int,  # noqa: A002 - the BuildIdeas field's own name
) -> dict[str, Any]:
    """The BuildIdeas payload of `round`: every proposal once, in `ideas` or `rejected`, in order."""
    known = world(parts_list, safety_report, user_inventory)
    ideas: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for proposal in proposals:
        found = check(proposal, known)
        if found is None:
            ideas.append({name: value for name, value in proposal.items() if name != "hazard_flags"})
        else:
            rejected.append({"title": proposal["title"], "reason": found.reason, "detail": found.detail})
    return {"round": round, "ideas": ideas, "rejected": rejected}


def answer_problems(proposals: Sequence[Payload], payload: Payload, *, first_round: bool = True) -> list[str]:
    """What is wrong with the model's answer as a whole (ideator 1.2 and 3.4), so a live answer gets the
    repair retry. A rejected proposal is no problem: the user sees it. `payload` is validate()'s result."""
    found: list[str] = []
    ids = [proposal["idea_id"] for proposal in proposals]
    repeated = sorted({idea_id for idea_id in ids if ids.count(idea_id) > 1})
    if repeated:
        found.append(f"idea_id must be unique, but {', '.join(repeated)} appears more than once")
    if first_round:
        missing = sorted({0, 1, 2} - {proposal["tier"] for proposal in proposals})
        if missing:
            found.append(f"the first round needs at least one idea in each tier; none in tier {missing}")
    if not payload["ideas"]:
        why = "; ".join(
            f"{item['title']}: {item['reason']} ({item.get('detail', '')})" for item in payload["rejected"]
        )
        found.append(f"every idea was refused, and the user needs at least one: {why}")
    return found
