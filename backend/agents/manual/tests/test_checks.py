"""The Manual's order check (.kiro/specs/manual-order-check/): the example chains and the design's properties.

Pure tests: checks.py imports no Django, so nothing here needs a database or the network.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agents.manual import checks
from agents.manual.run import Manual

EXAMPLES = Path(__file__).resolve().parents[4] / "schemas" / "examples"
CHAINS = ("hdd_demo", "pc_fan", "bluetooth_speaker")
NO_FINDINGS: dict[str, Any] = {"findings": []}


def load(chain: str, kind: str) -> Any:
    return json.loads((EXAMPLES / chain / f"{kind}.json").read_text())


def make_step(index: int, part: str, depends_on: list[str] | None = None, **extra: Any) -> dict[str, Any]:
    return {
        "id": f"teardown_{index:02d}",
        "n": index,
        "phase": "teardown",
        "parts": [part],
        "warnings": [],
        "depends_on": depends_on or [],
        "anim": {"target": part, "type": "translate", "vector_mm": [0, 0, 10]},
        **extra,
    }


def dag(edges: list[set[int]]) -> list[dict[str, Any]]:
    """Steps listed in dependency order: step i may depend on any earlier step."""
    return [
        make_step(i + 1, f"part_{i}", [f"teardown_{j + 1:02d}" for j in sorted(edges[i])])
        for i in range(len(edges))
    ]


@st.composite
def dags(draw: st.DrawFn) -> list[dict[str, Any]]:
    size = draw(st.integers(min_value=2, max_value=12))
    edges = [draw(st.sets(st.integers(0, i - 1))) if i else set() for i in range(size)]
    return dag(edges)


def check(
    steps: list[dict[str, Any]], parts: list[dict[str, Any]] | None = None, findings: Any = ()
) -> list[str]:
    return checks.check_step_graph({"steps": steps}, {"parts": parts or []}, {"findings": list(findings)})


@pytest.mark.parametrize("name", CHAINS)
def test_example_chains_pass__req_4_4(name: str) -> None:
    graph, parts, safety = (load(name, kind) for kind in ("step_graph", "parts_list", "safety_report"))
    assert checks.check_step_graph(graph, parts, safety) == []


@given(dags())
def test_valid_order_passes__req_1_4(steps: list[dict[str, Any]]) -> None:
    assert check(steps) == []


@given(dags(), st.data())
def test_swapping_a_dependency_is_caught__req_1_3(steps: list[dict[str, Any]], data: st.DataObject) -> None:
    pairs = [
        (i, steps.index(next(s for s in steps if s["id"] == need)))
        for i, s in enumerate(steps)
        for need in s["depends_on"]
    ]
    if not pairs:
        return
    later, earlier = data.draw(st.sampled_from(pairs))
    swapped = copy.deepcopy(steps)
    swapped[later], swapped[earlier] = swapped[earlier], swapped[later]
    problems = check(swapped)
    assert any(steps[later]["id"] in p or steps[earlier]["id"] in p for p in problems)


@given(st.integers(min_value=2, max_value=12), st.data())
def test_a_cycle_is_caught__req_1_2(size: int, data: st.DataObject) -> None:
    steps = dag([{i - 1} if i else set() for i in range(size)])  # a chain: each step needs the one before
    start = data.draw(st.integers(0, size - 2))
    steps[start]["depends_on"].append(steps[size - 1]["id"])  # the first step now needs the last one
    problems = check(steps)
    assert any("loop" in p for p in problems)
    assert any(f"teardown_{n:02d}" in p for p in problems for n in range(start + 1, size + 1))


@given(dags(), st.text(alphabet="xyz", min_size=1, max_size=4))
def test_an_unknown_dependency_is_caught__req_1_1(steps: list[dict[str, Any]], name: str) -> None:
    steps[-1]["depends_on"].append(f"build_{name}")
    assert any(f"build_{name}" in p for p in check(steps))


def test_a_step_that_needs_itself_is_a_cycle__req_1_2() -> None:
    steps = dag([set(), set()])
    steps[0]["depends_on"].append(steps[0]["id"])
    assert any("loop" in p for p in check(steps))


def chain_parts(size: int) -> list[dict[str, Any]]:
    """part_0 is the outermost; part_i sits under part_0 .. part_i-1."""
    return [{"id": f"part_{i}", "access_path": [f"part_{j}" for j in range(i)]} for i in range(size)]


@given(st.integers(min_value=2, max_value=10))
def test_access_order_passes__req_2_3(size: int) -> None:
    assert check(dag([set()] * size), chain_parts(size)) == []


@given(st.integers(min_value=2, max_value=10), st.data())
def test_a_part_taken_out_too_early_is_caught__req_2_1(size: int, data: st.DataObject) -> None:
    steps = dag([set()] * size)
    inner = data.draw(st.integers(1, size - 1))
    outer = data.draw(st.integers(0, inner - 1))
    steps[inner]["anim"]["target"], steps[outer]["anim"]["target"] = f"part_{outer}", f"part_{inner}"
    problems = check(steps, chain_parts(size))
    assert any(steps[outer]["id"] in p and f"part_{outer}" in p for p in problems)


@given(st.integers(min_value=2, max_value=10), st.data())
def test_a_blocker_that_stays_is_caught__req_2_2(size: int, data: st.DataObject) -> None:
    steps = dag([set()] * size)
    stays = data.draw(st.integers(0, size - 2))
    steps[stays]["anim"] = {"target": f"part_{stays}", "type": "none"}
    assert any(f"part_{stays}" in p for p in check(steps, chain_parts(size)))


def test_an_empty_access_path_and_an_inventory_target_are_not_flagged__req_2_4() -> None:
    steps = [make_step(1, "inv_clock"), make_step(2, "part_0")]
    assert check(steps, [{"id": "part_0", "access_path": []}]) == []


def test_a_part_that_fades_out_comes_out_too__req_2_1_and_2_2() -> None:
    parts = chain_parts(2)
    early, late = make_step(1, "part_1"), make_step(2, "part_0")
    late["anim"] = {"target": "part_0", "type": "fade_out"}
    assert any("before" in p and "part_0" in p for p in check([early, late], parts))  # req 2.1
    late["anim"] = {"target": "part_0", "type": "none"}
    assert any("part_0" in p for p in check([early, late], parts))  # req 2.2: a blocker that stays
    early["anim"] = {"target": "part_1", "type": "fade_out"}
    late["anim"] = {"target": "part_0", "type": "translate", "vector_mm": [0, 0, 10]}
    assert any("part_1" in p for p in check([early, late], parts))


def finding(target: str, sentence: str = "Tape the cell.") -> dict[str, Any]:
    return {"target": target, "required_step": sentence}


@given(dags(), st.data())
def test_the_sentence_on_the_first_step_that_touches_the_part__req_3_1(
    steps: list[dict[str, Any]], data: st.DataObject
) -> None:
    index = data.draw(st.integers(0, len(steps) - 1))
    part = f"part_{index}"
    steps[index]["warnings"] = ["Tape the cell."]
    assert check(steps, findings=[finding(part)]) == []
    steps[index]["warnings"] = []
    assert any(steps[index]["id"] in p for p in check(steps, findings=[finding(part)]))


@given(st.integers(min_value=2, max_value=8))
def test_a_sentence_on_a_later_step_is_caught__req_3_1(size: int) -> None:
    steps = dag([set()] * size)
    steps[0]["parts"] = ["part_0", "shared"]
    steps[-1]["parts"] = ["shared"]
    steps[-1]["warnings"] = ["Tape the cell."]
    assert any(steps[0]["id"] in p for p in check(steps, findings=[finding("shared")]))


def test_untouched_parts_and_device_findings_are_not_flagged__req_3_2_and_3_3() -> None:
    steps = dag([set(), set()])
    assert check(steps, findings=[finding("nowhere"), finding("device")]) == []


@given(dags())
def test_the_check_does_not_change_its_input__req_4_2(steps: list[dict[str, Any]]) -> None:
    before = copy.deepcopy(steps)
    check(steps, chain_parts(len(steps)), [finding("part_0")])
    assert steps == before


def test_counterexample_demo_drive_with_two_steps_swapped__req_1_3() -> None:
    """The demo video's counterexample: the second step takes the lid out before the first has freed it."""
    graph, parts, safety = (load("hdd_demo", kind) for kind in ("step_graph", "parts_list", "safety_report"))
    assert checks.check_step_graph(graph, parts, safety) == []
    steps = graph["steps"]
    steps[0], steps[1] = steps[1], steps[0]
    problems = checks.check_step_graph(graph, parts, safety)
    assert problems
    assert any(steps[1]["id"] in p for p in problems)
    print("\n".join(problems))


def test_the_manual_model_raises_with_the_problems__req_4_3() -> None:
    from agents.manual import rules
    from agents.manual import run as manual_run

    names = ("parts_list", "chosen_build", "safety_report", "user_inventory")
    inputs = rules.Inputs(*(load("hdd_demo", name) for name in names))
    graph = load("hdd_demo", "step_graph")
    graph["steps"][0]["depends_on"] = ["teardown_02"]
    token = manual_run._INPUTS.set(inputs)
    try:
        with pytest.raises(ValueError, match="dependencies"):
            Manual.model_validate(graph)
    finally:
        manual_run._INPUTS.reset(token)
