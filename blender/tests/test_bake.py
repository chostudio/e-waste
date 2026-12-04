"""Bake real files with the worker. Needs Blender's Python module, so the test is skipped without it.

Run from blender/:
  uv run --no-project --python 3.13 --with bpy==5.2.3 --with pytest --with jsonschema pytest tests
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("bpy", reason="the bake tests need Blender's Python module (bpy)")

# The first folder above this file that holds schemas/: the repo root, also when the tests run from a copy.
REPO = next(folder for folder in Path(__file__).resolve().parents if (folder / "schemas").is_dir())
EXAMPLE = REPO / "schemas" / "examples" / "hdd_demo"
WORKER = REPO / "blender" / "worker.py"
HAND_WRITTEN = json.loads((EXAMPLE / "model_manifest.json").read_text())
PLAN = json.loads((EXAMPLE / "scene_plan.json").read_text())


class Bake:
    def __init__(self, tmp_path: Path):
        self.in_dir, self.out_dir = tmp_path / "in", tmp_path / "out"
        self.in_dir.mkdir()
        for name in ("scene_plan.json", "step_graph.json", "verified_product.json"):
            shutil.copy(EXAMPLE / name, self.in_dir / name)
        shutil.copy(REPO / "templates" / "dimensions" / "hdd_35.json", self.in_dir / "dimensions.json")
        self.env: dict[str, str] = {}

    def edit(self, name: str, change) -> None:
        path = self.in_dir / name
        document = json.loads(path.read_text())
        change(document)
        path.write_text(json.dumps(document))

    def no_pictures(self) -> None:
        """Skip the render and the exploded files: for runs that only test a refusal."""
        self.edit("scene_plan.json", lambda plan: plan["export"].update(thumbnail=False, usdz_exploded=False))

    def run(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(WORKER), "--", str(self.in_dir), str(self.out_dir)],
            capture_output=True,
            text=True,
            env={**os.environ, **self.env},
            timeout=300,
            check=False,
        )

    def manifest(self) -> dict:
        return json.loads((self.out_dir / "manifest.json").read_text())

    def error(self) -> dict:
        return json.loads((self.out_dir / "error.json").read_text())


@pytest.fixture
def bake(tmp_path) -> Bake:
    return Bake(tmp_path)


def part(plan: dict, part_id: str) -> dict:
    return next(entry for entry in plan["parts"] if entry["id"] == part_id)


def glb_json(path: Path) -> dict:
    data = path.read_bytes()
    assert data[:4] == b"glTF"
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20 : 20 + length])


def world_mm(node: dict) -> list[float]:
    """A root node in the plan's axes: glTF is Y-up and in metres, the plan Z-up and in millimetres."""
    x, y, z = node.get("translation", [0, 0, 0])
    return [x * 1000, -z * 1000, y * 1000]


@pytest.fixture(scope="module")
def demo(tmp_path_factory) -> tuple[Bake, float]:
    bake = Bake(tmp_path_factory.mktemp("demo"))
    started = time.monotonic()
    result = bake.run()
    assert result.returncode == 0, result.stderr[-2000:]
    return bake, time.monotonic() - started


def test_the_demo_plan_bakes_all_five_files_in_under_a_minute__modeler_11_1_14_1_15_1_17_1(demo):
    bake, seconds = demo
    manifest = bake.manifest()
    assert (
        manifest["glb_key"],
        manifest["exploded_glb_key"],
        manifest["usdz_key"],
        manifest["thumbnail_key"],
    ) == (
        "model.glb",
        "model_exploded.glb",
        "model_exploded.usdz",
        "thumbnail.png",
    )
    for key in ("glb_key", "exploded_glb_key", "usdz_key", "thumbnail_key"):
        assert (bake.out_dir / manifest[key]).stat().st_size > 1000, key
    assert (bake.out_dir / "thumbnail.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert not (bake.out_dir / "error.json").exists()
    assert seconds < 60


def test_the_manifest_matches_its_schema__modeler_12_1(demo):
    jsonschema = pytest.importorskip("jsonschema")
    from referencing import Registry, Resource

    schemas = {path.name: json.loads(path.read_text()) for path in (REPO / "schemas").glob("*.schema.json")}
    registry = Registry().with_resources(
        (name, Resource.from_contents(body)) for name, body in schemas.items()
    )
    validator = jsonschema.Draft202012Validator(schemas["model_manifest.schema.json"], registry=registry)
    assert [error.message for error in validator.iter_errors(demo[0].manifest())] == []


def test_the_built_boxes_and_vectors_match_the_hand_written_manifest__modeler_12_1_12_3(demo):
    built = {entry["id"]: entry for entry in demo[0].manifest()["parts"]}
    assert list(built) == [entry["id"] for entry in PLAN["parts"]]
    for hand in HAND_WRITTEN["parts"]:
        made = built[hand["id"]]
        assert made["node_name"] == hand["id"]
        assert made["bbox_mm"]["min"] == pytest.approx(hand["bbox_mm"]["min"], abs=0.05), hand["id"]
        assert made["bbox_mm"]["max"] == pytest.approx(hand["bbox_mm"]["max"], abs=0.05), hand["id"]
        assert made["explode_vector"] == pytest.approx(hand["explode_vector"], abs=1e-3), hand["id"]


def test_a_shape_has_softened_edges_and_keeps_its_box__modeler_9_4(demo):
    """A box with razor edges catches no light on them and reads as a drawing. The worker rounds every sharp
    edge a little and exports its own normals; the part's box stays the plan's (the test above)."""
    path = demo[0].out_dir / "model.glb"
    gltf = glb_json(path)
    data = path.read_bytes()
    json_length = struct.unpack_from("<I", data, 12)[0]
    binary = data[20 + json_length + 8 :]

    def normals(part_id: str) -> set[tuple[float, ...]]:
        node = next(node for node in gltf["nodes"] if node["name"] == part_id)
        accessor = gltf["accessors"][gltf["meshes"][node["mesh"]]["primitives"][0]["attributes"]["NORMAL"]]
        view = gltf["bufferViews"][accessor["bufferView"]]
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        stride = view.get("byteStride", 12)
        return {
            tuple(round(value, 2) for value in struct.unpack_from("<3f", binary, start + i * stride))
            for i in range(accessor["count"])
        }

    # A plain box has 6 directions; a rounded edge adds the ones in between.
    assert len(normals("lid")) > 6
    assert len(normals("base_wall_front")) > 6
    # A plain 64-sided cylinder has 64 directions around and 2 at its ends.
    assert len(normals("spindle_motor")) > 66


def test_the_built_steps_and_cameras_match_the_hand_written_manifest__modeler_13_1(demo):
    manifest = demo[0].manifest()
    assert manifest["steps"] == HAND_WRITTEN["steps"]
    assert set(manifest["cameras"]) == set(HAND_WRITTEN["cameras"])
    for name, preset in HAND_WRITTEN["cameras"].items():
        assert manifest["cameras"][name]["position"] == pytest.approx(preset["position"], abs=0.05), name
        assert manifest["cameras"][name]["target"] == pytest.approx(preset["target"], abs=0.05), name


@pytest.mark.parametrize("key", ["glb_key", "exploded_glb_key"])
def test_each_glb_has_one_node_per_part_named_by_its_id__modeler_9_1_10_1(demo, key):
    bake = demo[0]
    document = glb_json(bake.out_dir / bake.manifest()[key])
    nodes = document["nodes"]
    assert sorted(node["name"] for node in nodes) == sorted(entry["id"] for entry in PLAN["parts"])
    for node in nodes:
        plan_part = part(PLAN, node["name"])
        expected = {
            "part_id": plan_part["id"],
            "shape": plan_part["shape"],
            "material": plan_part["material"],
        }
        if plan_part["shape"] == "cached_asset":
            expected["asset_ref"] = plan_part["asset_ref"]
        assert node["extras"] == expected
    assert "animations" not in document


def test_the_exploded_glb_carries_the_textures_and_model_glb_none__modeler_10_2(demo):
    bake = demo[0]
    plain, exploded = (glb_json(bake.out_dir / name) for name in ("model.glb", "model_exploded.glb"))
    by_name = {entry["name"]: entry for entry in exploded["materials"]}
    assert "baseColorTexture" in by_name["pcb_green"]["pbrMetallicRoughness"]
    assert "metallicRoughnessTexture" in by_name["aluminium_brushed"]["pbrMetallicRoughness"]
    assert "clearcoat" in str(by_name["pcb_green"]["extensions"]).lower()
    # The web viewer textures only a mesh that has no coordinates (viewer/finish.ts).
    for entry in plain["materials"]:
        if entry["name"] in ("aluminium_brushed", "pcb_green"):  # the tools' own materials keep theirs
            assert "Texture" not in str(entry["pbrMetallicRoughness"]), entry["name"]
        # finish.ts never resets a coat, so model.glb carries none.
        assert "clearcoat" not in str(entry.get("extensions", {})).lower(), entry["name"]
    assert (bake.out_dir / "model.glb").stat().st_size < 1_500_000
    assert (bake.out_dir / "model_exploded.usdz").stat().st_size < 2_000_000


def test_the_thumbnail_is_640_by_480__modeler_15_1(demo):
    bake = demo[0]
    width, height = struct.unpack(">II", (bake.out_dir / "thumbnail.png").read_bytes()[16:24])
    assert (width, height) == (640, 480)


def test_every_part_sits_at_its_plan_position_and_a_child_under_its_parent__modeler_9_3(demo):
    bake = demo[0]
    document = glb_json(bake.out_dir / "model.glb")
    nodes = document["nodes"]
    children = {child for node in nodes for child in node.get("children", [])}
    by_name = {node["name"]: node for node in nodes}
    for index, node in enumerate(nodes):
        if index not in children:
            assert world_mm(node) == pytest.approx(part(PLAN, node["name"])["position"], abs=0.01), node[
                "name"
            ]
    arm = by_name["head_arm"]
    assert [nodes[index]["name"] for index in arm.get("children", [])] == ["head_flex_block"]


def test_the_exploded_files_show_each_part_80_mm_along_its_vector__modeler_14_1(demo):
    bake = demo[0]
    vectors = {entry["id"]: entry["explode_vector"] for entry in bake.manifest()["parts"]}
    nodes = glb_json(bake.out_dir / "model_exploded.glb")["nodes"]
    children = {child for node in nodes for child in node.get("children", [])}
    moved = 0
    for index, node in enumerate(nodes):
        if index in children:
            continue
        rest = part(PLAN, node["name"])["position"]
        expected = [rest[i] + 80 * vectors[node["name"]][i] for i in range(3)]
        assert world_mm(node) == pytest.approx(expected, abs=0.05), node["name"]
        moved += any(vectors[node["name"]])
    assert moved >= 8
    assert vectors["torx_screwdriver"] == vectors["inv_clock_movement"] == [0.0, 0.0, 0.0]


def test_the_demo_tools_bring_the_credits_of_their_models__modeler_9_2(demo):
    credits = [
        json.loads((REPO / "assets" / f"{name}.json").read_text()) for name in ("torx_screwdriver", "spudger")
    ]
    assert demo[0].manifest()["attribution"] == credits
    # Each credit says the model is generated, so nobody takes it for a hand-made or openly licensed one.
    assert all("AI-generated" in credit["license"] for credit in credits)


def test_placeholder_tools_carry_no_credit__modeler_9_2(bake, tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    shutil.copy(REPO / "assets" / "placeholders.json", assets / "placeholders.json")
    bake.env["WORKER_ASSETS"] = str(assets)
    bake.no_pictures()
    result = bake.run()
    assert result.returncode == 0, result.stderr[-2000:]
    assert bake.manifest()["attribution"] == []
    assert {"torx_screwdriver", "spudger"} <= {entry["id"] for entry in bake.manifest()["parts"]}


# Refusals


def test_a_repeated_id_stops_the_bake_with_a_json_error__modeler_9_6_16_1(bake):
    bake.no_pictures()
    bake.edit("scene_plan.json", lambda plan: plan["parts"].append(dict(part(plan, "pcb"))))
    result = bake.run()
    assert result.returncode == 1
    assert bake.error() == {"error": "part id 'pcb' appears more than once in the scene plan", "part": "pcb"}
    assert json.loads(result.stderr.strip().splitlines()[-1]) == bake.error()
    assert not (bake.out_dir / "manifest.json").exists()
    assert not (bake.out_dir / "model.glb").exists()


def test_a_device_part_outside_the_envelope_stops_the_bake__modeler_16_1(bake):
    bake.no_pictures()
    bake.edit("scene_plan.json", lambda plan: part(plan, "pcb").update(position=[300, 0, 0.8]))
    result = bake.run()
    assert result.returncode == 1
    assert bake.error()["part"] == "pcb"
    assert "more than 10% outside the device envelope" in bake.error()["error"]
    assert not (bake.out_dir / "manifest.json").exists()


def test_a_build_extra_may_sit_anywhere__modeler_16_1(bake):
    bake.no_pictures()
    bake.edit("scene_plan.json", lambda plan: part(plan, "inv_clock_hands").update(position=[900, -900, 1]))
    assert bake.run().returncode == 0
    assert bake.manifest()["usdz_key"] is None and bake.manifest()["thumbnail_key"] is None
    assert sorted(path.name for path in bake.out_dir.iterdir()) == ["manifest.json", "model.glb"]


def test_the_dimension_table_is_the_envelope_when_the_product_has_none__modeler_16_2(bake):
    bake.no_pictures()
    bake.edit("verified_product.json", lambda product: product["product"].pop("dimensions_mm"))
    bake.edit("scene_plan.json", lambda plan: part(plan, "pcb").update(position=[300, 0, 0.8]))
    assert bake.run().returncode == 1
    assert bake.error()["part"] == "pcb"


def test_with_no_envelope_at_all_the_check_is_skipped_with_a_warning__modeler_16_2(bake):
    bake.no_pictures()
    bake.edit("verified_product.json", lambda product: product["product"].pop("dimensions_mm"))
    (bake.in_dir / "dimensions.json").unlink()
    bake.edit("scene_plan.json", lambda plan: part(plan, "pcb").update(position=[300, 0, 0.8]))
    result = bake.run()
    assert result.returncode == 0, result.stderr[-2000:]
    assert "the envelope check is skipped" in result.stderr


def test_an_asset_with_no_file_and_no_placeholder_stops_the_bake__modeler_9_2(bake):
    bake.no_pictures()
    bake.edit("scene_plan.json", lambda plan: part(plan, "spudger").update(asset_ref="crowbar"))
    result = bake.run()
    assert result.returncode == 1
    assert bake.error()["part"] == "spudger"


# A real asset file


MAKE_ASSET = """
import sys
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=0.02, location=(0, 0, 0.05))
bpy.ops.mesh.primitive_cube_add(size=0.01, location=(0, 0, -0.05))
bpy.ops.export_scene.gltf(filepath=sys.argv[1], export_format="GLB")
"""


def test_a_downloaded_asset_becomes_one_node_and_brings_its_credit__modeler_9_2(bake, tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    made = subprocess.run(
        [sys.executable, "-c", MAKE_ASSET, str(assets / "torx_screwdriver.glb")],
        capture_output=True,
        text=True,
    )
    assert made.returncode == 0, made.stderr[-2000:]
    credit = {
        "asset": "torx_screwdriver: test model",
        "license": "CC0",
        "author": "the test",
        "url": "https://x.test",
    }
    (assets / "torx_screwdriver.json").write_text(json.dumps(credit))
    shutil.copy(REPO / "assets" / "placeholders.json", assets / "placeholders.json")
    bake.env["WORKER_ASSETS"] = str(assets)
    bake.no_pictures()
    result = bake.run()
    assert result.returncode == 0, result.stderr[-2000:]
    assert bake.manifest()["attribution"] == [credit]
    nodes = glb_json(bake.out_dir / "model.glb")["nodes"]
    assert sorted(node["name"] for node in nodes) == sorted(entry["id"] for entry in PLAN["parts"])
    driver = next(entry for entry in bake.manifest()["parts"] if entry["id"] == "torx_screwdriver")
    # Two cubes 100 mm apart along the asset's Z, which the plan lays along Y: one node spanning both.
    assert driver["bbox_mm"]["max"][1] - driver["bbox_mm"]["min"][1] == pytest.approx(115, abs=0.5)


def test_an_asset_without_its_credit_file_stops_the_bake__modeler_9_2(bake, tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "spudger.glb").write_bytes(b"glTF")
    bake.env["WORKER_ASSETS"] = str(assets)
    bake.no_pictures()
    result = bake.run()
    assert result.returncode == 1
    assert bake.error()["part"] in {"spudger", "torx_screwdriver"}


# Found in review


def test_an_asset_ref_that_is_a_path_stops_the_bake__modeler_9_2(bake):
    bake.no_pictures()
    bake.edit(
        "scene_plan.json", lambda plan: part(plan, "spudger").update(asset_ref="../schemas/common.schema")
    )
    result = bake.run()
    assert result.returncode == 1
    assert (bake.error()["part"], "not a plain asset name" in bake.error()["error"]) == ("spudger", True)


def test_a_plan_that_says_nothing_about_the_thumbnail_gets_one__modeler_15_1(bake):
    bake.edit("scene_plan.json", lambda plan: plan.update(export={"glb": True, "usdz_exploded": False}))
    assert bake.run().returncode == 0
    assert bake.manifest()["thumbnail_key"] == "thumbnail.png"
    assert (bake.out_dir / "thumbnail.png").stat().st_size > 1000


def test_a_failed_rerun_leaves_none_of_the_earlier_files__modeler_16_3(bake):
    bake.no_pictures()
    assert bake.run().returncode == 0
    assert (bake.out_dir / "manifest.json").exists()
    bake.edit("scene_plan.json", lambda plan: part(plan, "pcb").update(position=[300, 0, 0.8]))
    assert bake.run().returncode == 1
    assert sorted(path.name for path in bake.out_dir.iterdir()) == ["error.json"]
    bake.edit("scene_plan.json", lambda plan: part(plan, "pcb").update(position=[10, 0, 0.8]))
    assert bake.run().returncode == 0
    assert sorted(path.name for path in bake.out_dir.iterdir()) == ["manifest.json", "model.glb"]


def test_a_step_without_its_camera_stops_the_bake_with_a_json_error__modeler_16_3(bake):
    bake.no_pictures()
    bake.edit("step_graph.json", lambda graph: graph["steps"][0].pop("camera"))
    result = bake.run()
    assert result.returncode == 1
    assert bake.error() == {"error": "the inputs cannot be read as a plan: KeyError: 'camera'", "part": None}


def test_an_id_too_long_for_a_node_name_stops_the_bake__modeler_9_1(bake):
    bake.no_pictures()
    long_id = "inv_" + "x" * 300  # Blender 5 keeps 255 bytes of a name
    bake.edit("scene_plan.json", lambda plan: part(plan, "inv_clock_hands").update(id=long_id))
    bake.edit("step_graph.json", lambda graph: graph.update(steps=graph["steps"][:10]))
    result = bake.run()
    assert result.returncode == 1
    assert bake.error()["part"] == long_id
