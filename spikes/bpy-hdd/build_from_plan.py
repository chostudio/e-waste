"""THROWAWAY SPIKE: build the demo model from the example ScenePlan, so the viewer has files that match the contracts.

The first spike (build_hdd.py) hard-codes 9 parts. The example chain in schemas/examples/hdd_demo/ describes
17 parts and 16 steps, and nothing had ever built it. This script executes that scene_plan.json with fixed code,
the way the real worker will, and writes:

  hdd_clock.glb            static, assembled, one node per part id
  hdd_clock_exploded.glb   static exploded pose (Android Scene Viewer)
  hdd_clock_exploded.usdz  the same pose (AR Quick Look)
  hdd_clock_thumb.png      Cycles on CPU
  manifest.json            the example manifest with its parts recomputed from the built scene
  report.json              every difference between the example files and what was built

Tools are placeholders: assets/ holds no downloaded models yet (assets/ASSETS.md), so the screwdriver and the
spudger are primitives here and the manifest's attribution list is empty. The real worker is rebuilt in Kiro from
docs/kiro-inputs/bpy-worker.md; none of this code ships.

Run:
  uv run --python 3.13 --with bpy==5.2.3 python build_from_plan.py <schemas/examples/hdd_demo> <out_dir>
"""

import json
import math
import struct
import sys
from pathlib import Path

import bpy  # isort: skip  (first: the bpy wheel only provides bmesh and mathutils once bpy is imported)
import bmesh  # isort: skip
from mathutils import Euler, Vector  # isort: skip

MM = 0.001  # Blender units are metres; plan values are millimetres.
SEGMENTS = 64
ENVELOPE_MARGIN = 0.10
TOLERANCE_MM = 0.05

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
EXAMPLE, OUT = Path(argv[0]), Path(argv[1])
OUT.mkdir(parents=True, exist_ok=True)

plan = json.loads((EXAMPLE / "scene_plan.json").read_text())
graph = json.loads((EXAMPLE / "step_graph.json").read_text())
reference = json.loads((EXAMPLE / "model_manifest.json").read_text())
product = json.loads((EXAMPLE / "verified_product.json").read_text())

MATERIALS = {
    "aluminium_brushed": ((0.75, 0.76, 0.78, 1), 1.0, 0.35),
    "aluminium_mirror": ((0.92, 0.93, 0.95, 1), 1.0, 0.05),
    "steel": ((0.55, 0.56, 0.58, 1), 1.0, 0.3),
    "pcb_green": ((0.05, 0.35, 0.12, 1), 0.0, 0.5),
    "plastic_black": ((0.03, 0.03, 0.03, 1), 0.0, 0.55),
    "plastic_white": ((0.9, 0.9, 0.88, 1), 0.0, 0.5),
    "magnet_grey": ((0.35, 0.35, 0.37, 1), 0.8, 0.4),
    "brass": ((0.78, 0.6, 0.25, 1), 1.0, 0.3),
    "rubber": ((0.02, 0.02, 0.02, 1), 0.0, 0.9),
}


def material(name: str) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    color, metallic, roughness = MATERIALS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def add_box(bm, x, y, z, at=(0, 0, 0)):
    verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.scale(bm, vec=(x * MM, y * MM, z * MM), verts=verts)
    bmesh.ops.translate(bm, vec=Vector(at) * MM, verts=verts)


def add_cylinder(bm, diameter, height, at=(0, 0, 0)):
    radius = diameter / 2 * MM
    verts = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=SEGMENTS,
        radius1=radius,
        radius2=radius,
        depth=height * MM,
    )["verts"]
    bmesh.ops.translate(bm, vec=Vector(at) * MM, verts=verts)


def add_ring(bm, diameter, inner_diameter, height):
    outer, inner, half = diameter / 2 * MM, inner_diameter / 2 * MM, height / 2 * MM
    rows = []
    for i in range(SEGMENTS):
        c, s = (
            math.cos(2 * math.pi * i / SEGMENTS),
            math.sin(2 * math.pi * i / SEGMENTS),
        )
        rows.append(
            (
                bm.verts.new((outer * c, outer * s, half)),
                bm.verts.new((outer * c, outer * s, -half)),
                bm.verts.new((inner * c, inner * s, half)),
                bm.verts.new((inner * c, inner * s, -half)),
            )
        )
    for i in range(SEGMENTS):
        (ot, ob, it, ib), (ot2, ob2, it2, ib2) = rows[i], rows[(i + 1) % SEGMENTS]
        bm.faces.new((ob, ob2, ot2, ot))  # outer wall
        bm.faces.new((it, it2, ib2, ib))  # inner wall
        bm.faces.new((ot, ot2, it2, it))  # top
        bm.faces.new((ib, ib2, ob2, ob))  # bottom
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def add_placeholder(bm, asset_ref):
    """Stand-ins for assets/<asset_ref>.glb, which is not downloaded yet, sized like the example manifest's boxes.

    Long axis: Z for the driver (209 mm), Y for the spudger (120 mm).
    """
    if asset_ref == "torx_screwdriver":
        add_cylinder(bm, 27, 104.5, at=(0, 0, 52.25))  # handle
        add_cylinder(bm, 5, 104.5, at=(0, 0, -52.25))  # shaft
    elif asset_ref == "spudger":
        add_box(bm, 10, 120, 6)
    else:
        raise SystemExit(f"no placeholder for asset_ref {asset_ref!r}")


def build(part: dict) -> bpy.types.Object:
    bm = bmesh.new()
    shape, dims = part["shape"], part.get("dims", {})
    if shape in ("box", "plate"):
        add_box(bm, dims["x"], dims["y"], dims["z"])
    elif shape in ("cylinder", "disc"):
        add_cylinder(bm, dims["diameter"], dims["thickness"])
    elif shape == "ring":
        add_ring(bm, dims["diameter"], dims["inner_diameter"], dims["thickness"])
    elif shape == "cached_asset":
        add_placeholder(bm, part["asset_ref"])
    else:
        raise SystemExit(f"unknown shape {shape!r} on part {part['id']!r}")
    mesh = bpy.data.meshes.new(part["id"] + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(part["id"], mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = Vector(part["position"]) * MM
    obj.rotation_euler = Euler(
        [math.radians(a) for a in part.get("rotation_deg") or (0, 0, 0)], "XYZ"
    )
    mesh.materials.append(material(part["material"]))
    obj["part_id"], obj["shape"], obj["material"] = (
        part["id"],
        shape,
        part["material"],
    )  # exported as glTF extras
    if shape == "cached_asset":
        obj["asset_ref"] = part["asset_ref"]
    return obj


def bbox_mm(obj) -> dict:
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return {
        "min": [round(min(c[i] for c in corners) / MM, 2) for i in range(3)],
        "max": [round(max(c[i] for c in corners) / MM, 2) for i in range(3)],
    }


def glb_nodes(path: Path) -> list[dict]:
    data = path.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20 : 20 + length])["nodes"]


def export_glb(path: Path) -> None:
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_extras=True,
        export_apply=True,
        export_yup=True,
        export_animations=False,
    )


bpy.ops.wm.read_factory_settings(use_empty=True)
problems: list[str] = []

ids = [p["id"] for p in plan["parts"]]
if len(ids) != len(set(ids)):
    raise SystemExit("duplicate part id in the scene plan")
objects = {p["id"]: build(p) for p in plan["parts"]}
bpy.context.view_layer.update()
for part in plan["parts"]:
    if part.get("parent"):
        child, parent = objects[part["id"]], objects[part["parent"]]
        child.parent = parent
        child.matrix_parent_inverse = (
            parent.matrix_world.inverted()
        )  # keep the child's world transform
bpy.context.view_layer.update()

# World positions must equal the plan's positions, with or without a parent.
for part in plan["parts"]:
    world = objects[part["id"]].matrix_world.translation / MM
    if (world - Vector(part["position"])).length > TOLERANCE_MM:
        problems.append(
            f"{part['id']}: world position {list(world)} differs from the plan {part['position']}"
        )


def is_exempt(part: dict) -> bool:
    """Tools and build extras rest on a bench beside the device."""
    return part["shape"] == "cached_asset" or part["id"].startswith("inv_")


# Envelope check (bpy-worker requirement 8).
env = product.get("product", {}).get("dimensions_mm")
if env:
    w, h, d = env["w"], env["h"], env["d"]
    lo = [
        -w / 2 - ENVELOPE_MARGIN * w,
        -h / 2 - ENVELOPE_MARGIN * h,
        -ENVELOPE_MARGIN * d,
    ]
    hi = [
        w / 2 + ENVELOPE_MARGIN * w,
        h / 2 + ENVELOPE_MARGIN * h,
        d + ENVELOPE_MARGIN * d,
    ]
    for part in plan["parts"]:
        if is_exempt(part):
            continue
        box = bbox_mm(objects[part["id"]])
        if any(box["min"][i] < lo[i] or box["max"][i] > hi[i] for i in range(3)):
            problems.append(f"{part['id']}: outside the envelope plus 10%: {box}")
else:
    problems.append("no product.dimensions_mm, so the envelope check was skipped")

# Explode vectors (bpy-worker requirement 4): the unit vector of the part's first teardown translate.
first_translate: dict[str, list[float]] = {}
for step in graph["steps"]:
    anim = step["anim"]
    if step["phase"] == "teardown" and anim["type"] == "translate":
        first_translate.setdefault(anim["target"], anim["vector_mm"])

parts_out = []
for part in plan["parts"]:
    vec = (
        [0.0, 0.0, 0.0]
        if is_exempt(part)
        else first_translate.get(part["id"], [0.0, 0.0, 0.0])
    )
    norm = math.sqrt(sum(v * v for v in vec))
    unit = [round(v / norm, 3) for v in vec] if norm else [0.0, 0.0, 0.0]
    parts_out.append(
        {
            "id": part["id"],
            "node_name": part["id"],
            "bbox_mm": bbox_mm(objects[part["id"]]),
            "explode_vector": unit,
        }
    )

# Compare with the hand-written example manifest.
ref_parts = {p["id"]: p for p in reference["parts"]}
for built in parts_out:
    ref = ref_parts.get(built["id"])
    if ref is None:
        problems.append(f"{built['id']}: built, but missing from the example manifest")
        continue
    for end in ("min", "max"):
        if any(
            abs(a - b) > TOLERANCE_MM
            for a, b in zip(built["bbox_mm"][end], ref["bbox_mm"][end])
        ):
            problems.append(
                f"{built['id']}: bbox {end} built {built['bbox_mm'][end]}, example {ref['bbox_mm'][end]}"
            )
    if any(
        abs(a - b) > 0.002
        for a, b in zip(built["explode_vector"], ref["explode_vector"])
    ):
        problems.append(
            f"{built['id']}: explode built {built['explode_vector']}, example {ref['explode_vector']}"
        )
for missing in sorted(set(ref_parts) - set(objects)):
    problems.append(f"{missing}: in the example manifest, but not in the scene plan")

graph_anims = {s["id"]: s["anim"] for s in graph["steps"]}
for step in reference["steps"]:
    if graph_anims.get(step["id"]) != step["anim"]:
        problems.append(f"{step['id']}: manifest anim differs from the step graph")
    if step["camera"] not in reference["cameras"]:
        problems.append(
            f"{step['id']}: camera preset {step['camera']!r} is not in manifest.cameras"
        )
    if step["anim"]["target"] not in objects:
        problems.append(
            f"{step['id']}: anim target {step['anim']['target']!r} is not a scene part"
        )
if set(graph_anims) != {s["id"] for s in reference["steps"]}:
    problems.append("the manifest and the step graph list different step ids")

export_glb(OUT / "hdd_clock.glb")

# Thumbnail: Cycles on CPU (EEVEE needs a GPU).
scene = bpy.context.scene
view = reference["cameras"]["iso_front_lid"]
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
cam.location = Vector(view["position"]) * MM
cam.rotation_euler = (
    (Vector(view["target"]) * MM - cam.location).to_track_quat("-Z", "Y").to_euler()
)
cam.data.clip_start, cam.data.clip_end = 0.01, 10.0
scene.camera = cam
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4.0
sun.rotation_euler = (math.radians(40), math.radians(10), math.radians(30))
scene.collection.objects.link(sun)
scene.world = bpy.data.worlds.new("world")
scene.world.color = (0.55, 0.56, 0.6)
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16
scene.render.resolution_x, scene.render.resolution_y = 320, 240
scene.render.filepath = str(OUT / "hdd_clock_thumb.png")
bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
bpy.data.objects.remove(sun, do_unlink=True)

# Exploded pose: each removable part moves by its first teardown translate; a child also rides with its parent.
for part_id, vec in first_translate.items():
    if part_id in objects and not is_exempt(
        next(p for p in plan["parts"] if p["id"] == part_id)
    ):
        objects[part_id].location += Vector(vec) * MM
bpy.context.view_layer.update()
export_glb(OUT / "hdd_clock_exploded.glb")
bpy.ops.wm.usd_export(filepath=str(OUT / "hdd_clock_exploded.usdz"))

# Both GLBs: node names equal the part ids, and extras.part_id equals the node name.
for name in ("hdd_clock.glb", "hdd_clock_exploded.glb"):
    nodes = glb_nodes(OUT / name)
    names = sorted(n.get("name", "") for n in nodes)
    if names != sorted(ids):
        problems.append(f"{name}: node names {names} differ from the part ids")
    for node in nodes:
        if node.get("extras", {}).get("part_id") != node.get("name"):
            problems.append(
                f"{name}: node {node.get('name')!r} has extras.part_id {node.get('extras', {}).get('part_id')!r}"
            )

manifest = {
    **reference,
    "glb_key": "hdd_clock.glb",
    "exploded_glb_key": "hdd_clock_exploded.glb",
    "usdz_key": "hdd_clock_exploded.usdz",
    "thumbnail_key": "hdd_clock_thumb.png",
    "parts": parts_out,
    "attribution": [],  # the tools are placeholders, so no third-party asset is in these files
}
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
(OUT / "report.json").write_text(
    json.dumps(
        {
            "parts": len(parts_out),
            "steps": len(reference["steps"]),
            "problems": problems,
        },
        indent=2,
    )
    + "\n"
)
print(
    f"SPIKE_OK parts={len(parts_out)} steps={len(reference['steps'])} problems={len(problems)}"
)
for line in problems:
    print("PROBLEM", line)
