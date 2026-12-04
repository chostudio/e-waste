"""Properties of the files the worker writes, over random plans (modeler spec, requirements 4 and 9 to 14).

Each example bakes a small random plan with the real worker and reads the GLBs back with plain Python: no
glTF library. Needs Blender's Python module, so the tests are skipped without it.

Run from blender/:
  uv run --no-project --python 3.13 --with bpy==5.2.3 --with pytest --with hypothesis --with numpy \
    pytest tests
"""

import json
import math
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

pytest.importorskip("bpy", reason="the bake tests need Blender's Python module (bpy)")
np = pytest.importorskip("numpy")

REPO = next(folder for folder in Path(__file__).resolve().parents if (folder / "schemas").is_dir())
WORKER = REPO / "blender" / "worker.py"
EXPLODE_MM = 80.0
# The glTF exporter writes a translation under about 0.003 mm (2e-6 m) as zero, so a part's world position and
# geometry bounds come back within this, which is half of the worker's own check (POSITION_TOLERANCE_MM).
EXPORT_MM = 0.005
BAKES = settings(max_examples=10, deadline=None, suppress_health_check=list(HealthCheck))

ids = st.from_regex(r"[a-z][a-z0-9_]{0,40}", fullmatch=True)
metres = st.floats(min_value=1.0, max_value=80.0)
spots = st.floats(min_value=-120.0, max_value=120.0)
turns = st.one_of(st.just(0.0), st.floats(min_value=-180.0, max_value=180.0))
vectors = st.tuples(*[st.floats(min_value=-200.0, max_value=200.0)] * 3).filter(
    lambda v: math.sqrt(sum(x * x for x in v)) > 1.0
)


@st.composite
def shapes(draw):
    """A shape and the dims it reads; a box may round its upright corners."""
    shape = draw(st.sampled_from(["box", "plate", "cylinder", "disc", "ring"]))
    if shape in ("box", "plate"):
        dims = {"x": draw(metres), "y": draw(metres), "z": draw(metres)}
        if draw(st.booleans()):
            dims["corner_radius"] = (
                draw(st.floats(min_value=0.1, max_value=1.0)) * min(dims["x"], dims["y"]) / 2
            )
    else:
        dims = {"diameter": draw(metres), "thickness": draw(metres)}
        if shape == "ring":
            dims["inner_diameter"] = draw(st.floats(min_value=0.1, max_value=0.9)) * dims["diameter"]
    return {"shape": shape, "dims": dims}


@st.composite
def scenes(draw):
    """(plan, steps): 1 to 5 parts of any primitive shape, with ids, positions and turns of any valid kind,
    parents chosen among the parts before them, and one teardown translate for each of some of the parts."""
    names = draw(st.lists(ids, min_size=1, max_size=5, unique=True))
    parts = []
    for name in names:
        parent = draw(st.sampled_from([None, *(p["id"] for p in parts)]))
        parts.append(
            {
                "id": name,
                **draw(shapes()),
                "position": [draw(spots), draw(spots), draw(spots)],
                "rotation_deg": [draw(turns), draw(turns), draw(turns)],
                "material": draw(st.sampled_from(["steel", "plastic_black", "brass", "rubber"])),
                **({"parent": parent} if parent else {}),
            }
        )
    moved = draw(st.lists(st.sampled_from(names), unique=True, max_size=len(names)))
    steps = [
        {
            "id": f"t{n}",
            "phase": "teardown",
            "anim": {"target": name, "type": "translate", "vector_mm": list(draw(vectors))},
            "camera": {"focus": name, "angle": "close"},
        }
        for n, name in enumerate(moved)
    ]
    return {
        "units": "mm",
        "parts": parts,
        "export": {"glb": True, "thumbnail": False, "usdz_exploded": True},
    }, steps


def bake(plan: dict, steps: list[dict]) -> tuple[Path, dict]:
    """Run the worker on a plan with no envelope; return its output folder and manifest."""
    work = Path(tempfile.mkdtemp(prefix="bake-property-"))
    (work / "in").mkdir()
    (work / "in" / "scene_plan.json").write_text(json.dumps(plan))
    (work / "in" / "step_graph.json").write_text(json.dumps({"steps": steps}))
    (work / "in" / "verified_product.json").write_text(json.dumps({"product": {}}))
    result = subprocess.run(
        [sys.executable, str(WORKER), "--", str(work / "in"), str(work / "out")],
        capture_output=True,
        text=True,
        env=dict(os.environ),
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return work / "out", json.loads((work / "out" / "manifest.json").read_text())


def glb_json(path: Path) -> dict:
    data = path.read_bytes()
    assert data[:4] == b"glTF"
    return json.loads(data[20 : 20 + struct.unpack_from("<I", data, 12)[0]])


# A vector in glTF's axes (Y up) in the plan's (Z up): x stays, y is -z, z is y. Its transpose goes back.
BASIS = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])


def euler_xyz(degrees) -> np.ndarray:
    """Blender's XYZ Euler: Z after Y after X, each about the fixed axes."""
    x, y, z = (math.radians(a) for a in degrees)
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return rz @ ry @ rx


def quaternion_matrix(q) -> np.ndarray:
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def world(document: dict) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """(rotation, translation) of every node in glTF's world, by node name, composed down the hierarchy."""
    nodes = document["nodes"]
    children = {child for node in nodes for child in node.get("children", [])}
    found: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    def walk(index: int, rotation: np.ndarray, translation: np.ndarray) -> None:
        node = nodes[index]
        local_r = quaternion_matrix(node.get("rotation", [0, 0, 0, 1]))
        local_t = np.array(node.get("translation", [0, 0, 0]))
        assert "scale" not in node or node["scale"] == pytest.approx([1, 1, 1], abs=1e-6)
        here = (rotation @ local_r, translation + rotation @ local_t)
        found[node["name"]] = here
        for child in node.get("children", []):
            walk(child, *here)

    for index in range(len(nodes)):
        if index not in children:
            walk(index, np.eye(3), np.zeros(3))
    return found


def plan_position_mm(placed: tuple[np.ndarray, np.ndarray]) -> np.ndarray:
    """A node's world translation in the plan's axes: millimetres, Z up."""
    return BASIS @ placed[1] * 1000


@BAKES
@given(scene=scenes())
def test_every_node_is_named_by_its_part_id_and_carries_only_its_metadata__modeler_9_1_10_1(scene):
    plan, steps = scene
    out, manifest = bake(plan, steps)
    expected = {
        p["id"]: {"part_id": p["id"], "shape": p["shape"], "material": p["material"]} for p in plan["parts"]
    }
    assert [entry["id"] for entry in manifest["parts"]] == [p["id"] for p in plan["parts"]]  # 12.1
    assert all(entry["node_name"] == entry["id"] for entry in manifest["parts"])
    for name in ("model.glb", "model_exploded.glb"):
        nodes = glb_json(out / name)["nodes"]
        assert sorted(node["name"] for node in nodes) == sorted(expected)
        assert {node["name"]: node["extras"] for node in nodes} == expected


@BAKES
@given(scene=scenes())
def test_the_conversion_to_metres_and_y_up_is_exact__modeler_9_3_11_2(scene):
    """Every node, at any depth, lands at its plan position and orientation after the glTF's own
    transforms, and an unturned part's geometry bounds are the manifest's box."""
    plan, steps = scene
    out, manifest = bake(plan, steps)
    document = glb_json(out / "model.glb")
    placed = world(document)
    boxes = {entry["id"]: entry["bbox_mm"] for entry in manifest["parts"]}
    by_id = {p["id"]: p for p in plan["parts"]}
    for name, (rotation, translation) in placed.items():
        part = by_id[name]
        at = plan_position_mm((rotation, translation))
        assert at == pytest.approx(part["position"], abs=EXPORT_MM), name
        expected = BASIS.T @ euler_xyz(part["rotation_deg"]) @ BASIS  # the same turn, seen in Y up
        assert rotation == pytest.approx(expected, abs=1e-5), name
    for node in document["nodes"]:
        part, chain = by_id[node["name"]], []
        current = part
        while current:
            chain.append(current)
            current = by_id.get(current.get("parent"))
        if any(any(each["rotation_deg"]) for each in chain):
            continue  # a turned box's measured box is the turned corners of its own box, not its geometry
        accessor = document["accessors"][
            document["meshes"][node["mesh"]]["primitives"][0]["attributes"]["POSITION"]
        ]
        low = placed[node["name"]][1] + np.array(accessor["min"])
        high = placed[node["name"]][1] + np.array(accessor["max"])
        # Y up to Z up: the box's low corner in z is the low of y, and its low in y is the high of -z.
        assert [low[0] * 1000, -high[2] * 1000, low[1] * 1000] == pytest.approx(
            boxes[node["name"]]["min"], abs=EXPORT_MM
        )
        assert [high[0] * 1000, -low[2] * 1000, high[1] * 1000] == pytest.approx(
            boxes[node["name"]]["max"], abs=EXPORT_MM
        )


@BAKES
@given(scene=scenes())
def test_the_exploded_pose_moves_each_part_80_mm_along_its_vectors_and_its_parents__modeler_14_1(scene):
    plan, steps = scene
    out, manifest = bake(plan, steps)
    own = {entry["id"]: np.array(entry["explode_vector"]) for entry in manifest["parts"]}
    by_id = {p["id"]: p for p in plan["parts"]}
    assert (out / manifest["usdz_key"]).stat().st_size > 0
    for name, placed in world(glb_json(out / manifest["exploded_glb_key"])).items():
        moved, current = np.zeros(3), name
        while current:  # a child rides with its parent
            moved += own[current]
            current = by_id[current].get("parent")
        assert plan_position_mm(placed) == pytest.approx(
            np.array(by_id[name]["position"]) + EXPLODE_MM * moved, abs=0.05
        ), name


@BAKES
@given(scene=scenes())
def test_a_part_is_measured_as_its_own_box_turned_and_moved__modeler_4_1_12_1(scene):
    """The manifest's box is what the Modeler's envelope rule assumes: the corners of the shape's own box
    (a cylinder, disc or ring stands on its local Z axis), turned by the XYZ Euler angles, at the position,
    whatever the part's parent."""
    plan, steps = scene
    _, manifest = bake(plan, steps)
    for entry, part in zip(manifest["parts"], plan["parts"], strict=True):
        dims = part["dims"]
        half = (
            [dims["x"] / 2, dims["y"] / 2, dims["z"] / 2]
            if part["shape"] in ("box", "plate")
            else [dims["diameter"] / 2, dims["diameter"] / 2, dims["thickness"] / 2]
        )
        reach = np.abs(euler_xyz(part["rotation_deg"])) @ np.array(half)
        centre = np.array(part["position"])
        assert entry["bbox_mm"]["min"] == pytest.approx(centre - reach, abs=1e-3), part["id"]
        assert entry["bbox_mm"]["max"] == pytest.approx(centre + reach, abs=1e-3), part["id"]
