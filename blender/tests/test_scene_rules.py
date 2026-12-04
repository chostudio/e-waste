"""The worker's rules that need no Blender (docs/kiro-inputs/bpy-worker.md, requirements 4, 5 and 8).

Run from blender/: uv run --with pytest --with hypothesis pytest tests/test_scene_rules.py
"""

import json
import math
from pathlib import Path

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from scene_rules import (
    CAMERA_OFFSETS_MM,
    PlanError,
    build_manifest,
    camera_presets,
    check_envelope,
    check_parents,
    check_shapes,
    check_unique_ids,
    envelope_of,
    explode_vectors,
)

# The first folder above this file that holds schemas/: the repo root, also when the tests run from a copy.
REPO = next(folder for folder in Path(__file__).resolve().parents if (folder / "schemas").is_dir())
EXAMPLE = REPO / "schemas" / "examples" / "hdd_demo"
PLAN = json.loads((EXAMPLE / "scene_plan.json").read_text())
STEPS = json.loads((EXAMPLE / "step_graph.json").read_text())["steps"]
HAND_WRITTEN = json.loads((EXAMPLE / "model_manifest.json").read_text())
HAND_BOXES = {part["id"]: part["bbox_mm"] for part in HAND_WRITTEN["parts"]}


def part(part_id: str, shape: str = "box", parent: str | None = None) -> dict:
    return {"id": part_id, "shape": shape, "parent": parent}


def box(centre=(0.0, 0.0, 0.0), half=(1.0, 1.0, 1.0)) -> dict:
    return {
        "min": [c - h for c, h in zip(centre, half, strict=True)],
        "max": [c + h for c, h in zip(centre, half, strict=True)],
    }


def step(
    step_id: str, phase: str, target: str, vector=None, focus: str | None = None, angle: str = "close"
) -> dict:
    anim = (
        {"target": target, "type": "translate", "vector_mm": list(vector)}
        if vector
        else {"target": target, "type": "none"}
    )
    return {"id": step_id, "phase": phase, "anim": anim, "camera": {"focus": focus or target, "angle": angle}}


# The example chain: its manifest was written by hand, so it is an independent answer to compare with.


def test_the_demo_chain_gives_the_steps_and_cameras_of_the_hand_written_manifest__modeler_13_1():
    files = {"glb_key": "model.glb", "exploded_glb_key": None, "usdz_key": None, "thumbnail_key": None}
    built = build_manifest(PLAN["parts"], STEPS, HAND_BOXES, files, [])
    assert built["steps"] == HAND_WRITTEN["steps"]
    assert set(built["cameras"]) == set(HAND_WRITTEN["cameras"])
    for name, preset in HAND_WRITTEN["cameras"].items():
        assert built["cameras"][name]["position"] == pytest.approx(preset["position"], abs=1e-3), name
        assert built["cameras"][name]["target"] == pytest.approx(preset["target"], abs=1e-3), name


def test_the_demo_chain_gives_the_explode_vectors_of_the_hand_written_manifest__modeler_12_3():
    vectors = explode_vectors(PLAN["parts"], STEPS)
    for hand in HAND_WRITTEN["parts"]:
        assert vectors[hand["id"]] == pytest.approx(hand["explode_vector"], abs=1e-4), hand["id"]


def test_every_part_appears_once_in_the_manifest_in_plan_order__modeler_12_1():
    files = {"glb_key": "model.glb"}
    built = build_manifest(PLAN["parts"], STEPS, HAND_BOXES, files, [{"asset": "a", "license": "CC0"}])
    assert [entry["id"] for entry in built["parts"]] == [entry["id"] for entry in PLAN["parts"]]
    assert all(entry["node_name"] == entry["id"] for entry in built["parts"])
    assert (built["glb_key"], built["attribution"]) == ("model.glb", [{"asset": "a", "license": "CC0"}])


# Ids and parents


def test_a_repeated_id_is_refused_by_name__modeler_9_6():
    with pytest.raises(PlanError) as caught:
        check_unique_ids([part("lid"), part("pcb"), part("lid")])
    assert caught.value.as_json() == {
        "error": "part id 'lid' appears more than once in the scene plan",
        "part": "lid",
    }


def test_distinct_ids_pass__modeler_9_6():
    check_unique_ids([part("lid"), part("pcb")])


def test_a_parent_that_is_not_in_the_plan_is_refused__modeler_9_6():
    with pytest.raises(PlanError) as caught:
        check_parents([part("lid"), part("clip", parent="hinge")])
    assert caught.value.part == "clip"


def test_a_part_that_is_its_own_ancestor_is_refused__modeler_9_6():
    with pytest.raises(PlanError) as caught:
        check_parents([part("a", parent="b"), part("b", parent="a")])
    assert caught.value.part == "a"


def test_a_chain_of_parents_passes__modeler_9_6():
    check_parents([part("a"), part("b", parent="a"), part("c", parent="b")])


# The envelope

sizes = st.floats(min_value=5, max_value=400, allow_nan=False)
envelopes = st.tuples(sizes, sizes, sizes)
fractions = st.floats(min_value=0, max_value=1)
far = st.floats(min_value=-5000, max_value=5000, allow_nan=False)


def test_the_products_own_dimensions_come_first__modeler_16_2():
    product = {"product": {"dimensions_mm": {"w": 147.0, "h": 101.6, "d": 26.1}}}
    assert envelope_of(product, {"envelope": {"x": 1, "y": 2, "z": 3}}) == (147.0, 101.6, 26.1)


@pytest.mark.parametrize("product", [{}, {"product": None}, {"product": {"brand": "WD"}}])
def test_the_dimension_table_is_the_fallback__modeler_16_2(product):
    assert envelope_of(product, {"envelope": {"x": 147.0, "y": 101.6, "z": 26.1}}) == (147.0, 101.6, 26.1)
    assert envelope_of(product, None) is None
    assert envelope_of(product, {"parts": {}}) is None


@given(
    envelope=envelopes,
    at=st.tuples(fractions, fractions, fractions),
    fill=st.tuples(fractions, fractions, fractions),
)
def test_a_part_inside_the_envelope_passes__modeler_16_1(envelope, at, fill):
    w, h, d = envelope
    low, size = (-w / 2, -h / 2, 0.0), (w, h, d)
    lo = [low[i] + at[i] * size[i] for i in range(3)]
    hi = [lo[i] + fill[i] * (low[i] + size[i] - lo[i]) for i in range(3)]
    check_envelope([part("pcb")], {"pcb": {"min": lo, "max": hi}}, envelope)


@given(
    envelope=envelopes,
    axis=st.integers(0, 2),
    beyond=st.floats(min_value=0.11, max_value=5),
    high_side=st.booleans(),
)
def test_a_device_part_more_than_a_tenth_outside_is_refused_by_name__modeler_16_1(
    envelope, axis, beyond, high_side
):
    w, h, d = envelope
    lo, hi = [-w / 2, -h / 2, 0.0], [w / 2, h / 2, d]
    reach = beyond * envelope[axis]
    if high_side:
        hi[axis] += reach
    else:
        lo[axis] -= reach
    with pytest.raises(PlanError) as caught:
        check_envelope(
            [part("lid"), part("pcb")], {"lid": box(half=(0, 0, 0)), "pcb": {"min": lo, "max": hi}}, envelope
        )
    assert caught.value.part == "pcb"


@given(
    envelope=envelopes,
    axis=st.integers(0, 2),
    within=st.floats(min_value=0, max_value=0.09),
    high_side=st.booleans(),
)
def test_less_than_a_tenth_outside_is_allowed__modeler_16_1(envelope, axis, within, high_side):
    w, h, d = envelope
    lo, hi = [-w / 2, -h / 2, 0.0], [w / 2, h / 2, d]
    if high_side:
        hi[axis] += within * envelope[axis]
    else:
        lo[axis] -= within * envelope[axis]
    check_envelope([part("pcb")], {"pcb": {"min": lo, "max": hi}}, envelope)


@given(envelope=envelopes, centre=st.tuples(far, far, far))
def test_a_tool_or_a_build_extra_is_never_refused_wherever_it_sits__modeler_16_1(envelope, centre):
    parts = [part("torx_screwdriver", shape="cached_asset"), part("inv_clock_hands")]
    check_envelope(parts, {"torx_screwdriver": box(centre), "inv_clock_hands": box(centre)}, envelope)


# Explode vectors

components = st.floats(min_value=-500, max_value=500, allow_nan=False)
moves = st.tuples(components, components, components)


@given(first=moves, later=moves, build=moves)
def test_a_parts_vector_is_the_unit_of_its_first_teardown_translate__modeler_12_3(first, later, build):
    length = math.sqrt(sum(v * v for v in first))
    assume(length > 1e-3)
    steps = [
        step("b0", "build", "lid", build),
        step("t1", "teardown", "lid"),
        step("t2", "teardown", "lid", first),
        step("t3", "teardown", "lid", later),
    ]
    vector = explode_vectors([part("lid")], steps)["lid"]
    assert vector == pytest.approx([v / length for v in first], abs=1e-4)
    assert math.sqrt(sum(v * v for v in vector)) == pytest.approx(1.0, abs=1e-3)


def test_a_part_removed_earlier_explodes_farther__modeler_12_4():
    """Parts that leave the same way would rise together and still cover each other. The length of a vector
    is the part's place in the teardown order: 1 for the first part out, 1/n for the last of n."""
    parts = [part("base"), part("platter"), part("lid"), part("clamp"), part("spudger", shape="cached_asset")]
    steps = [
        step("t1", "teardown", "lid"),
        step("t2", "teardown", "lid", (0, 0, 100)),
        step("t3", "teardown", "clamp", (0, 0, 30)),
        step("t4", "teardown", "lid", (50, 0, 0)),
        step("t5", "teardown", "platter", (0, 40, 0)),
        step("b1", "build", "base", (0, 0, 10)),
    ]
    vectors = explode_vectors(parts, steps)
    assert vectors["lid"] == pytest.approx([0, 0, 1.0], abs=1e-4)
    assert vectors["clamp"] == pytest.approx([0, 0, 2 / 3], abs=1e-4)
    assert vectors["platter"] == pytest.approx([0, 1 / 3, 0], abs=1e-4)
    assert vectors["base"] == vectors["spudger"] == [0.0, 0.0, 0.0]


@given(vectors=st.lists(moves, min_size=1, max_size=8))
def test_explode_lengths_fall_evenly_from_one_in_teardown_order__modeler_12_4(vectors):
    assume(all(math.sqrt(sum(v * v for v in vector)) > 1e-3 for vector in vectors))
    ids = [f"part_{index}" for index in range(len(vectors))]
    steps = [step(f"t{index}", "teardown", ids[index], vector) for index, vector in enumerate(vectors)]
    # The plan lists the parts in another order than the steps take them out.
    made = explode_vectors([part(part_id) for part_id in reversed(ids)], steps)
    lengths = [math.sqrt(sum(v * v for v in made[part_id])) for part_id in ids]
    expected = [(len(ids) - index) / len(ids) for index in range(len(ids))]
    assert lengths == pytest.approx(expected, abs=1e-3)


def test_a_teardown_translate_of_no_length_counts_as_no_move__modeler_12_3():
    steps = [step("t1", "teardown", "lid", (0, 0, 0)), step("t2", "teardown", "clamp", (0, 0, 5))]
    vectors = explode_vectors([part("lid"), part("clamp")], steps)
    assert vectors == {"lid": [0.0, 0.0, 0.0], "clamp": [0.0, 0.0, 1.0]}
    # A later step that does move the part gives it its place in the order: the clamp left first.
    steps.append(step("t3", "teardown", "lid", (0, 0, 100)))
    vectors = explode_vectors([part("lid"), part("clamp")], steps)
    assert vectors == {"lid": [0.0, 0.0, 0.5], "clamp": [0.0, 0.0, 1.0]}


def test_a_child_ends_at_its_own_place_in_the_order_whatever_its_parent_does__modeler_12_5():
    """The viewer and the exploded files add a parent's offset to its child's. So a child's own vector is
    what is left after its parent's travel; else a child taken out late would pass parts taken out earlier."""
    parts = [part("lid"), part("arm"), part("block", parent="arm"), part("label", parent="lid")]
    steps = [
        step("t1", "teardown", "lid", (0, 0, 100)),
        step("t2", "teardown", "block", (0, 0, 10)),
        step("t3", "teardown", "arm", (30, 0, 0)),
    ]
    vectors = explode_vectors(parts, steps)
    assert vectors["lid"] == pytest.approx([0, 0, 1.0], abs=1e-4)
    assert vectors["arm"] == pytest.approx([1 / 3, 0, 0], abs=1e-4)
    # The block's place in the order is second of three, straight up; its parent takes it a third sideways.
    travelled = [own + parent for own, parent in zip(vectors["block"], vectors["arm"], strict=True)]
    assert travelled == pytest.approx([0, 0, 2 / 3], abs=1e-4)
    # A detail that no step moves has no vector of its own and rides with its parent.
    assert vectors["label"] == [0.0, 0.0, 0.0]


@given(move=moves)
def test_bench_items_and_parts_no_teardown_step_translates_stay_put__modeler_12_2(move):
    parts = [part("torx_screwdriver", shape="cached_asset"), part("inv_washer"), part("base"), part("pcb")]
    steps = [
        step("t1", "teardown", "torx_screwdriver", move),
        step("t2", "teardown", "inv_washer", move),
        step("t3", "teardown", "pcb"),
        step("b1", "build", "pcb", move),
    ]
    assert set(map(tuple, explode_vectors(parts, steps).values())) == {(0.0, 0.0, 0.0)}


# Cameras


def test_a_teardown_step_looks_at_the_part_before_it_moves_and_a_build_step_after__modeler_13_2():
    parts, boxes = [part("lid")], {"lid": box(centre=(10, 20, 30))}
    steps = [
        step("t1", "teardown", "lid", (0, 0, 100), angle="top"),
        step("b1", "build", "lid", (5, -150, -90), angle="front"),
    ]
    steps_out, cameras = camera_presets(parts, steps, boxes)
    assert [(s["id"], s["camera"]) for s in steps_out] == [("t1", "top_lid"), ("b1", "build_front_lid")]
    assert steps_out[0]["anim"] == steps[0]["anim"]
    assert cameras["top_lid"] == {"position": [10.0, 0.0, 260.0], "target": [10.0, 20.0, 30.0]}
    assert cameras["build_front_lid"] == {"position": [15.0, -350.0, 70.0], "target": [15.0, -130.0, 40.0]}


def test_a_child_is_looked_at_where_its_parent_carried_it__modeler_13_2():
    parts = [part("arm"), part("flex", parent="arm")]
    boxes = {"arm": box(centre=(40, 30, 18)), "flex": box(centre=(60, 30, 7))}
    steps = [step("t1", "teardown", "arm", (25, 20, 30)), step("t2", "teardown", "flex", (0, 0, 5))]
    _, cameras = camera_presets(parts, steps, boxes)
    assert cameras["close_flex"]["target"] == [85.0, 50.0, 37.0]
    assert cameras["close_arm"]["target"] == [40.0, 30.0, 18.0]


def test_the_same_view_of_a_part_that_has_moved_gets_its_own_preset__modeler_13_2():
    parts, boxes = [part("lid")], {"lid": box()}
    steps = [
        step("b1", "build", "lid", (0, 0, 10)),
        step("b2", "build", "lid"),
        step("b3", "build", "lid", (0, 0, 10)),
    ]
    steps_out, cameras = camera_presets(parts, steps, boxes)
    assert [s["camera"] for s in steps_out] == ["build_close_lid", "build_close_lid", "build_close_lid_b3"]
    assert cameras["build_close_lid"]["target"] == [0.0, 0.0, 10.0]
    assert cameras["build_close_lid_b3"]["target"] == [0.0, 0.0, 20.0]


@pytest.mark.parametrize("angle", sorted(CAMERA_OFFSETS_MM))
def test_every_camera_angle_of_the_step_graph_has_a_place_to_stand__modeler_13_3(angle):
    _, cameras = camera_presets([part("lid")], [step("t1", "teardown", "lid", angle=angle)], {"lid": box()})
    assert cameras[f"{angle}_lid"]["position"] == list(CAMERA_OFFSETS_MM[angle])


def test_the_step_graph_schema_and_the_worker_know_the_same_angles__modeler_13_3():
    schema = json.loads((REPO / "schemas" / "step_graph.schema.json").read_text())
    angles = schema["properties"]["steps"]["items"]["properties"]["camera"]["properties"]["angle"]["enum"]
    assert sorted(angles) == sorted(CAMERA_OFFSETS_MM)


@pytest.mark.parametrize(("target", "focus"), [("ghost", "lid"), ("lid", "ghost")])
def test_a_step_about_a_part_the_plan_lacks_is_refused_by_name__modeler_13_3(target, focus):
    with pytest.raises(PlanError) as caught:
        camera_presets([part("lid")], [step("t1", "teardown", target, focus=focus)], {"lid": box()})
    assert caught.value.part == "ghost"


# ---------------------------------------------------------------------------------------------------------
# Pieces and rounded corners


def arm(pieces=None, **dims) -> dict:
    made = {
        "id": "head_arm",
        "shape": "box",
        "dims": {"x": 60, "y": 12, "z": 3} | dims,
        "position": [0, 0, 0],
    }
    return made | ({"pieces": pieces} if pieces else {})


def test_pieces_that_fill_their_parts_box_pass__modeler_9_5():
    check_shapes(
        [
            arm(
                [
                    {"shape": "cylinder", "dims": {"diameter": 12, "thickness": 3}, "offset": [24, 0, 0]},
                    {
                        "shape": "box",
                        "dims": {"x": 48, "y": 7, "z": 2, "corner_radius": 3.5},
                        "offset": [-6, 0, 0],
                    },
                ]
            )
        ]
    )
    check_shapes(PLAN["parts"])


@pytest.mark.parametrize(
    ("piece", "over"),
    [
        ({"shape": "box", "dims": {"x": 48, "y": 7, "z": 2}, "offset": [-7, 0, 0]}, "1.0 mm"),  # past the end
        ({"shape": "cylinder", "dims": {"diameter": 13, "thickness": 3}}, "0.5 mm"),  # wider than the arm
        ({"shape": "box", "dims": {"x": 10, "y": 7, "z": 2}, "offset": [0, 0, 1]}, "0.5 mm"),  # above it
    ],
)
def test_a_piece_outside_its_parts_own_box_stops_the_plan__modeler_9_5(piece, over):
    with pytest.raises(PlanError, match=rf"'head_arm' piece 1 reaches {over} outside") as refused:
        check_shapes([arm([piece])])
    assert refused.value.part == "head_arm"


def test_a_corner_radius_needs_a_box_wide_enough_for_it__modeler_9_4():
    check_shapes([arm(corner_radius=6)])  # exactly half the 12 mm side: a fully round end
    with pytest.raises(PlanError, match="corner_radius 6.5 needs a box or plate at least 13.0 mm wide"):
        check_shapes([arm(corner_radius=6.5)])
    disc = {"id": "hub", "shape": "cylinder", "dims": {"diameter": 25, "thickness": 12, "corner_radius": 2}}
    with pytest.raises(PlanError, match="'hub': corner_radius 2 needs a box or plate"):
        check_shapes([disc | {"position": [0, 0, 0]}])


def test_a_piece_without_a_size_it_reads_and_pieces_on_an_asset_stop_the_plan__modeler_9_5():
    with pytest.raises(PlanError, match="'head_arm': a shape needs 'thickness' in its dims"):
        check_shapes([arm([{"shape": "cylinder", "dims": {"diameter": 12}}])])
    tool = {"id": "spudger", "shape": "cached_asset", "asset_ref": "spudger", "position": [0, 0, 0]}
    with pytest.raises(PlanError, match="'spudger' is a cached asset and cannot have pieces"):
        check_shapes([tool | {"pieces": [{"shape": "box", "dims": {"x": 1, "y": 1, "z": 1}}]}])


# ---------------------------------------------------------------------------------------------------------
# Explode vectors over any tree of parents (modeler spec, requirements 12.2 to 12.5)


@st.composite
def teardowns(draw):
    """Parts in a random forest, some of them tools or build extras, and teardown translates of any parts in
    any order. Returns (parts, steps)."""
    parts = []
    for index in range(draw(st.integers(1, 9))):
        kind = draw(st.sampled_from(["device", "device", "device", "tool", "extra"]))
        made = part({"device": f"part_{index}", "tool": f"tool_{index}", "extra": f"inv_{index}"}[kind])
        if kind == "tool":
            made["shape"] = "cached_asset"
        made["parent"] = draw(st.sampled_from([None, *(p["id"] for p in parts)]))
        parts.append(made)
    targets = draw(st.lists(st.sampled_from([p["id"] for p in parts]), max_size=12))
    return parts, [step(f"t{n}", "teardown", target, draw(moves)) for n, target in enumerate(targets)]


@given(case=teardowns())
def test_a_parts_place_in_the_order_is_its_own_vector_plus_its_ancestors__modeler_12_2_to_12_5(case):
    parts, steps = case
    assume(all(math.sqrt(sum(v * v for v in s["anim"]["vector_mm"])) > 1e-2 for s in steps))
    vectors = explode_vectors(parts, steps)
    parent = {p["id"]: p["parent"] for p in parts}
    first = {}  # the first teardown translate of each device part, in the order of the steps
    for each in steps:
        if each["anim"]["target"].startswith("part_"):
            first.setdefault(each["anim"]["target"], each["anim"]["vector_mm"])
    # Requirement 12.2: only a device part that a teardown step translates has a vector of its own.
    assert {part_id for part_id, vector in vectors.items() if any(vector)} <= set(first)
    for place, (part_id, move) in enumerate(first.items()):
        travelled, current = [0.0, 0.0, 0.0], part_id
        while current:  # the viewer and the exploded files add each ancestor's own vector to its child's
            travelled = [a + b for a, b in zip(travelled, vectors[current], strict=True)]
            current = parent[current]
        length = math.sqrt(sum(v * v for v in move))
        share = (len(first) - place) / len(first)  # requirements 12.3 and 12.4
        assert travelled == pytest.approx([share * v / length for v in move], abs=1e-3)
