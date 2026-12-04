"""The Manual's order check (docs/kiro-inputs/manual.md requirement 7; invariants 4 and 5 of contracts.md).

Spec: .kiro/specs/manual-order-check/. Pure: plain dicts, no Django, no model layer.

`check_step_graph` returns one string per problem, each naming the step and the rule it breaks, and an empty
list when the graph passes. run.py adds the problems to the Manual's validation error, so a live answer gets
the one repair retry and a replayed one fails the job with a message a person can read.
"""

from collections.abc import Mapping, Sequence
from typing import Any

Payload = Mapping[str, Any]

DEVICE = "device"
REMOVING = ("translate", "fade_out")  # as rules.REMOVING: a part that leaves the scene fades out


def _dependencies(steps: Sequence[Payload]) -> list[str]:
    """Requirement 1: depends_on names only steps of the graph, has no cycle, and points backwards."""
    position = {step["id"]: index for index, step in enumerate(steps)}
    found = []
    for step in steps:
        for need in step["depends_on"]:
            if need not in position:
                found.append(
                    f"step {step['id']!r} (dependencies): depends_on names {need!r}, which is no step"
                )
            elif position[need] > position[step["id"]]:
                found.append(
                    f"step {step['id']!r} (dependencies): it is listed before {need!r}, which it depends on"
                )
    found += _cycles(steps, position)
    return found


def _cycles(steps: Sequence[Payload], position: Mapping[str, int]) -> list[str]:
    """One problem per step that closes a loop in depends_on. Iterative, so a long chain cannot overflow."""
    edges = {step["id"]: [need for need in step["depends_on"] if need in position] for step in steps}
    done: set[str] = set()
    found = []
    for first in edges:
        if first in done:
            continue
        path = [first]
        on_path = {first}
        todo = [iter(edges[first])]
        while todo:
            for need in todo[-1]:
                if need in on_path:
                    found.append(
                        f"step {path[-1]!r} (dependencies): depends_on closes a loop through {need!r}"
                    )
                elif need not in done:
                    path.append(need)
                    on_path.add(need)
                    todo.append(iter(edges[need]))
                    break
            else:
                todo.pop()
                done.add(path[-1])
                on_path.discard(path.pop())
    return found


def _access_order(steps: Sequence[Payload], parts: Sequence[Payload]) -> list[str]:
    """Requirement 2: a part comes out after every part of its access_path has come out."""
    out: dict[str, int] = {}  # part id -> index of the first teardown step that removes it
    for index, step in enumerate(steps):
        anim = step["anim"]
        if step["phase"] == "teardown" and anim["type"] in REMOVING:
            out.setdefault(anim["target"], index)
    access = {part["id"]: part["access_path"] for part in parts}
    found = []
    for part, index in out.items():
        for blocker in access.get(part, ()):  # an inventory item has no access path
            if blocker not in out:
                found.append(
                    f"step {steps[index]['id']!r} (access order): takes out {part!r}, but its "
                    f"access_path part {blocker!r} never comes out"
                )
            elif out[blocker] > index:
                found.append(
                    f"step {steps[index]['id']!r} (access order): takes out {part!r} before "
                    f"{blocker!r}, which is on its access_path (step {steps[out[blocker]]['id']!r})"
                )
    return found


def _required_steps(steps: Sequence[Payload], findings: Sequence[Payload]) -> list[str]:
    """Requirement 3: a part's required_step sentence is in the warnings of the first step that touches it."""
    found = []
    for finding in findings:
        target = finding["target"]
        if target == DEVICE:
            continue  # the device-wide sentence is rules.py's
        first = next((step for step in steps if target in step["parts"]), None)
        if first is not None and finding["required_step"] not in first["warnings"]:
            found.append(
                f"step {first['id']!r} (safety): the first step that touches {target!r} must carry "
                f"{finding['required_step']!r} in its warnings"
            )
    return found


def check_step_graph(step_graph: Payload, parts_list: Payload, safety_report: Payload) -> list[str]:
    """What in a StepGraph breaks the order or safety rules; empty when nothing does."""
    steps = list(step_graph["steps"])
    return (
        _dependencies(steps)
        + _access_order(steps, parts_list["parts"])
        + _required_steps(steps, safety_report["findings"])
    )
