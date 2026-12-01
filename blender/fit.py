"""How well a ScenePlan's device parts fit together, in millimetres, from the plan alone (no Blender).

Two numbers per plan, so that a wrong plan is seen without opening a picture:
- overhang: how far a part reaches outside the device envelope;
- clash: how deep two parts cut into each other.

A part is measured as the primitive the worker builds: a box, or a disc or ring around the Z axis, turned
about Z or not at all. A part that sits on its parent (a screw in the lid, a wall on the base) may sink into
it, and two parts on one parent move as one piece (the screw that shows through the lid's label), so neither
pair is a clash. Bench items, cached assets and parts tipped about X or Y are not measured; `unmeasured`
names them.

    python blender/fit.py scene_plan.json [width depth height]
"""

import json
import math
import sys
from itertools import combinations
from pathlib import Path

ROUND = {"cylinder", "disc", "ring"}
FLAT = {"box", "plate"}


def is_bench_item(part: dict) -> bool:
    return part["shape"] == "cached_asset" or part["id"].startswith("inv_")


def measurable(part: dict) -> bool:
    tipped = any((part.get("rotation_deg") or (0, 0, 0))[:2])
    return not is_bench_item(part) and not tipped and part["shape"] in ROUND | FLAT


def solid(part: dict) -> dict:
    """The part as a footprint on the XY plane and a span on Z."""
    x, y, z = part["position"]
    dims = part["dims"]
    if part["shape"] in ROUND:
        half = dims["thickness"] / 2
        return {
            "round": True,
            "x": x,
            "y": y,
            "outer": dims["diameter"] / 2,
            "inner": dims.get("inner_diameter", 0) / 2,
            "z": (z - half, z + half),
        }
    turn = math.radians((part.get("rotation_deg") or (0, 0, 0))[2])
    return {
        "round": False,
        "x": x,
        "y": y,
        "hx": dims["x"] / 2,
        "hy": dims["y"] / 2,
        "along": (math.cos(turn), math.sin(turn)),  # the direction of the part's own X axis
        "z": (z - dims["z"] / 2, z + dims["z"] / 2),
    }


def _axes(flat: dict) -> tuple[tuple[float, float], tuple[float, float]]:
    c, s = flat["along"]
    return (c, s), (-s, c)


def _reach(flat: dict, axis: tuple[float, float]) -> float:
    """Half the width of the turned rectangle's shadow on a direction."""
    (ux, uy), (vx, vy) = _axes(flat)
    return flat["hx"] * abs(ux * axis[0] + uy * axis[1]) + flat["hy"] * abs(vx * axis[0] + vy * axis[1])


def box_of(shape: dict) -> tuple[list[float], list[float]]:
    if shape["round"]:
        hx = hy = shape["outer"]
    else:
        hx, hy = _reach(shape, (1.0, 0.0)), _reach(shape, (0.0, 1.0))
    return (
        [shape["x"] - hx, shape["y"] - hy, shape["z"][0]],
        [shape["x"] + hx, shape["y"] + hy, shape["z"][1]],
    )


def overhang_mm(shape: dict, envelope: tuple[float, float, float]) -> float:
    """The furthest the part reaches outside the envelope on any axis; 0 when it is inside."""
    w, h, d = envelope
    low, high = box_of(shape)
    edges = ((-w / 2, w / 2), (-h / 2, h / 2), (0.0, d))
    return max(0.0, *(max(edge[0] - low[i], high[i] - edge[1]) for i, edge in enumerate(edges)))


def _flat_flat(a: dict, b: dict) -> float:
    # Two rectangles overlap only if their shadows overlap on each of their four edge directions.
    between = (b["x"] - a["x"], b["y"] - a["y"])
    overlaps = [
        _reach(a, axis) + _reach(b, axis) - abs(between[0] * axis[0] + between[1] * axis[1])
        for axis in (*_axes(a), *_axes(b))
    ]
    return max(0.0, min(overlaps))


def _round_round(a: dict, b: dict) -> float:
    apart = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
    ways_out = [a["outer"] + b["outer"] - apart]
    # A disc may also sit inside the other's hole: how far it reaches past the hole's edge.
    ways_out += [apart + one["outer"] - other["inner"] for one, other in ((a, b), (b, a)) if other["inner"]]
    return max(0.0, min(ways_out))


def _flat_round(flat: dict, disc: dict) -> float:
    between = (disc["x"] - flat["x"], disc["y"] - flat["y"])
    dx, dy = (abs(between[0] * axis[0] + between[1] * axis[1]) for axis in _axes(flat))
    nearest = math.hypot(max(0.0, dx - flat["hx"]), max(0.0, dy - flat["hy"]))
    furthest = math.hypot(dx + flat["hx"], dy + flat["hy"])
    ways_out = [disc["outer"] - nearest]
    if disc["inner"]:
        ways_out.append(furthest - disc["inner"])
    return max(0.0, min(ways_out))


def clash_mm(a: dict, b: dict) -> float:
    """How far one of the two would have to move to stop cutting the other; 0 when they only touch."""
    over_z = min(a["z"][1], b["z"][1]) - max(a["z"][0], b["z"][0])
    if over_z <= 0:
        return 0.0
    if a["round"] and b["round"]:
        across = _round_round(a, b)
    elif a["round"]:
        across = _flat_round(b, a)
    elif b["round"]:
        across = _flat_round(a, b)
    else:
        across = _flat_flat(a, b)
    return min(over_z, across)


def fit_report(parts: list[dict], envelope: tuple[float, float, float] | None) -> dict:
    """{"overhang": {part: mm}, "clashes": [[part, part, mm]], "unmeasured": [part]}, worst first."""
    shapes = {part["id"]: solid(part) for part in parts if measurable(part)}
    parent = {part["id"]: part.get("parent") for part in parts}
    overhang = {}
    if envelope:
        reach = {part_id: overhang_mm(shape, envelope) for part_id, shape in shapes.items()}
        overhang = {
            part_id: round(mm, 3) for part_id, mm in sorted(reach.items(), key=lambda kv: -kv[1]) if mm > 0
        }
    clashes = []
    for one, other in combinations(shapes, 2):
        fixed_together = parent.get(one) and parent.get(one) == parent.get(other)
        if parent.get(one) == other or parent.get(other) == one or fixed_together:
            continue
        depth = clash_mm(shapes[one], shapes[other])
        if depth > 0:
            clashes.append([one, other, round(depth, 3)])
    clashes.sort(key=lambda row: -row[2])
    unmeasured = [p["id"] for p in parts if not is_bench_item(p) and p["id"] not in shapes]
    return {"overhang": overhang, "clashes": clashes, "unmeasured": unmeasured}


def main(argv: list[str]) -> int:
    plan = json.loads(Path(argv[0]).read_text())
    envelope = (float(argv[1]), float(argv[2]), float(argv[3])) if len(argv) >= 4 else None
    report = fit_report(plan["parts"], envelope)
    for part_id, mm in report["overhang"].items():
        print(f"overhang  {mm:7.3f} mm  {part_id}")
    for one, other, mm in report["clashes"]:
        print(f"clash     {mm:7.3f} mm  {one} / {other}")
    for part_id in report["unmeasured"]:
        print(f"unmeasured            {part_id}")
    worst = max([0.0, *report["overhang"].values(), *(row[2] for row in report["clashes"])])
    print(f"worst {worst:.3f} mm over {len(plan['parts'])} parts")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
