"""THROWAWAY SPIKE: build a parametric 3.5in HDD in headless Blender and export what the viewer needs.

Proves the D2/D3 path before any Kiro credits go into it: named part nodes, glTF extras,
a static GLB, an exploded USDZ, a Cycles CPU thumbnail and a manifest.json that follows
schemas/model_manifest.schema.json. The real worker is rebuilt from the bpy-worker spec.

Run (any of):
  blender -b --factory-startup --python build_hdd.py -- <dims.json> <out_dir>
  uv run --python 3.13 --with bpy==5.2.3 python build_hdd.py <dims.json> <out_dir>
"""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

MM = 0.001  # Blender units are metres; plan values are millimetres.

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
DIMS = json.loads(Path(argv[0]).read_text())
OUT = Path(argv[1])
OUT.mkdir(parents=True, exist_ok=True)

MATERIALS = {
    "aluminium_brushed": ((0.75, 0.76, 0.78, 1), 1.0, 0.35),
    "aluminium_mirror": ((0.92, 0.93, 0.95, 1), 1.0, 0.05),
    "steel": ((0.55, 0.56, 0.58, 1), 1.0, 0.3),
    "pcb_green": ((0.05, 0.35, 0.12, 1), 0.0, 0.5),
    "magnet_grey": ((0.35, 0.35, 0.37, 1), 0.8, 0.4),
    "brass": ((0.78, 0.6, 0.25, 1), 1.0, 0.3),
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


def finish(obj, part_id: str, mat: str, meta: dict) -> bpy.types.Object:
    obj.name = part_id
    obj.data.name = part_id + "_mesh"
    obj.data.materials.clear()
    obj.data.materials.append(material(mat))
    for key, value in meta.items():
        obj[key] = value  # exported to glTF extras
    obj["part_id"] = part_id
    return obj


def box(part_id, x, y, z, at, mat, meta=None, rot_z_deg=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=Vector(at) * MM)
    obj = bpy.context.active_object
    obj.scale = (x * MM, y * MM, z * MM)
    obj.rotation_euler[2] = math.radians(rot_z_deg)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj, part_id, mat, meta or {})


def cylinder(part_id, diameter, height, at, mat, meta=None, hole=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=diameter / 2 * MM, depth=height * MM, location=Vector(at) * MM)
    obj = bpy.context.active_object
    if hole:
        cut(obj, "cylinder", hole, height * 1.2, at)
    return finish(obj, part_id, mat, meta or {})


def cut(obj, shape, size, height, at):
    if shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=size / 2 * MM, depth=height * MM, location=Vector(at) * MM)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=Vector(at) * MM)
        bpy.context.active_object.scale = tuple(s * MM for s in size)
    cutter = bpy.context.active_object
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
p = DIMS["parts"]
L, W = p["base"]["x"], p["base"]["y"]
WALL, FLOOR, HEIGHT = 3.0, 3.0, 24.0
PLATTER_C = (-20.0, 0.0)

# Base casting: a tray, so the internals are visible once the lid is off.
base = box("base", L, W, HEIGHT, (0, 0, HEIGHT / 2), "aluminium_brushed", {"salvage_value": "medium"})
cut(base, "box", (L - 2 * WALL, W - 2 * WALL, HEIGHT), HEIGHT, (0, 0, FLOOR + HEIGHT / 2))

box("pcb", p["pcb"]["x"], p["pcb"]["y"], p["pcb"]["z"], (10, 0, -p["pcb"]["z"] / 2 - 0.2), "pcb_green", {"salvage_value": "low"})
box("lid", L, W, p["lid"]["z"], (0, 0, HEIGHT + p["lid"]["z"] / 2), "aluminium_brushed", {"salvage_value": "medium"})
cylinder("spindle_motor", p["spindle_motor"]["diameter"], p["spindle_motor"]["thickness"], (*PLATTER_C, FLOOR + 6), "steel")
pl = p["platter_1"]
cylinder("platter_1", pl["diameter"], pl["thickness"], (*PLATTER_C, 14), "aluminium_mirror", {"salvage_value": "high"}, hole=pl["inner_diameter"])
cl = p["platter_clamp"]
cylinder("platter_clamp", cl["diameter"], cl["thickness"], (*PLATTER_C, 16), "steel", hole=cl["inner_diameter"] - 6)
ha = p["head_arm"]
box("head_arm", ha["x"], ha["y"], ha["z"], (28, 22, 15.5), "steel", rot_z_deg=-25)
vt = p["vcm_top_plate"]
box("vcm_top_plate", vt["x"], vt["y"], vt["z"], (52, -28, 20), "magnet_grey", {"salvage_value": "high"})
vb = p["vcm_magnet_bottom"]
box("vcm_magnet_bottom", vb["x"], vb["y"], vb["z"], (52, -28, FLOOR + 1.5), "magnet_grey", {"salvage_value": "high"})

# Teardown steps for the spike, in access_path order (lane 05 worked example, simplified).
STEPS = [
    ("teardown_01", "pcb", (0, 0, -30)),
    ("teardown_02", "lid", (0, 0, 60)),
    ("teardown_03", "vcm_top_plate", (0, 0, 40)),
    ("teardown_04", "platter_clamp", (0, 0, 35)),
    ("teardown_05", "platter_1", (0, 0, 55)),
    ("teardown_06", "head_arm", (25, 20, 30)),
    ("teardown_07", "vcm_magnet_bottom", (0, 0, 45)),
]
EXPLODE = {target: vec for _, target, vec in STEPS}
CAMERAS = {
    "iso_front": {"position": [180.0, -220.0, 160.0], "target": [0.0, 0.0, 10.0]},
    "top": {"position": [0.0, -10.0, 300.0], "target": [0.0, 0.0, 10.0]},
    "under": {"position": [150.0, -200.0, -140.0], "target": [0.0, 0.0, 0.0]},
}

bpy.ops.export_scene.gltf(
    filepath=str(OUT / "hdd.glb"),
    export_format="GLB",
    export_extras=True,
    export_apply=True,
    export_yup=True,
    export_animations=False,
)


def bbox_mm(obj) -> dict:
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = [round(min(c[i] for c in corners) / MM, 2) for i in range(3)]
    hi = [round(max(c[i] for c in corners) / MM, 2) for i in range(3)]
    return {"min": lo, "max": hi}


parts = []
for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    vec = EXPLODE.get(obj.name, (0, 0, 0))
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    parts.append({"id": obj.name, "node_name": obj.name, "bbox_mm": bbox_mm(obj), "explode_vector": [round(v / norm, 3) for v in vec]})

manifest = {
    "glb_key": "hdd.glb",
    "usdz_key": "hdd_exploded.usdz",
    "thumbnail_key": "hdd_thumb.png",
    "parts": sorted(parts, key=lambda x: x["id"]),
    "steps": [
        {
            "id": sid,
            "anim": {"target": target, "type": "translate", "vector_mm": list(vec), "duration_s": 1.5},
            "camera": "under" if target == "pcb" else "iso_front",
        }
        for sid, target, vec in STEPS
    ],
    "cameras": CAMERAS,
    "attribution": [],
}
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

# Thumbnail: Cycles on CPU (EEVEE needs a GPU).
scene = bpy.context.scene
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
cam.location = Vector(CAMERAS["iso_front"]["position"]) * MM
direction = Vector(CAMERAS["iso_front"]["target"]) * MM - cam.location
cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
scene.camera = cam
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4.0
sun.rotation_euler = (math.radians(40), math.radians(10), math.radians(30))
scene.collection.objects.link(sun)
scene.world = bpy.data.worlds.new("world")
scene.world.color = (0.05, 0.05, 0.06)
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16
scene.render.resolution_x, scene.render.resolution_y = 320, 240
scene.render.filepath = str(OUT / "hdd_thumb.png")
bpy.ops.render.render(write_still=True)

# Exploded USDZ for AR Quick Look: move each removable part along its step vector, then export.
for _, target, vec in STEPS:
    bpy.data.objects[target].location += Vector(vec) * MM
bpy.data.objects.remove(cam, do_unlink=True)
bpy.data.objects.remove(sun, do_unlink=True)
bpy.ops.wm.usd_export(filepath=str(OUT / "hdd_exploded.usdz"))

print("SPIKE_OK", sorted(p["id"] for p in parts))
