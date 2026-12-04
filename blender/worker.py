"""Headless Blender worker: build a ScenePlan and export what the viewer and AR need.

Run (deploy/containers/blender-entrypoint.sh):
  blender -b --factory-startup --python-exit-code 1 --python blender/worker.py -- <in_dir> <out_dir>
or, with the bpy wheel instead of a Blender install:
  uv run --python 3.13 --with bpy==5.2.3 python blender/worker.py -- <in_dir> <out_dir>

<in_dir> holds scene_plan.json, step_graph.json, verified_product.json and, when the job's category template
names a dimension table, dimensions.json. <out_dir> gets:

  model.glb            the assembled device, static, one node per part id
  model_exploded.glb   one static exploded pose (Android Scene Viewer)
  model_exploded.usdz  the same pose (AR Quick Look)
  thumbnail.png        640 x 480, Cycles on CPU, denoised
  manifest.json        the ModelManifest (schemas/model_manifest.schema.json)

On a plan that cannot be built it writes <out_dir>/error.json, prints the same JSON on stderr and exits 1.
It executes the plan with this fixed code and never runs code from the plan.
"""

import json
import math
import os
import re
import sys
import traceback
from pathlib import Path

import bpy  # isort: skip  (first: the bpy wheel provides bmesh and mathutils only once bpy is imported)
import bmesh  # isort: skip
from mathutils import Euler, Vector  # isort: skip

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Blender does not add the script's folder itself
from scene_rules import (
    CAMERA_OFFSETS_MM,
    EXPLODE_MM,
    PlanError,
    build_manifest,
    check_envelope,
    check_parents,
    check_shapes,
    check_unique_ids,
    envelope_of,
    is_bench_item,
)

MM = 0.001  # Blender and glTF work in metres; the plan is in millimetres.
SEGMENTS = 64
CORNER_SEGMENTS = 8  # steps in a quarter turn of a box's rounded upright corner (dims.corner_radius)
THUMBNAIL_PX = (640, 480)
THUMBNAIL_SAMPLES = 64
# Edge rounding of the parametric shapes (soften): at most this wide, at most this share of the thinnest
# side, in this many steps, on edges whose faces meet at more than this angle (radians).
BEVEL_MM = 0.5
BEVEL_SHARE = 0.22
BEVEL_SEGMENTS = 2
SHARP_ANGLE = 0.6
POSITION_TOLERANCE_MM = 0.01
OUTPUTS = (
    "model.glb",
    "model_exploded.glb",
    "model_exploded.usdz",
    "thumbnail.png",
    "manifest.json",
    "error.json",
)
ASSET_NAME = re.compile(r"[a-z0-9_]+")  # a file stem in assets/, never a path

# What each material of the ScenePlan enum is made of: (base colour, metallic, roughness, coat). Only
# Principled BSDF inputs, so the glTF and USD exporters carry them. The colours of the metals are their
# reflectance at normal incidence (F0, linear); the dielectrics are albedo. `coat` is a clear layer
# (a solder mask, a moulded gloss).
MATERIALS = {
    "aluminium_brushed": ((0.87, 0.88, 0.89, 1), 1.0, 0.38, 0.0),
    "aluminium_mirror": ((0.91, 0.92, 0.92, 1), 1.0, 0.04, 0.0),
    "steel": ((0.56, 0.57, 0.58, 1), 1.0, 0.28, 0.0),
    "pcb_green": ((0.02, 0.22, 0.07, 1), 0.0, 0.35, 0.4),
    "plastic_black": ((0.04, 0.04, 0.042, 1), 0.0, 0.42, 0.15),
    "plastic_white": ((0.78, 0.78, 0.76, 1), 0.0, 0.5, 0.0),
    "magnet_grey": ((0.66, 0.61, 0.53, 1), 1.0, 0.2, 0.0),  # nickel plating
    "brass": ((0.89, 0.79, 0.43, 1), 1.0, 0.28, 0.0),
    "rubber": ((0.03, 0.03, 0.03, 1), 0.0, 0.85, 0.0),
}
# The materials that get a texture in the AR files and the thumbnail (see `dress_for_ar`).
TEXTURE_MM = 100.0  # one repeat of a texture, in millimetres on the part
BRUSHED_PX = 256
BOARD_PX = 512


def log(message: str) -> None:
    print(f"worker: {message}", file=sys.stderr)


def assets_dir() -> Path:
    """WORKER_ASSETS, else assets/ beside this file (the image), else assets/ at the repo root."""
    if os.environ.get("WORKER_ASSETS"):
        return Path(os.environ["WORKER_ASSETS"])
    here = Path(__file__).resolve().parent
    return next(
        (path for path in (here / "assets", here.parent / "assets") if path.is_dir()), here / "assets"
    )


def material(name: str) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    color, metallic, roughness, _coat = MATERIALS[name]  # the coat goes on in dress_for_ar
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    shader = made.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return made


def picture(name: str, size: int, rgb) -> bpy.types.Image:
    """A size x size image from 0..1 values (grey: size x size, colour: size x size x 3), packed."""
    import numpy

    grey = rgb.ndim == 2
    pixels = numpy.ones((size, size, 4), dtype="float32")
    pixels[..., :3] = rgb[..., None] if grey else rgb
    image = bpy.data.images.new(name, size, size, alpha=False)
    image.colorspace_settings.name = "Non-Color" if grey else "sRGB"  # before the pixels: it resets them
    image.pixels.foreach_set(pixels.ravel())  # the raw values of an 8-bit image: sRGB for a colour map
    image.pack()
    return image


def brushed_roughness() -> bpy.types.Image:
    """Streaks along u: each row of pixels has its own roughness, fine ones over broad bands."""
    import numpy

    rng = numpy.random.RandomState(3)
    fine = rng.normal(0, 1, BRUSHED_PX)
    broad = numpy.repeat(rng.normal(0, 1, BRUSHED_PX // 16), 16)
    rows = numpy.clip(MATERIALS["aluminium_brushed"][2] + 0.03 * fine + 0.02 * broad, 0.2, 0.6)
    return picture("brushed_roughness", BRUSHED_PX, numpy.tile(rows[:, None], (1, BRUSHED_PX)))


def board_color() -> bpy.types.Image:
    """A circuit board's top, TEXTURE_MM wide: traces and pads in copper over the mask, chips, silkscreen."""
    import numpy

    n, rng = BOARD_PX, numpy.random.RandomState(11)
    mask = numpy.array([0.04, 0.30, 0.12])  # sRGB of the solder mask
    image = numpy.tile(mask, (n, n, 1))
    px = n / TEXTURE_MM  # pixels per mm

    def fill(x0, y0, x1, y1, color):
        image[int(y0 * px) : int(y1 * px), int(x0 * px) : int(x1 * px)] = color

    trace, copper, chip, silk = [0.07, 0.36, 0.16], [0.78, 0.60, 0.30], [0.05, 0.05, 0.055], [0.85, 0.85, 0.8]
    chips = [(14, 12, 12, 12), (40, 30, 22, 14), (70, 14, 10, 18), (20, 44, 16, 10)]
    pads = [  # a pad row along the top and bottom edge of each chip
        (x + 1.4 + 2 * i, edge + 0.8)
        for x, y, w, h in chips
        for i in range(int(w // 2))
        for edge in (y - 2.2, y + h + 0.6)
    ]
    for _ in range(60):  # traces: an L from one pad to another, 0.4 mm wide, under the chips
        (x0, y0), (x1, y1) = (pads[i] for i in rng.choice(len(pads), 2, replace=False))
        fill(min(x0, x1), y0 - 0.2, max(x0, x1), y0 + 0.2, trace)
        fill(x1 - 0.2, min(y0, y1), x1 + 0.2, max(y0, y1), trace)
    for x, y, w, h in chips:
        fill(x - 1.2, y - 3, x + w + 1.2, y + h + 3, mask)  # clear the traces off the part and its pads
        fill(x - 1, y - 1, x + w + 1, y + h + 1, silk)  # outline
        fill(x - 0.6, y - 0.6, x + w + 0.6, y + h + 0.6, mask)
        fill(x, y, x + w, y + h, chip)
    for x, y in pads:
        fill(x - 0.45, y - 0.8, x + 0.45, y + 0.8, copper)
    for x in range(8, 96, 4):  # an edge connector
        fill(x, 66.5, x + 2.4, 69.5, copper)
    for x, y in rng.uniform(5, 95, (40, 2)):  # vias
        fill(x, y * 0.7, x + 0.8, y * 0.7 + 0.8, copper)
    return picture("board_color", n, image)


def texture_node(made: bpy.types.Material, image: bpy.types.Image, socket: str) -> None:
    tree = made.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    node.interpolation = "Linear"
    tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs[socket])


def box_uv(obj: bpy.types.Object) -> None:
    """Box-map the mesh: each face is laid flat along its dominant axis, TEXTURE_MM to one repeat."""
    mesh = obj.data
    low = [min(v.co[i] for v in mesh.vertices) for i in range(3)]
    layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        axis = max(range(3), key=lambda i: abs(poly.normal[i]))
        u, v = [i for i in range(3) if i != axis]
        for loop in poly.loop_indices:
            co = mesh.vertices[mesh.loops[loop].vertex_index].co
            layer.data[loop].uv = ((co[u] - low[u]) / MM / TEXTURE_MM, (co[v] - low[v]) / MM / TEXTURE_MM)


def dress_for_ar(objects: dict) -> None:
    """Give the brushed aluminium a roughness map, the board a colour map, and the coated materials their
    clear coat (AR files, thumbnail).

    Not for model.glb: the web viewer finds no texture coordinates in it and lays out its own
    (viewer/finish.ts), and with ours it would skip that. It sets only colour, metalness and roughness, so a
    coat in model.glb would stay on in the viewer.
    """
    coated = set()
    for obj in objects.values():
        if obj.type == "MESH" and obj.data.materials and obj.data.materials[0].name not in coated:
            made = obj.data.materials[0]
            coat = MATERIALS[made.name][3] if made.name in MATERIALS else 0
            if coat:
                shader = next(node for node in made.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
                shader.inputs["Coat Weight"].default_value = coat  # glTF: KHR_materials_clearcoat
                shader.inputs["Coat Roughness"].default_value = 0.1
            coated.add(made.name)
    textured = {}
    for obj in objects.values():
        if (
            obj.type == "MESH"
            and obj.data.materials
            and obj.data.materials[0].name in ("aluminium_brushed", "pcb_green")
        ):
            made = obj.data.materials[0]
            if made.name not in textured:
                if made.name == "aluminium_brushed":
                    texture_node(made, brushed_roughness(), "Roughness")
                else:
                    texture_node(made, board_color(), "Base Color")
                textured[made.name] = made
            box_uv(obj)


# Shapes. Each is centred on its own origin, which is the part's `position`.


def add_box(mesh, dims: dict, at=(0, 0, 0)) -> None:
    verts = bmesh.ops.create_cube(mesh, size=1.0)["verts"]
    bmesh.ops.scale(mesh, vec=(dims["x"] * MM, dims["y"] * MM, dims["z"] * MM), verts=verts)
    bmesh.ops.translate(mesh, vec=Vector(at) * MM, verts=verts)
    if dims.get("corner_radius"):
        # The four edges that run along Z. Rounding them cuts inside the box, so its size stays the plan's.
        upright = [
            edge
            for edge in {edge for vert in verts for edge in vert.link_edges}
            if abs(edge.verts[0].co.z - edge.verts[1].co.z) > dims["z"] * MM / 2
        ]
        bmesh.ops.bevel(
            mesh,
            geom=upright,
            offset=dims["corner_radius"] * MM,
            segments=CORNER_SEGMENTS,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )


def add_cylinder(mesh, dims: dict, at=(0, 0, 0)) -> None:
    radius = dims["diameter"] / 2 * MM
    verts = bmesh.ops.create_cone(
        mesh,
        cap_ends=True,
        cap_tris=False,
        segments=SEGMENTS,
        radius1=radius,
        radius2=radius,
        depth=dims["thickness"] * MM,
    )["verts"]
    bmesh.ops.translate(mesh, vec=Vector(at) * MM, verts=verts)


def add_ring(mesh, dims: dict, at=(0, 0, 0)) -> None:
    outer, inner, half = (
        dims["diameter"] / 2 * MM,
        dims["inner_diameter"] / 2 * MM,
        dims["thickness"] / 2 * MM,
    )
    origin = Vector(at) * MM
    rows = []
    for i in range(SEGMENTS):
        c, s = math.cos(2 * math.pi * i / SEGMENTS), math.sin(2 * math.pi * i / SEGMENTS)
        rows.append(
            tuple(
                mesh.verts.new(origin + Vector((radius * c, radius * s, z)))
                for radius, z in ((outer, half), (outer, -half), (inner, half), (inner, -half))
            )
        )
    for i in range(SEGMENTS):
        (ot, ob, it, ib), (ot2, ob2, it2, ib2) = rows[i], rows[(i + 1) % SEGMENTS]
        mesh.faces.new((ob, ob2, ot2, ot))  # outer wall
        mesh.faces.new((it, it2, ib2, ib))  # inner wall
        mesh.faces.new((ot, ot2, it2, it))  # top
        mesh.faces.new((ib, ib2, ob2, ob))  # bottom
    bmesh.ops.recalc_face_normals(mesh, faces=mesh.faces[:])


SHAPES = {"box": add_box, "plate": add_box, "cylinder": add_cylinder, "disc": add_cylinder, "ring": add_ring}


def primitive_object(part: dict, pieces: list[dict]) -> bpy.types.Object:
    """One mesh object from one or more primitives; a piece may sit at an `offset` from the part's origin."""
    mesh = bmesh.new()
    try:
        for piece in pieces:
            try:
                SHAPES[piece["shape"]](mesh, piece["dims"], piece.get("offset", (0, 0, 0)))
            except KeyError as missing:
                raise PlanError(
                    f"part {part['id']!r}: shape {piece.get('shape')!r} needs {missing} in its dims",
                    part["id"],
                ) from None
        soften(mesh)
        data = bpy.data.meshes.new(part["id"] + "_mesh")
        mesh.to_mesh(data)
    finally:
        mesh.free()
    data.materials.append(material(part["material"]))
    made = bpy.data.objects.new(part["id"], data)
    bpy.context.scene.collection.objects.link(made)
    # Smooth shading alone would bend the light across a box's flat faces. Normals weighted by face area
    # keep the big faces flat and let only the rounded edges turn; the export applies the modifier.
    made.modifiers.new("normals", "WEIGHTED_NORMAL").keep_sharp = False
    return made


def soften(mesh: bmesh.types.BMesh) -> None:
    """Round every sharp edge a little and shade the mesh smooth.

    A shape with razor edges catches no light on them: a metal box then reads as a flat drawing. The rounding
    is at most BEVEL_MM wide and never more than BEVEL_SHARE of the shape's thinnest side, so a 0.3 mm label
    keeps its faces, and it cuts inside the shape, so the part's bounding box stays the plan's.
    """
    low = [min(vert.co[i] for vert in mesh.verts) for i in range(3)]
    high = [max(vert.co[i] for vert in mesh.verts) for i in range(3)]
    thinnest = min(high[i] - low[i] for i in range(3))
    width = min(BEVEL_MM * MM, thinnest * BEVEL_SHARE)
    sharp = [
        edge for edge in mesh.edges if len(edge.link_faces) == 2 and edge.calc_face_angle(0.0) > SHARP_ANGLE
    ]
    if sharp and width > 0:
        bmesh.ops.bevel(
            mesh,
            geom=sharp,
            offset=width,
            segments=BEVEL_SEGMENTS,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    for face in mesh.faces:
        face.smooth = True


def asset_object(part: dict, path: Path) -> bpy.types.Object:
    """Import assets/<asset_ref>.glb and join its meshes into one object, so the part stays one node."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    names = [obj.name for obj in bpy.data.objects if obj not in before]
    meshes = [bpy.data.objects[name] for name in names if bpy.data.objects[name].type == "MESH"]
    if not meshes:
        raise PlanError(f"part {part['id']!r}: asset {path.name} holds no mesh", part["id"])
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for name in names:
        leftover = bpy.data.objects.get(name)
        if leftover is not None and leftover != joined:
            bpy.data.objects.remove(leftover, do_unlink=True)
    for key in list(joined.keys()):
        del joined[key]  # the model's own custom properties would be exported as extras
    joined.name = part["id"]
    return joined


def build_part(part: dict, assets: Path, placeholders: dict, attribution: list[dict]) -> bpy.types.Object:
    if part["shape"] == "cached_asset":
        ref = part.get("asset_ref")
        if not isinstance(ref, str) or not ASSET_NAME.fullmatch(ref):
            raise PlanError(f"part {part['id']!r}: asset_ref {ref!r} is not a plain asset name", part["id"])
        file = assets / f"{ref}.glb"
        if file.is_file():
            credit = assets / f"{ref}.json"
            if not credit.is_file():
                raise PlanError(
                    f"part {part['id']!r}: asset {ref!r} has no credit file {credit.name}", part["id"]
                )
            made = asset_object(part, file)
            entry = json.loads(credit.read_text())
            if entry not in attribution:
                attribution.append(entry)
        elif ref in placeholders:
            log(f"asset {ref!r} is not in {assets}: part {part['id']!r} is built as a placeholder shape")
            made = primitive_object(part, placeholders[ref])
        else:
            raise PlanError(
                f"part {part['id']!r}: no asset or placeholder named {ref!r} in {assets}", part["id"]
            )
    elif part["shape"] in SHAPES:
        # A part with pieces is drawn as them; its own shape and dims are then only the box they fill.
        made = primitive_object(
            part, part.get("pieces") or [{"shape": part["shape"], "dims": part.get("dims", {})}]
        )
    else:
        raise PlanError(f"part {part['id']!r} has the unknown shape {part['shape']!r}", part["id"])
    if made.name != part["id"]:
        # Blender cuts a name at 63 bytes and renames a clash; the viewer finds nodes by the exact id.
        raise PlanError(
            f"part id {part['id']!r} cannot be a node name: Blender made it {made.name!r}", part["id"]
        )
    made.location = Vector(part["position"]) * MM
    made.rotation_mode = (
        "XYZ"  # an imported glTF object arrives in quaternion mode, which ignores Euler angles
    )
    made.rotation_euler = Euler([math.radians(a) for a in part.get("rotation_deg") or (0, 0, 0)], "XYZ")
    # Custom properties become glTF `extras`. Only what the ScenePlan carries.
    made["part_id"], made["shape"], made["material"] = part["id"], part["shape"], part["material"]
    if part["shape"] == "cached_asset":
        made["asset_ref"] = part["asset_ref"]
    return made


def box_mm(obj: bpy.types.Object) -> dict:
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min": [min(corner[i] for corner in corners) / MM for i in range(3)],
        "max": [max(corner[i] for corner in corners) / MM for i in range(3)],
    }


def export_glb(path: Path) -> None:
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_extras=True,
        export_apply=True,
        export_yup=True,
        export_animations=False,
    )


def render_thumbnail(path: Path, boxes: dict, device_ids: list[str]) -> None:
    """A 640 x 480 picture of the assembled device. Cycles on CPU: EEVEE needs a GPU."""
    scene = bpy.context.scene
    ids = device_ids or list(boxes)
    low = [min(boxes[pid]["min"][i] for pid in ids) for i in range(3)]
    high = [max(boxes[pid]["max"][i] for pid in ids) for i in range(3)]
    target = Vector([(low[i] + high[i]) / 2 for i in range(3)]) * MM
    camera = bpy.data.objects.new("thumbnail_camera", bpy.data.cameras.new("thumbnail_camera"))
    scene.collection.objects.link(camera)
    camera.location = target + Vector(CAMERA_OFFSETS_MM["iso_front"]) * MM
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.clip_start, camera.data.clip_end = 0.01, 10.0
    # A studio: a floor to stand on, three area lights (key, fill, rim) that metal also reflects, and a sky
    # that runs from a bright top to a dim horizon so a mirror has something to show.
    size = max(high[i] - low[i] for i in range(3)) * MM
    extras = [camera]
    floor = bpy.data.objects.new("thumbnail_floor", bpy.data.meshes.new("thumbnail_floor"))
    mesh = bmesh.new()
    bmesh.ops.create_grid(mesh, x_segments=1, y_segments=1, size=size * 6)
    mesh.to_mesh(floor.data)
    mesh.free()
    floor.location = (target.x, target.y, low[2] * MM - 0.0002)
    grey = bpy.data.materials.new("thumbnail_floor")
    grey.use_nodes = True
    grey.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.43, 0.45, 1)
    grey.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    floor.data.materials.append(grey)
    scene.collection.objects.link(floor)
    extras.append(floor)
    # (name, offset from the target in units of `size`, irradiance at the target in W/m2, width in `size`)
    for name, at, irradiance, width in (
        ("key", (-0.9, -1.0, 1.4), 5.0, 1.6),
        ("fill", (1.5, -0.6, 0.7), 1.5, 2.0),
        ("rim", (0.6, 1.6, 0.9), 4.0, 1.2),
    ):
        lamp = bpy.data.objects.new(f"thumbnail_{name}", bpy.data.lights.new(f"thumbnail_{name}", "AREA"))
        lamp.location = target + Vector(at) * size * 1.5
        lamp.data.energy = irradiance * math.pi * (lamp.location - target).length ** 2  # a small area source
        lamp.data.size = width * size
        lamp.rotation_euler = (target - lamp.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lamp)
        extras.append(lamp)
    world = bpy.data.worlds.new("thumbnail_world")
    world.use_nodes = True
    tree = world.node_tree
    coord, split = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeSeparateXYZ")
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    tree.links.new(coord.outputs["Generated"], split.inputs[0])
    tree.links.new(split.outputs["Z"], ramp.inputs["Fac"])
    elements = ramp.color_ramp.elements
    elements[0].color, elements[1].color = (0.05, 0.055, 0.065, 1), (0.9, 0.93, 1.0, 1)
    elements.new(0.5).color = (0.45, 0.47, 0.5, 1)
    tree.links.new(ramp.outputs["Color"], tree.nodes["Background"].inputs["Color"])
    tree.nodes["Background"].inputs["Strength"].default_value = 0.8
    scene.world, scene.camera = world, camera
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = THUMBNAIL_SAMPLES
    scene.cycles.use_denoising = True  # OpenImageDenoise, on the CPU
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.render.resolution_x, scene.render.resolution_y = THUMBNAIL_PX
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    for extra in extras:
        bpy.data.objects.remove(extra, do_unlink=True)


def run(in_dir: Path, out_dir: Path) -> None:
    plan = json.loads((in_dir / "scene_plan.json").read_text())
    steps = json.loads((in_dir / "step_graph.json").read_text())["steps"]
    product = json.loads((in_dir / "verified_product.json").read_text())
    table = in_dir / "dimensions.json"
    dimensions = json.loads(table.read_text()) if table.is_file() else None
    parts, export = plan["parts"], plan.get("export", {})

    check_unique_ids(parts)
    check_parents(parts)
    check_shapes(parts)

    assets = assets_dir()
    placeholder_file = assets / "placeholders.json"
    placeholders = json.loads(placeholder_file.read_text()) if placeholder_file.is_file() else {}
    attribution: list[dict] = []

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects = {part["id"]: build_part(part, assets, placeholders, attribution) for part in parts}
    bpy.context.view_layer.update()
    for part in parts:
        if part.get("parent"):
            child, parent = objects[part["id"]], objects[part["parent"]]
            child.parent = parent
            child.matrix_parent_inverse = (
                parent.matrix_world.inverted()
            )  # the child keeps its world transform
    bpy.context.view_layer.update()
    for part in parts:
        world = objects[part["id"]].matrix_world.translation / MM
        if (world - Vector(part["position"])).length > POSITION_TOLERANCE_MM:
            raise PlanError(
                f"part {part['id']!r} ended at {[round(v, 3) for v in world]}, not at its plan position",
                part["id"],
            )

    boxes = {part["id"]: box_mm(objects[part["id"]]) for part in parts}
    envelope = envelope_of(product, dimensions)
    if envelope:
        check_envelope(parts, boxes, envelope)
    else:
        log("no product.dimensions_mm and no dimensions.json envelope: the envelope check is skipped")

    files = {"glb_key": "model.glb", "exploded_glb_key": None, "usdz_key": None, "thumbnail_key": None}
    # Fail on a bad step before any file is written.
    manifest = build_manifest(parts, steps, boxes, files, attribution)

    out_dir.mkdir(parents=True, exist_ok=True)
    export_glb(out_dir / files["glb_key"])
    if export.get("thumbnail", True) or export.get("usdz_exploded", True):
        dress_for_ar(objects)  # after model.glb, which keeps the plain materials
    if export.get("thumbnail", True):
        files["thumbnail_key"] = "thumbnail.png"
        device = [part["id"] for part in parts if not is_bench_item(part)]
        render_thumbnail(out_dir / files["thumbnail_key"], boxes, device)
    if export.get("usdz_exploded", True):
        files["exploded_glb_key"], files["usdz_key"] = "model_exploded.glb", "model_exploded.usdz"
        # A child rides with its parent, so each object moves by its own vector only.
        for entry in manifest["parts"]:
            objects[entry["id"]].location += Vector(entry["explode_vector"]) * EXPLODE_MM * MM
        bpy.context.view_layer.update()
        export_glb(out_dir / files["exploded_glb_key"])
        bpy.ops.wm.usd_export(filepath=str(out_dir / files["usdz_key"]))
    manifest.update(files)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    log(f"built {len(parts)} parts and {len(steps)} steps into {out_dir}")


def main(argv: list[str]) -> int:
    args = argv[argv.index("--") + 1 :] if "--" in argv else argv[1:]
    if len(args) != 2:
        print("usage: worker.py -- <in_dir> <out_dir>", file=sys.stderr)
        return 2
    in_dir, out_dir = Path(args[0]), Path(args[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in OUTPUTS:
        (out_dir / name).unlink(missing_ok=True)  # nothing of an earlier run may pass for this one's result
    try:
        try:
            run(in_dir, out_dir)
        except (KeyError, TypeError, ValueError, OSError) as broken:
            traceback.print_exc()
            raise PlanError(
                f"the inputs cannot be read as a plan: {type(broken).__name__}: {broken}"
            ) from broken
    except PlanError as error:
        for name in OUTPUTS:
            (out_dir / name).unlink(missing_ok=True)
        text = json.dumps(error.as_json())
        (out_dir / "error.json").write_text(text + "\n")
        print(text, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
