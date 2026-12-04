"""The fit of a plan's parts, in millimetres (blender/fit.py). Needs no Blender.

Run from blender/: uv run --no-project --with pytest pytest tests/test_fit.py
"""

import json
from pathlib import Path

import pytest

from fit import clash_mm, fit_report, overhang_mm, solid

REPO = next(folder for folder in Path(__file__).resolve().parents if (folder / "schemas").is_dir())
EXAMPLES = REPO / "schemas" / "examples"

# What a plan may show without anyone seeing it: a screw head or a label standing on the lid, a screw
# seated in the surface under it.
OVERHANG_LIMIT_MM = 0.5
CLASH_LIMIT_MM = 0.1


def box(part_id, size, at, turn=0, parent=None):
    part = {
        "id": part_id,
        "shape": "box",
        "dims": dict(zip("xyz", size, strict=True)),
        "position": list(at),
        "rotation_deg": [0, 0, turn],
    }
    return part | ({"parent": parent} if parent else {})


def disc(part_id, diameter, thickness, at, inner=None):
    dims = {"diameter": diameter, "thickness": thickness} | ({"inner_diameter": inner} if inner else {})
    return {"id": part_id, "shape": "ring" if inner else "cylinder", "dims": dims, "position": list(at)}


def test_a_part_inside_the_envelope_has_no_overhang__modeler_19_1():
    assert overhang_mm(solid(box("pcb", (100, 70, 1.6), (10, 0, 0.8))), (147, 101.6, 26.1)) == 0


def test_overhang_is_the_furthest_reach_outside_on_any_axis__modeler_19_1():
    lid = solid(box("lid", (150, 101.6, 2), (0, 0, 26)))  # 1.5 mm past each side, 0.9 mm past the top
    assert overhang_mm(lid, (147, 101.6, 26.1)) == pytest.approx(1.5)


def test_a_turned_box_is_measured_where_it_really_is__modeler_19_1():
    # 60 x 12 lying along X fits a 70 mm wide device; turned a quarter it is 60 mm long across a 50 mm depth.
    assert overhang_mm(solid(box("arm", (60, 12, 3), (0, 0, 5))), (70, 50, 10)) == 0
    assert overhang_mm(solid(box("arm", (60, 12, 3), (0, 0, 5), turn=90)), (70, 50, 10)) == pytest.approx(5)


def test_two_boxes_that_only_touch_do_not_clash__modeler_19_1():
    base, board = box("base", (100, 100, 3), (0, 0, 3.1)), box("pcb", (100, 70, 1.6), (0, 0, 0.8))
    assert clash_mm(solid(base), solid(board)) == 0


def test_a_clash_is_as_deep_as_the_shortest_way_out__modeler_19_1():
    wall, arm = box("wall", (2, 100, 20), (50, 0, 10)), box("arm", (60, 12, 3), (20, 0, 10))
    assert clash_mm(solid(wall), solid(arm)) == pytest.approx(1.0)  # the arm ends 1 mm inside the wall


def test_a_turned_box_clashes_only_where_its_corner_reaches__modeler_19_1():
    wall = box("wall", (2, 100, 20), (50, 0, 10))
    assert clash_mm(solid(wall), solid(box("arm", (60, 12, 3), (19, 0, 10)))) == 0  # its end touches
    assert clash_mm(solid(wall), solid(box("arm", (60, 12, 3), (25, 0, 10), turn=90))) == 0
    # Turned by 10 degrees the same arm is 30 cos 10 + 6 sin 10 = 30.59 mm long on X: 0.59 mm into the wall.
    turned = solid(box("arm", (60, 12, 3), (19, 0, 10), turn=10))
    assert clash_mm(solid(wall), turned) == pytest.approx(0.586, abs=0.001)


def test_a_hub_in_a_platters_hole_does_not_clash_and_a_wider_hub_does__modeler_19_1():
    platter = solid(disc("platter", 95, 1.27, (0, 0, 16), inner=25))
    assert clash_mm(platter, solid(disc("hub", 25, 12, (0, 0, 11)))) == 0
    assert clash_mm(platter, solid(disc("hub", 27, 12, (0, 0, 11)))) == pytest.approx(1.0)


def test_a_box_over_a_platter_clashes_and_one_in_its_hole_does_not__modeler_19_1():
    platter = solid(disc("platter", 95, 2, (0, 0, 16), inner=25))
    assert clash_mm(platter, solid(box("arm", (20, 6, 2), (40, 0, 17)))) == pytest.approx(1.0)  # 1 mm in Z
    assert clash_mm(platter, solid(box("pin", (6, 6, 6), (0, 0, 16)))) == 0


def test_a_child_seated_in_its_parent_is_not_a_clash_and_bench_items_are_left_out__modeler_19_1():
    parts = [
        box("lid", (147, 101.6, 1.5), (0, 0, 25.35)),
        box("lid_screw_1", (5, 5, 1), (-66, -44, 25.9), parent="lid"),
        box("inv_clock_movement", (56, 56, 16), (0, 0, 20)),
        box("driver", (40, 40, 20), (0, 0, 10)) | {"rotation_deg": [90, 0, 0]},
    ]
    report = fit_report(parts, (147, 101.6, 26.1))
    assert report == {"overhang": {"lid_screw_1": 0.3}, "clashes": [], "unmeasured": ["driver"]}


def test_two_parts_on_one_parent_move_as_one_piece_and_do_not_clash__modeler_19_1():
    label = box("lid_label", (80, 60, 0.3), (0, 0, 26.25), parent="lid")
    screw = box("lid_screw_hidden", (5, 5, 1), (20, 12, 26.1), parent="lid")
    loose = box("lid_screw_hidden", (5, 5, 1), (20, 12, 26.1))
    assert fit_report([label, screw], None)["clashes"] == []
    assert fit_report([label, loose], None)["clashes"] == [["lid_label", "lid_screw_hidden", 0.3]]


def test_the_report_names_the_worst_clash_first__modeler_19_1():
    parts = [
        box("wall", (2, 100, 20), (50, 0, 10)),
        box("arm", (60, 12, 3), (20, 0, 10)),
        box("magnet", (10, 10, 3), (46, 30, 10)),
    ]
    assert fit_report(parts, None)["clashes"] == [["wall", "magnet", 2.0], ["wall", "arm", 1.0]]


@pytest.mark.parametrize("device", ["hdd_demo", "pc_fan", "bluetooth_speaker"])
def test_every_example_plan_fits__modeler_19_2(device):
    plan = json.loads((EXAMPLES / device / "scene_plan.json").read_text())
    size = json.loads((EXAMPLES / device / "verified_product.json").read_text())["product"]["dimensions_mm"]
    report = fit_report(plan["parts"], (size["w"], size["h"], size["d"]))
    assert {part: mm for part, mm in report["overhang"].items() if mm > OVERHANG_LIMIT_MM} == {}
    assert [row for row in report["clashes"] if row[2] > CLASH_LIMIT_MM] == []
