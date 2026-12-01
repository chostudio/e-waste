"""Shared by the safety tests: the policy table as written, the examples, and small PartsList builders."""

import json
import re
from pathlib import Path
from typing import Any

from django.conf import settings
from hypothesis import strategies as st

from contracts.category_template_schema import Hazard
from contracts.parts_list_schema import PartsList
from contracts.safety_report_schema import HazardClass

HAZARD_CLASSES = [member.value for member in HazardClass]
ROOT = Path(settings.DATA_ROOT)
EXAMPLES = ROOT / "schemas" / "examples"
SCENARIOS = ("hdd_demo", "bluetooth_speaker", "pc_fan", "swollen_power_bank")
POLICY_ROW = re.compile(r"^\| `(\w+)`[^|]*\| `(\w+)` \| (.+?) \|$")


def policy_rows() -> dict[str, tuple[str, str]]:
    """{hazard_class: (outcome, required step)} read from the table in .kiro/steering/safety-policy.md."""
    text = (ROOT / ".kiro" / "steering" / "safety-policy.md").read_text(encoding="utf-8")
    found = (POLICY_ROW.match(line) for line in text.splitlines())
    return {match[1]: (match[2], match[3]) for match in found if match}


def example(scenario: str, kind: str) -> dict[str, Any]:
    return json.loads((EXAMPLES / scenario / f"{kind}.json").read_text(encoding="utf-8"))


def template(category: str) -> dict[str, Any]:
    path = ROOT / "templates" / "categories" / f"{category}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def named_template_hazards(parts_list: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The hazards of the template that the PartsList's `kind: "template"` source names, or None."""
    ref = next((source["ref"] for source in parts_list["sources"] if source["kind"] == "template"), None)
    return json.loads((ROOT / ref).read_text(encoding="utf-8"))["hazards"] if ref else None


def part(part_id: str, name: str) -> dict[str, Any]:
    return {
        "id": part_id,
        "name": name,
        "qty": 1,
        "salvage_value": "low",
        "reusable_as": [],
        "access_path": [],
        "source": "S1",
        "basis": "inference",
    }


def hazard(part_id: str, kind: str) -> dict[str, Any]:
    return {"part": part_id, "kind": kind, "severity": "high"}


def parts_list(*parts: dict[str, Any], hazards: tuple[dict[str, Any], ...] = (), brand: str = "Acme") -> dict:
    """A PartsList with no template source, as the Teardown's "none of these" path writes it."""
    return {
        "device": {"brand": brand, "model": "X1", "source_match": "none"},
        "sources": [{"id": "S1", "kind": "user_photo"}],
        "parts": list(parts),
        "fasteners": [],
        "tools_required": [],
        "hazards": list(hazards),
    }


def finding(target: str, hazard_class: str, outcome: str, required_step: str) -> dict[str, str]:
    return {
        "target": target,
        "hazard_class": hazard_class,
        "outcome": outcome,
        "required_step": required_step,
        "origin": "rule",
        "rule_id": hazard_class,
    }


def as_set(findings: list[dict[str, str]]) -> set[tuple[tuple[str, str], ...]]:
    return {tuple(sorted(entry.items())) for entry in findings}


def classes(report: dict[str, Any], target: str) -> list[str]:
    return [entry["hazard_class"] for entry in report["findings"] if entry["target"] == target]


def outcomes(report: dict[str, Any]) -> dict[tuple[str, str], str]:
    return {(entry["target"], entry["hazard_class"]): entry["outcome"] for entry in report["findings"]}


# What the properties draw from: names and kinds that a rule matches, mixed with ones that none does.

PART_IDS = ["battery", "cell_pack", "pcb", "lid", "tube", "driver", "supply", "coin"]
LITHIUM_NAMES = ["Lithium-ion cell", "Li-ion battery pack", "LiPo cell", "18650 cell", "Lithium polymer pack"]
OTHER_NAMES = [
    "Top cover",
    "Controller PCB",
    "CRT picture tube",
    "Mains power supply board",
    "CR2032 coin cell",
    "Speaker magnet",
    "Toner cartridge",
    "Fan lead",
    "Magnetron",
]
KINDS = [
    "pinch",
    "swollen",
    "battery is leaking",
    "punctured cell",
    "runs hot",
    "lithium-ion cell",
    "leaded solder joints",
    "sharp edge",
    "smoke detector with an ionization chamber",
    "refrigerant under pressure",
]
BRANDS = ["Acme", "Western Digital", "Unbranded", "unknown", ""]


@st.composite
def cases(draw: st.DrawFn) -> tuple[dict[str, Any], list[dict[str, Any]] | None]:
    """A PartsList and the hazards of its template (or None), both passed through the generated models."""
    ids = draw(st.lists(st.sampled_from(PART_IDS), min_size=1, unique=True))
    names = st.sampled_from(LITHIUM_NAMES + OTHER_NAMES)
    raw = parts_list(
        *(part(part_id, draw(names)) for part_id in ids),
        hazards=tuple(
            hazard(draw(st.sampled_from(ids)), draw(st.sampled_from(KINDS)))
            for _ in range(draw(st.integers(0, 3)))
        ),
        brand=draw(st.sampled_from(BRANDS)),
    )
    listed = PartsList.model_validate(raw).model_dump(mode="json", by_alias=True, exclude_unset=True)
    if not draw(st.booleans()):
        return listed, None
    targets = st.sampled_from(PART_IDS + ["device"])  # some name a part this device lacks
    steps = st.sampled_from([None, "", "Do it the template's way."])
    drawn = [
        {"part": draw(targets), "hazard_class": draw(st.sampled_from(HAZARD_CLASSES))}
        | ({"required_step": step} if (step := draw(steps)) is not None else {})
        for _ in range(draw(st.integers(0, 4)))
    ]
    hazards = [Hazard.model_validate(entry).model_dump(mode="json", exclude_unset=True) for entry in drawn]
    return listed, hazards
