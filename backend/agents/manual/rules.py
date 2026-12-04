"""The Manual's checks on a StepGraph (manual spec input, requirements 1 to 6). Pure: plain dicts, no Django.

`salvage_plan` works out which parts the teardown takes out (requirement 1); request.py sends it to the model
with the inputs. `problems` lists what in a StepGraph breaks a rule; run.py turns a non-empty list into a
validation error, so a live answer gets the repair retry. Without the inputs only the rules that need none
run, which is how seed_fixture checks the example.

A part comes out in a teardown step whose anim targets it with a translate, or with a fade_out when it leaves
the scene. Requirement 7 (the order check) and invariants 4 and 5 of contracts.md (the order, and each
required step on the first step that touches its part) are not here: they belong to checks.py, which
run.py calls beside this module.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

Payload = Mapping[str, Any]

DEVICE = "device"
INVENTORY = "inv_"
REMOVING = ("translate", "fade_out")
# A metric thread size, such as M8, M2.5 or M8x1.25. The group is the diameter.
THREAD = re.compile(r"\bM(\d+(?:\.\d+)?)(?:\s*[x×]\s*\d+(?:\.\d+)?)?(?!\w)")
MEASURE = re.compile(r"\bmeasur", re.IGNORECASE)
# Optional fields that the generated model lets be null and the JSON Schema does not.
STEP_NOT_NULL = ("fasteners", "source")
ANIM_NOT_NULL = ("vector_mm", "axis", "angle_deg", "duration_s", "tool_anim")


@dataclass(frozen=True)
class Inputs:
    """The four artifacts the Manual reads (contracts.md, "Pipeline order")."""

    parts_list: Payload
    chosen_build: Payload
    safety_report: Payload
    user_inventory: Payload


@dataclass(frozen=True)
class SalvagePlan:
    """Requirement 1 for one job. Every tuple lists PartsList ids in PartsList order."""

    build: tuple[str, ...]  # the parts the ChosenBuild uses: freed, or used in place
    take_out: tuple[str, ...]  # other parts whose source is a cited one
    in_the_way: tuple[
        str, ...
    ]  # parts that may come out only because they are on the access path of one above
    stay: tuple[str, ...]  # every other part
    forbidden: tuple[str, ...]  # SafetyReport.forbidden_parts
    blocked: tuple[str, ...]  # block_part targets
    behind_blocked: tuple[str, ...]  # parts whose access_path includes a block_part target


def _unique(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(items))


def source_id(pointer: str) -> str:
    """The source a pointer such as 'S1#step11' points at."""
    return pointer.split("#", 1)[0]


def _source_kinds(parts_list: Payload) -> dict[str, str]:
    return {source["id"]: source["kind"] for source in parts_list.get("sources", [])}


def is_cited(part: Payload, kinds: Mapping[str, str]) -> bool:
    """Whether the part's source is a cited one: a source whose kind is not `template`."""
    kind = kinds.get(source_id(part["source"]))
    return kind is not None and kind != "template"


def is_template_only(part: Payload, kinds: Mapping[str, str]) -> bool:
    """Whether only the category template lists the part: its source is the template entry."""
    return kinds.get(source_id(part["source"])) == "template"


def block_part_targets(safety_report: Payload) -> list[str]:
    return _unique(
        finding["target"]
        for finding in safety_report["findings"]
        if finding["outcome"] == "block_part" and finding["target"] != DEVICE
    )


def salvage_plan(parts_list: Payload, chosen_build: Payload, safety_report: Payload) -> SalvagePlan:
    """Which parts the teardown takes out, which it may take out, and which stay (requirement 1)."""
    parts = parts_list["parts"]
    kinds = _source_kinds(parts_list)
    used = set(chosen_build["idea"]["parts_used"])
    forbidden = set(safety_report["forbidden_parts"])
    blocked = block_part_targets(safety_report)
    behind = [part["id"] for part in parts if set(part["access_path"]) & set(blocked)]
    skipped = forbidden | set(blocked) | set(behind)
    build = [part["id"] for part in parts if part["id"] in used]
    take_out = [
        part["id"]
        for part in parts
        if is_cited(part, kinds) and part["id"] not in used and part["id"] not in skipped
    ]
    reached = set(build) | set(take_out)
    on_paths = {other for part in parts if part["id"] in reached for other in part["access_path"]}
    in_the_way = [
        part["id"]
        for part in parts
        if part["id"] in on_paths and part["id"] not in reached | set(blocked) | set(behind)
    ]
    stay = [part["id"] for part in parts if part["id"] not in reached | set(in_the_way)]
    return SalvagePlan(
        build=tuple(build),
        take_out=tuple(take_out),
        in_the_way=tuple(in_the_way),
        stay=tuple(stay),
        forbidden=tuple(_unique(safety_report["forbidden_parts"])),
        blocked=tuple(blocked),
        behind_blocked=tuple(behind),
    )


def removed_parts(steps: Iterable[Payload]) -> dict[str, str]:
    """Each part that comes out in the teardown, with the id of the first step that takes it out."""
    removed: dict[str, str] = {}
    for step in steps:
        anim = step["anim"]
        if step["phase"] == "teardown" and anim["type"] in REMOVING:
            removed.setdefault(anim["target"], step["id"])
    return removed


def _nonzero(vector: list[float] | None) -> bool:
    return vector is not None and any(value != 0 for value in vector)


def _structure(steps: list[Payload]) -> list[str]:
    """Teardown steps first, then build steps, numbered in order (the spec input's opening paragraph)."""
    ids = [step["id"] for step in steps]
    repeated = _unique(step_id for step_id in ids if ids.count(step_id) > 1)
    found = [f"step id {step_id!r} appears more than once" for step_id in repeated]
    first_build = None
    for number, step in enumerate(steps, start=1):
        if not step["id"].startswith(f"{step['phase']}_"):
            found.append(
                f"step {step['id']!r} is a {step['phase']} step, so its id starts with '{step['phase']}_'"
            )
        if step["n"] != number:
            found.append(f"step {step['id']!r} has n {step['n']}, but it is step {number} of the list")
        if step["phase"] == "build" and first_build is None:
            first_build = step["id"]
        elif step["phase"] == "teardown" and first_build is not None:
            found.append(
                f"teardown step {step['id']!r} comes after build step {first_build!r}; every teardown step "
                "comes first"
            )
    return found


def _anims(steps: list[Payload]) -> list[str]:
    """Requirement 5: each step's anim says what moves, and how."""
    found = []
    for step in steps:
        anim = step["anim"]
        if anim["target"] not in step["parts"]:
            found.append(
                f"step {step['id']!r}: anim target {anim['target']!r} is not one of the step's parts"
            )
        if anim["type"] == "translate" and not _nonzero(anim.get("vector_mm")):
            found.append(
                f"step {step['id']!r}: a translate needs a non-zero vector_mm, the move in millimetres along "
                "the part's removal direction"
            )
        if anim["type"] == "rotate" and not (_nonzero(anim.get("axis")) and anim.get("angle_deg")):
            found.append(f"step {step['id']!r}: a rotate needs a non-zero axis and a non-zero angle_deg")
    return found


def _cameras(steps: list[Payload]) -> list[str]:
    """Requirement 6: each step's camera looks at one of its parts."""
    return [
        f"step {step['id']!r}: camera focus {step['camera']['focus']!r} is not one of the step's parts"
        for step in steps
        if step["camera"]["focus"] not in step["parts"]
    ]


def _known_ids(steps: list[Payload], inputs: Inputs) -> list[str]:
    """Every part a step lists is a PartsList part or an inventory item."""
    idea = inputs.chosen_build["idea"]
    known = (
        {part["id"] for part in inputs.parts_list["parts"]}
        | {extra["id"] for extra in inputs.user_inventory["extras"]}
        | {part for part in idea["parts_used"] if part.startswith(INVENTORY)}
        | {extra["inventory_id"] for extra in idea.get("extras", []) if extra.get("inventory_id")}
    )
    return [
        f"step {step['id']!r}: {part!r} is neither a PartsList part nor an inventory item"
        for step in steps
        for part in _unique(step["parts"])
        if part not in known
    ]


def _salvage(steps: list[Payload], inputs: Inputs) -> list[str]:
    """Requirement 1: the teardown frees the build's parts and the cited parts, and nothing it should keep."""
    plan = salvage_plan(inputs.parts_list, inputs.chosen_build, inputs.safety_report)
    parts = inputs.parts_list["parts"]
    kinds = _source_kinds(inputs.parts_list)
    access = {part["id"]: part["access_path"] for part in parts}
    template_only = {part["id"] for part in parts if is_template_only(part, kinds)}
    removed = removed_parts(steps)
    in_build_steps = {part for step in steps if step["phase"] == "build" for part in step["parts"]}
    found = [
        f"the build uses {part!r}, but no teardown step frees it and no build step uses it in place"
        for part in plan.build
        if part not in removed and part not in in_build_steps
    ]
    found += [
        f"{part!r} has a cited source, so the teardown takes it out, but no teardown step does (a translate "
        "or a fade_out with it as the anim target)"
        for part in plan.take_out
        if part not in removed
    ]
    reasons = set(plan.build) | set(removed)
    for part, step_id in removed.items():
        if part in plan.blocked or part not in access:
            continue  # a block_part target is requirement 2's; an inventory item has no access path
        in_the_way = any(part in access.get(other, ()) for other in reasons if other != part)
        if part in plan.behind_blocked:
            found.append(
                f"step {step_id!r} takes out {part!r}, whose access path goes through a block_part target; "
                "leave it in the device"
            )
        elif part in plan.forbidden and not in_the_way:
            found.append(
                f"step {step_id!r} takes out {part!r}, a forbidden part that is on the access path of no "
                "part that comes out; salvage skips it"
            )
        elif part in template_only and part not in plan.build and not in_the_way:
            found.append(
                f"step {step_id!r} takes out {part!r}, which only the category template lists; it stays in "
                "the device unless the build uses it or it is on the access path of a part that comes out"
            )
    found += [
        f"build step {step['id']!r} uses {part!r}, which the SafetyReport forbids in builds"
        for step in steps
        if step["phase"] == "build"
        for part in _unique(step["parts"])
        if part in plan.forbidden
    ]
    return found


def _route_around(steps: list[Payload], inputs: Inputs) -> list[str]:
    """Requirement 2: a block_part target stays where it is."""
    blocked = set(block_part_targets(inputs.safety_report))
    return [
        f"step {step['id']!r} moves {step['anim']['target']!r}, a block_part target; leave it where it is "
        "and route around it"
        for step in steps
        if step["anim"]["target"] in blocked and step["anim"]["type"] != "none"
    ]


def _device_warnings(steps: list[Payload], inputs: Inputs) -> list[str]:
    """Requirement 3 for a finding whose target is the whole device: the first step touches the device."""
    first = steps[0]
    return [
        f"the first step, {first['id']!r}, must carry the device-wide safety step "
        f"{finding['required_step']!r} in its warnings"
        for finding in inputs.safety_report["findings"]
        if finding["target"] == DEVICE and finding["required_step"] not in first["warnings"]
    ]


def _spec_gives(diameter: str, specs: list[str]) -> bool:
    size = re.compile(rf"\bM{re.escape(diameter)}(?![\d.]*\d)", re.IGNORECASE)
    return any(size.search(spec) for spec in specs)


def _sizes(steps: list[Payload], inputs: Inputs) -> list[str]:
    """Requirement 4, for thread sizes: a build step reads one from a spec or tells the user to measure."""
    specs = [extra.get("spec") or "" for extra in inputs.user_inventory["extras"]]
    found = []
    for step in steps:
        if step["phase"] != "build" or MEASURE.search(step["instruction"]):
            continue
        for diameter in _unique(match.group(1) for match in THREAD.finditer(step["instruction"])):
            if not _spec_gives(diameter, specs):
                found.append(
                    f"build step {step['id']!r} names the thread M{diameter}, which no UserInventory spec "
                    "gives; take the size from a spec or tell the user to measure it"
                )
    return found


def problems(step_graph: Payload, inputs: Inputs | None = None) -> list[str]:
    """What in a StepGraph breaks the Manual's rules; empty when nothing does.

    Without `inputs`, only the rules that read the StepGraph alone run.
    """
    steps = list(step_graph["steps"])
    found = _structure(steps) + _anims(steps) + _cameras(steps)
    if inputs is not None:
        found += _known_ids(steps, inputs)
        found += _salvage(steps, inputs)
        found += _route_around(steps, inputs)
        found += _device_warnings(steps, inputs)
        found += _sizes(steps, inputs)
    return found


def tidy(step_graph: Payload) -> dict[str, Any]:
    """A copy of `step_graph` without the nulls that the JSON Schema does not allow."""
    steps = []
    for step in step_graph["steps"]:
        tidied = {key: value for key, value in step.items() if not (key in STEP_NOT_NULL and value is None)}
        anim = step["anim"]
        tidied["anim"] = {
            key: value for key, value in anim.items() if not (key in ANIM_NOT_NULL and value is None)
        }
        steps.append(tidied)
    return {**step_graph, "steps": steps}
