"""Properties of the Modeler's rules over random plans (modeler spec, requirements 1 to 5)."""

import copy
import math
from typing import Any

import pytest
from hypothesis import assume, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents.modeler import rules

from .test_modeler import CHAINS, chain, inputs_of, part, problems, without

LIMITS = hypothesis_settings(max_examples=80, deadline=None)
SHAPES = {
    "box": ("x", "y", "z"),
    "plate": ("x", "y", "z"),
    "cylinder": ("diameter", "thickness"),
    "disc": ("diameter", "thickness"),
    "ring": ("diameter", "inner_diameter", "thickness"),
}
sizes = st.floats(min_value=0.5, max_value=200.0)
angles = st.one_of(
    st.sampled_from([0.0, 90.0, -90.0, 180.0, 270.0]), st.floats(min_value=-360.0, max_value=360.0)
)


def turn(vector: list[float], degrees: list[float]) -> list[float]:
    """Turn a point about X, then Y, then Z, one axis at a time (Blender's XYZ Euler), apart from the matrix
    that rules.rotation builds."""
    x, y, z = vector
    a, b, c = (math.radians(d) for d in degrees)
    y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
    x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)
    x, y = x * math.cos(c) - y * math.sin(c), x * math.sin(c) + y * math.cos(c)
    return [x, y, z]


def device_ids(artifacts: dict[str, Any]) -> list[str]:
    return [p["id"] for p in artifacts["scene_plan"]["parts"] if not rules.is_bench_item(p)]


def envelope_problem(artifacts: dict[str, Any], part_id: str) -> bool:
    return any(p.startswith(f"part {part_id!r} is more than 10% outside") for p in problems(artifacts))


@LIMITS
@given(
    name=st.sampled_from(CHAINS),
    at=st.integers(0, 30),
    shape=st.sampled_from(sorted(SHAPES)),
    dims=st.tuples(sizes, sizes, sizes),
    rotation=st.tuples(angles, angles, angles),
    spot=st.tuples(*[st.floats(min_value=-1.6, max_value=1.6)] * 3),
    parent=st.integers(-1, 30),
)
def test_a_device_part_is_in_the_envelope_exactly_when_its_turned_box_is__modeler_4_1_4_2(
    name, at, shape, dims, rotation, spot, parent
):
    """A part of any shape, size, turn and place, with any parent, is reported iff one corner of its own box,
    turned and moved to its position, is more than 10% of the envelope's size outside the envelope."""
    artifacts = chain(name)
    w, h, d = rules.envelope(artifacts["verified_product"], None)  # type: ignore[misc]
    chosen = part(artifacts, device_ids(artifacts)[at % len(device_ids(artifacts))])
    keys = SHAPES[shape]
    chosen["shape"] = shape
    chosen["dims"] = dict(zip(keys, dims, strict=False))
    if shape == "ring":
        chosen["dims"]["inner_diameter"] = chosen["dims"]["diameter"] / 2
    chosen["position"] = [spot[0] * w, spot[1] * h, spot[2] * d]
    chosen["rotation_deg"] = list(rotation)
    chosen.pop("pieces", None)
    chosen.pop("parent", None)
    others = [
        p["id"] for p in artifacts["scene_plan"]["parts"] if p["id"] != chosen["id"] and not p.get("parent")
    ]
    if 0 <= parent < len(others):
        chosen["parent"] = others[parent]  # a top-level part cannot be a descendant of the chosen one
    size = chosen["dims"]
    half = (
        [size["x"] / 2, size["y"] / 2, size["z"] / 2]
        if shape in ("box", "plate")
        else [size["diameter"] / 2, size["diameter"] / 2, size["thickness"] / 2]
    )
    corners = [
        [
            p + q
            for p, q in zip(
                chosen["position"], turn([sx * half[0], sy * half[1], sz * half[2]], rotation), strict=True
            )
        ]
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]
    # The margin is 10% of the envelope's whole size on each side.
    low, high = (
        (-w / 2 - 0.1 * w, -h / 2 - 0.1 * h, -0.1 * d),
        (w / 2 + 0.1 * w, h / 2 + 0.1 * h, d + 0.1 * d),
    )
    edges = [corner[i] - low[i] for corner in corners for i in range(3)] + [
        high[i] - corner[i] for corner in corners for i in range(3)
    ]
    assume(all(abs(edge) > 1e-6 for edge in edges))
    assert envelope_problem(artifacts, chosen["id"]) is any(edge < 0 for edge in edges)


@LIMITS
@given(
    name=st.sampled_from(CHAINS),
    at=st.integers(0, 30),
    turns=st.sampled_from([0, 90, 180, 270]),
    axis=st.integers(0, 2),
)
def test_a_quarter_turn_swaps_the_extents_of_the_box_exactly__modeler_4_1(name, at, turns, axis):
    artifacts = chain(name)
    shaped = [p for p in artifacts["scene_plan"]["parts"] if p["shape"] != "cached_asset"]
    chosen = copy.deepcopy(shaped[at % len(shaped)])
    chosen["rotation_deg"] = [0.0, 0.0, 0.0]
    base = rules.bounding_box(chosen)
    extent = [base["max"][i] - base["min"][i] for i in range(3)]
    chosen["rotation_deg"][axis] = float(turns)
    box = rules.bounding_box(chosen)
    assert [(box["min"][i] + box["max"][i]) / 2 for i in range(3)] == pytest.approx(
        chosen["position"], abs=1e-9
    )
    swapped = list(extent)
    if turns % 180:
        first, second = [i for i in range(3) if i != axis]
        swapped[first], swapped[second] = extent[second], extent[first]
    assert [box["max"][i] - box["min"][i] for i in range(3)] == pytest.approx(swapped, abs=1e-9)


@LIMITS
@given(
    own=st.one_of(st.none(), st.tuples(sizes, sizes, sizes)),
    table=st.one_of(st.none(), st.tuples(sizes, sizes, sizes)),
)
def test_the_envelope_is_the_products_then_the_tables_then_none__modeler_4_4(own, table):
    product = {"product": {"dimensions_mm": dict(zip("whd", own, strict=True))}} if own else {"product": {}}
    dimensions = {"envelope": dict(zip("xyz", table, strict=True))} if table else {}
    assert rules.envelope(product, dimensions or None) == (own or table)


@LIMITS
@given(
    name=st.sampled_from(CHAINS),
    at=st.integers(0, 60),
    key=st.sampled_from(rules.SIZE_KEYS),
    factor=st.floats(min_value=0.05, max_value=20.0),
)
def test_a_part_the_table_lists_keeps_its_sizes_unchanged__modeler_3_2(name, at, key, factor):
    artifacts = chain(name)
    inputs = inputs_of(artifacts)
    table = inputs.dimensions
    assert table is not None  # every example chain names a dimension table
    listed = [
        p
        for p in artifacts["scene_plan"]["parts"]
        if p["shape"] != "cached_asset"
        and (entry := rules.table_entry(table, p["id"])) is not None
        and key in entry
        and key in p["dims"]
    ]
    assume(listed)
    chosen = listed[at % len(listed)]
    assume(abs(factor - 1) > 1e-6)
    chosen["dims"][key] *= factor
    found = rules.problems(artifacts["scene_plan"], inputs)
    assert found
    if not rules.problems(artifacts["scene_plan"]):  # no rule that reads the plan alone speaks first
        assert any(p.startswith(f"part {chosen['id']!r}: dims {key} is") for p in found)


@LIMITS
@given(name=st.sampled_from(CHAINS), data=st.data())
def test_a_part_the_plan_must_hold_is_reported_when_it_is_missing__modeler_1_1_1_2_2_2(name, data):
    artifacts = chain(name)
    need = rules.needs(artifacts["parts_list"], artifacts["step_graph"])
    required = [*need.device, *need.inventory, *need.tools]
    present = {p["id"] for p in artifacts["scene_plan"]["parts"]}
    chosen = data.draw(st.sampled_from([r for r in required if r in present]))
    assert any(f"{chosen!r}" in p for p in problems(without(artifacts, chosen)))


@LIMITS
@given(name=st.sampled_from(CHAINS), data=st.data())
def test_a_static_context_part_may_always_be_left_out__modeler_1_3(name, data):
    artifacts = chain(name)
    used = {i for s in artifacts["step_graph"]["steps"] for i in rules.step_ids(s)}
    context = [
        p["id"]
        for p in artifacts["scene_plan"]["parts"]
        if p["id"] not in used and not p["id"].startswith("inv_") and p["id"] not in rules.TOOL_PARTS
    ]
    assume(context)
    chosen = data.draw(st.sampled_from(context))
    plan = artifacts["scene_plan"]
    plan["parts"] = [p for p in plan["parts"] if p["id"] != chosen and p.get("parent") != chosen]
    assert problems(artifacts) == []


@LIMITS
@given(name=st.sampled_from(CHAINS), at=st.integers(0, 60), data=st.data())
def test_a_shape_without_a_size_it_reads_is_reported__modeler_3_1(name, at, data):
    artifacts = chain(name)
    shaped = [p for p in artifacts["scene_plan"]["parts"] if p["shape"] != "cached_asset"]
    chosen = shaped[at % len(shaped)]
    key = data.draw(st.sampled_from(SHAPES[chosen["shape"]]))
    del chosen["dims"][key]
    assert f"part {chosen['id']!r}: shape {chosen['shape']!r} needs {key!r} in its dims" in rules.problems(
        artifacts["scene_plan"]
    )


@LIMITS
@given(
    x=sizes,
    y=sizes,
    radius=st.floats(min_value=0.01, max_value=150.0),
    shape=st.sampled_from(["box", "plate", "cylinder", "disc"]),
)
def test_a_corner_radius_is_for_a_box_and_at_most_half_its_shorter_side__modeler_3_4(x, y, radius, shape):
    dims = {"x": x, "y": y, "z": 1.0} if shape in ("box", "plate") else {"diameter": x, "thickness": 1.0}
    plan = {
        "parts": [
            {"id": "a", "shape": shape, "dims": dims | {"corner_radius": radius}, "position": [0, 0, 0]}
        ]
    }
    flagged = bool(rules.problems(plan))
    assume(shape not in ("box", "plate") or abs(radius - min(x, y) / 2) > 1e-6)
    assert flagged is (shape not in ("box", "plate") or radius > min(x, y) / 2)


@LIMITS
@given(
    room=st.tuples(sizes, sizes, sizes),
    piece=st.tuples(
        st.floats(min_value=0.1, max_value=1.0),
        st.floats(min_value=0.1, max_value=1.0),
        st.floats(min_value=0.1, max_value=1.0),
    ),
    at=st.tuples(*[st.floats(min_value=-1.0, max_value=1.0)] * 3),
)
def test_a_piece_is_inside_its_part_exactly_when_its_box_is__modeler_3_5(room, piece, at):
    """The piece is a box of `piece` times the part's size, centred at `at` times the part's half size."""
    size = list(room)
    dims = {"x": piece[0] * size[0], "y": piece[1] * size[1], "z": piece[2] * size[2]}
    offset = [at[i] * size[i] / 2 for i in range(3)]
    plan = {
        "parts": [
            {
                "id": "a",
                "shape": "box",
                "dims": dict(zip("xyz", size, strict=True)),
                "position": [0, 0, 0],
                "pieces": [{"shape": "box", "dims": dims, "offset": offset}],
            }
        ]
    }
    over = max(abs(offset[i]) + dims["xyz"[i]] / 2 - size[i] / 2 for i in range(3))
    assume(abs(over - 0.01) > 1e-6)
    assert bool(rules.problems(plan)) is (over > 0.01)


@LIMITS
@given(size=st.integers(2, 6), data=st.data())
def test_a_parent_must_exist_and_a_cycle_is_never_allowed__modeler_5_3(size, data):
    ids = [f"p{n}" for n in range(size)]
    parts = [{"id": i, "shape": "box", "dims": {"x": 1, "y": 1, "z": 1}, "position": [0, 0, 0]} for i in ids]
    for n in range(1, size):  # a tree: each part hangs on an earlier one
        parts[n]["parent"] = ids[data.draw(st.integers(0, n - 1))]
    assert rules.problems({"parts": copy.deepcopy(parts)}) == []
    # Every part descends from p0, so p0 hung on any of them closes a loop.
    parts[0]["parent"] = data.draw(st.sampled_from(ids[1:]))
    assert any("is its own ancestor" in p for p in rules.problems({"parts": parts}))
    parts[0]["parent"] = "ghost"
    assert "parent 'ghost' of part 'p0' is not in the plan" in rules.problems({"parts": parts})


spots = st.floats(min_value=-50, max_value=50)
maybe_size = st.one_of(st.none(), st.floats(min_value=0.01, max_value=300.0))
model_dims = st.fixed_dictionaries(
    {key: maybe_size for key in ("x", "y", "z", "diameter", "inner_diameter", "thickness", "corner_radius")}
)
model_parts = st.fixed_dictionaries(
    {
        "id": st.sampled_from(["a", "b", "Lid", "inv_x", "spudger", "torx_screwdriver", "x" * 70]),
        "shape": st.sampled_from(["box", "plate", "cylinder", "disc", "ring", "cached_asset"]),
        "position": st.tuples(*[st.floats(min_value=-500, max_value=500)] * 3).map(list),
        "material": st.just("steel"),
        "dims": st.one_of(st.none(), model_dims),
        "asset_ref": st.one_of(st.none(), st.sampled_from(["spudger", "crowbar"])),
        "rotation_deg": st.one_of(st.none(), st.tuples(*[angles] * 3).map(list)),
        "parent": st.one_of(st.none(), st.sampled_from(["a", "b", "ghost"])),
        "pieces": st.one_of(
            st.none(),
            st.lists(
                st.fixed_dictionaries(
                    {
                        "shape": st.sampled_from(sorted(SHAPES)),
                        "dims": model_dims,
                        "offset": st.one_of(st.none(), st.tuples(*[spots] * 3).map(list)),
                    }
                ),
                min_size=1,
                max_size=3,
            ),
        ),
    }
)


@LIMITS
@given(parts=st.lists(model_parts, min_size=1, max_size=5), name=st.sampled_from(CHAINS))
def test_the_rules_answer_every_plan_the_model_can_write_with_text__modeler_6_1(parts, name):
    """The generated model lets most fields be null. A rule that raised instead of returning text would end
    the stage in a crash and skip the repair retry, because the validator turns only a ValueError into one."""
    plan = {"units": "mm", "parts": parts, "export": {"glb": True}}
    found = rules.problems(plan, inputs_of(chain(name)))
    assert all(isinstance(each, str) for each in found)
    rules.problems(plan)
    rules.tidy(plan)
