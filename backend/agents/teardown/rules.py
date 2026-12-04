"""The Teardown's checks on a model answer, and what code settles after it (teardown spec input).

Pure: plain dicts, no Django, no SDK. `problems` lists what breaks a rule; run.py turns a non-empty list into
a validation error, so a live answer gets the repair retry. `settle` then fills in what code knows better
than the model.

A source string points into PartsList.sources: "S1#step4", "S1#step4-6", "S1#line123" or "T1". Steps count
from 1 in the guide's order. A fastener's source may hold several pointers, as in "S1#step4,S2#step1-2".
"""

import copy
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import variants

POINTER = re.compile(r"([A-Z][0-9]+)(?:#(.+))?")
STEP = re.compile(r"step([0-9]+)(?:-([0-9]+))?")
LINE = re.compile(r"line([0-9]+)")
TEMPLATE_DIR = "templates/categories"
# The fields of an iFixit source that code copies from the guide record.
GUIDE_REFERENCES = ("url", "authors", "license", "revisionid")

Pointer = tuple[str, list[str]]  # (source id, anchors)


@dataclass(frozen=True)
class Found:
    """What the request gave the model.

    `guides` maps each guide id to its record (agents/tools/ifixit.py), in the order the request gave them.
    `match` is the level they were found at: "exact", "family" or "category", or "none" with no guide.
    `template` is the settled category template, or None when the user picked "none of these".
    `product` is the confirmed product, whose evidence decides the template's variant rules (requirement 11).
    """

    guides: Mapping[int, Mapping[str, Any]] = field(default_factory=dict)
    match: str = "none"
    template: Mapping[str, Any] | None = None
    product: Mapping[str, Any] | None = None


def template_ref(category: str) -> str:
    """The `ref` of a template source (teardown requirement 9)."""
    return f"{TEMPLATE_DIR}/{category}.json"


def pointers(text: str) -> list[Pointer] | None:
    """The pointers in a source string, or None when it is not one."""
    found: list[Pointer] = []
    for piece in text.split(","):
        match = POINTER.fullmatch(piece)
        if match:
            found.append((match[1], [match[2]] if match[2] else []))
        elif found and piece:
            found[-1][1].append(piece)  # "S1#step4,step5": a second anchor into the same source
        else:
            return None
    return found


def _step_span(anchor: str) -> tuple[int, int] | None:
    match = STEP.fullmatch(anchor)
    return (int(match[1]), int(match[2] or match[1])) if match else None


def _line_steps(record: Mapping[str, Any]) -> dict[int, int] | None:
    """Each line id of a guide and the number of its step; None when a seeded record leaves lines out."""
    steps = record.get("steps")
    if steps is None or any("lines" not in step for step in steps):
        return None
    return {line["lineid"]: number for number, step in enumerate(steps, start=1) for line in step["lines"]}


def _step_of(anchor: str, record: Mapping[str, Any] | None) -> int | None:
    """The step an anchor into a guide names first, when it is known."""
    span = _step_span(anchor)
    if span is not None:
        return span[0]
    line = LINE.fullmatch(anchor)
    lines = _line_steps(record) if line is not None and record is not None else None
    return None if line is None or lines is None else lines.get(int(line[1]))


def _guide_anchor(where: str, source_id: str, anchor: str, record: Mapping[str, Any] | None) -> list[str]:
    """What is wrong with an anchor into an iFixit guide. With no record only its form is checked; a record
    that leaves out its steps or lines (a seeded one) cannot confirm or deny a step or line number."""
    pointer = f"{source_id}#{anchor}"
    span = _step_span(anchor)
    line = LINE.fullmatch(anchor)
    if span is None and line is None:
        return [f"{where}: {pointer} names no step or line of the guide; write stepN, stepN-M or lineN"]
    if span is not None and not 1 <= span[0] <= span[1]:
        return [f"{where}: {pointer} is not a step range; steps count from 1"]
    if record is None:
        return []
    steps = record.get("steps")
    if span is not None and steps is not None and span[1] > len(steps):
        return [f"{where}: {pointer} names a step that guide {record['guideid']} lacks; it has {len(steps)}"]
    lines = _line_steps(record)
    if line is not None and lines is not None and int(line[1]) not in lines:
        return [f"{where}: {pointer} names a line that guide {record['guideid']} does not have"]
    return []


def _sourced(parts_list: Mapping[str, Any]) -> Iterable[tuple[str, str]]:
    """(where, source string) for every part, fastener and hazard that names a source."""
    for part in parts_list["parts"]:
        yield f"part {part['id']}", part["source"]
    for fastener in parts_list["fasteners"]:
        yield f"the fastener for {fastener['for']}", fastener["source"]
    for hazard in parts_list["hazards"]:
        if hazard.get("source") is not None:
            yield f"the {hazard['kind']} hazard of {hazard['part']}", hazard["source"]


def _duplicates(what: str, values: list[str]) -> list[str]:
    repeated = sorted({value for value in values if values.count(value) > 1})
    return [f"{what} {value} appears more than once" for value in repeated]


def _pointer_problems(
    parts_list: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], found: Found | None
) -> list[str]:
    """Every pointer resolves to a source (invariant 3, Grounding, and the stricter teardown property), and
    every anchor into an iFixit guide names a step or line that the guide has (requirement 5)."""
    issues = []
    for where, text in _sourced(parts_list):
        parsed = pointers(text)
        if parsed is None:
            issues.append(f"{where}: {text!r} is not a source pointer such as S1#step4 or T1")
            continue
        for source_id, anchors in parsed:
            source = sources.get(source_id)
            if source is None:
                issues.append(f"{where} points at {source_id}, which sources does not list")
            elif source["kind"] == "ifixit_guide":
                record = found.guides.get(source.get("guideid") or 0) if found is not None else None
                for anchor in anchors:
                    issues += _guide_anchor(where, source_id, anchor, record)
    return issues


def _reference_problems(parts_list: Mapping[str, Any], ids: set[str]) -> list[str]:
    """Every part id that the list refers to is one of its parts (requirement 5)."""
    issues = []
    for part in parts_list["parts"]:
        for before in part["access_path"]:
            if before == part["id"]:
                issues.append(f"part {part['id']} lists itself in its access_path")
            elif before not in ids:
                issues.append(f"part {part['id']}: access_path names {before}, which is not a part")
    for fastener in parts_list["fasteners"]:
        if fastener["for"] not in ids:
            issues.append(f"a fastener is for {fastener['for']}, which is not a part")
    for hazard in parts_list["hazards"]:
        if hazard["part"] not in ids:
            issues.append(f"the {hazard['kind']} hazard names {hazard['part']}, which is not a part")
    return issues


def _cycle(paths: Mapping[str, list[str]]) -> list[str] | None:
    """One cycle of the "comes off before" graph, as a list of part ids, or None when there is none."""
    state: dict[str, str] = {}

    def visit(part: str, trail: list[str]) -> list[str] | None:
        state[part] = "open"
        for before in paths.get(part, []):
            if before not in paths or before == part:
                continue
            if state.get(before) == "open":
                return trail[trail.index(before) :] + [before]
            if before not in state:
                cycle = visit(before, [*trail, before])
                if cycle:
                    return cycle
        state[part] = "done"
        return None

    for part in paths:
        if part not in state:
            cycle = visit(part, [part])
            if cycle:
                return cycle
    return None


def _order_problems(
    parts_list: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], found: Found | None
) -> list[str]:
    """The access_path graph has no cycle, each access_path is complete, and it agrees with the step order
    of a guide both parts cite (requirement 5; the schema's access_path description)."""
    paths = {part["id"]: list(part["access_path"]) for part in parts_list["parts"]}
    cycle = _cycle(paths)
    if cycle is not None:
        return [f"access_path has a cycle: {' -> '.join(cycle)}; no two parts may wait on each other"]
    issues = []
    for part, path in paths.items():
        for before in path:
            missing = [earlier for earlier in paths.get(before, []) if earlier not in path]
            if missing:
                issues.append(
                    f"part {part}: access_path lists {before} but not {', '.join(missing)}, which must come "
                    f"off before {before}; list the full chain"
                )
    steps = {part["id"]: _first_step(part, sources, found) for part in parts_list["parts"]}
    for part, path in paths.items():
        here = steps[part]
        for before in path:
            there = steps.get(before)
            if here is not None and there is not None and here[0] == there[0] and there[1] > here[1]:
                issues.append(
                    f"part {part} comes off at {here[0]} step {here[1]}, but its access_path names {before}, "
                    f"which comes off later, at step {there[1]}"
                )
    return issues


def _first_step(
    part: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], found: Found | None
) -> tuple[str, int] | None:
    """(guide source id, step number) that a part's source names first, when it names a guide step."""
    parsed = pointers(part["source"])
    if not parsed or not parsed[0][1]:
        return None
    source_id, anchors = parsed[0]
    source = sources.get(source_id)
    if source is None or source["kind"] != "ifixit_guide":
        return None
    record = found.guides.get(source.get("guideid") or 0) if found is not None else None
    step = _step_of(anchors[0], record)
    return None if step is None else (source_id, step)


def _template_problems(
    parts_list: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], found: Found | None
) -> list[str]:
    """One template source, naming the settled template, or none after "none of these" (requirement 9); a
    part from the template carries basis "template", and only such a part does (requirement 6)."""
    templates = sorted(source_id for source_id, source in sources.items() if source["kind"] == "template")
    issues = []
    if found is None:
        if len(templates) > 1:
            issues.append(f"sources lists {len(templates)} templates; a job settles one")
    elif found.template is None:
        if templates:
            issues.append("the user picked none of the templates, so sources lists no template source")
    else:
        wanted = template_ref(found.template["category"])
        refs = [sources[source_id].get("ref") for source_id in templates]
        if refs != [wanted]:
            issues.append(f"sources must list the settled template once, as kind template with ref {wanted}")
    for part in parts_list["parts"]:
        targets = [source_id for source_id, _ in pointers(part["source"]) or []]
        from_template = bool(targets) and all(source_id in templates for source_id in targets)
        if part.get("basis") == "template" and not from_template:
            issues.append(f"part {part['id']} has basis template, so its source is the template's id")
        elif from_template and part.get("basis") != "template":
            issues.append(f"part {part['id']} comes from the template, so its basis is template")
    return issues


def _match_problems(parts_list: Mapping[str, Any], found: Found) -> list[str]:
    """With no guide in the request, source_match cannot claim a match to one (source priorities 1 and 2).

    With neither a guide nor a template there is nothing to check: `settle` writes "none" whatever the model
    said, so the answer is not rejected over it.
    """
    claimed = parts_list["device"]["source_match"]
    if found.guides or found.template is None or claimed == "template":
        return []
    return [f"device.source_match is {claimed}, but the request carried no guide, so it is template"]


def _guide_problems(sources: Mapping[str, Mapping[str, Any]], found: Found) -> list[str]:
    """Every iFixit source is a guide that the request carried (source priorities 1 and 2)."""
    issues = []
    for source_id, source in sources.items():
        if source["kind"] == "ifixit_guide" and source.get("guideid") not in found.guides:
            carried = ", ".join(str(guideid) for guideid in found.guides) or "none"
            issues.append(
                f"source {source_id} is iFixit guide {source.get('guideid')}, which the request did not "
                f"carry; cite only the guides it gave ({carried})"
            )
    return issues


def problems(parts_list: Mapping[str, Any], found: Found | None = None) -> list[str]:
    """What in a PartsList breaks the Teardown's rules; empty when nothing does.

    Without `found`, it checks what the answer alone shows. With it, it also checks the answer against the
    request: the guides it carried, their steps and lines, and the settled template.
    """
    source_list = parts_list["sources"]
    sources = {source["id"]: source for source in source_list}
    ids = [part["id"] for part in parts_list["parts"]]
    issues = _duplicates("source id", [source["id"] for source in source_list])
    issues += _duplicates("part id", ids)
    issues += _pointer_problems(parts_list, sources, found)
    issues += _reference_problems(parts_list, set(ids))
    issues += _order_problems(parts_list, sources, found)
    issues += _template_problems(parts_list, sources, found)
    if found is not None:
        issues += _guide_problems(sources, found)
        issues += _match_problems(parts_list, found)
    return issues


def cited(part: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]]) -> bool:
    """Whether a part's source names a place (a step, a line, an anchor) in a source other than a template."""
    return any(
        anchors and sources.get(source_id, {}).get("kind") != "template"
        for source_id, anchors in pointers(part["source"]) or []
    )


def settle(parts_list: Mapping[str, Any], found: Found) -> dict[str, Any]:
    """A copy of `parts_list` with what code decides filled in.

    - The parts that a variant rule of the template drops for this product are removed, with every access_path
      entry, fastener and hazard that names them (requirement 11).
    - `device.source_match` is the level the guides were found at, "template" when no guide was found and a
      template was settled, or "none" when there was neither (source priorities 1, 2 and 5).
    - An iFixit source takes its URL, authors, license and revision id from the guide record, where the record
      has them, and loses any of these the record does not hold: the model may have invented it.
    - Every name in a guide's tools list is in `tools_required`, compared without case (requirement 3).
    - Each part the template lists takes `salvage_value` and `reusable_as` from it; with no template every
      part is "low" with no reuse (requirement 7). A part the template does not list keeps the model's.
    - A part without a citation carries basis "inference", unless it comes from the template (requirement 6).
    """
    settled = variants.apply(parts_list, variants.dropped(found.template, found.product))
    if found.guides:
        settled["device"]["source_match"] = found.match
    elif found.template is not None:
        settled["device"]["source_match"] = "template"
    else:
        settled["device"]["source_match"] = "none"
    for source in settled["sources"]:
        record = found.guides.get(source.get("guideid") or 0) if source["kind"] == "ifixit_guide" else None
        if source["kind"] != "ifixit_guide":
            continue
        for name in GUIDE_REFERENCES:
            if record is not None and name in record:
                source[name] = copy.deepcopy(record[name])
            else:
                source.pop(name, None)  # the model's value for a reference the record lacks is invented
    named = {tool.casefold() for tool in settled["tools_required"]}
    for record in found.guides.values():
        for tool in record.get("tools", []):
            if tool.casefold() not in named:
                settled["tools_required"].append(tool)
                named.add(tool.casefold())
    template_parts = {part["id"]: part for part in found.template["parts"]} if found.template else None
    sources = {source["id"]: source for source in settled["sources"]}
    for part in settled["parts"]:
        if template_parts is None:
            part["salvage_value"], part["reusable_as"] = "low", []
        elif part["id"] in template_parts:
            listed = template_parts[part["id"]]
            part["salvage_value"], part["reusable_as"] = listed["salvage_value"], list(listed["reusable_as"])
        if part.get("basis") != "template" and not cited(part, sources):
            part["basis"] = "inference"
    return settled
