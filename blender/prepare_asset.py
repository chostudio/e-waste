"""Turn a tool model from outside into an asset the worker can load (assets/ASSETS.md, "Preparing a model").

Run in Blender, once per model, by hand:

  blender -b --factory-startup --python-exit-code 1 --python blender/prepare_asset.py -- \
      <in.glb> <out.glb> --length-mm 160 --along z --tip -1 [--thin 0.68] [--texture 512]

What the worker and the viewer need from an asset, and what this script makes of any model:

- real size in metres: the model is scaled so that its longest side is --length-mm; --thin scales the two
  other sides again, for a model that came out thicker than the real tool;
- its longest side along --along (x, y or z of Blender's Z-up axes), with the thin end, the tip, towards
  --tip (1 or -1) on that axis; of the two other sides the flatter one ends up vertical when the tool lies
  down (--along x or y), so a flat tool rests on its wide face;
- its origin in the middle of its box: the viewer treats a part's node origin as the middle of its box;
- one mesh with one material that is not metallic unless the file says so, shaded smooth, and a texture no
  larger than --texture pixels, stored as JPEG, so the baked demo model stays small on a phone.

It is not part of the worker and is never run for a job.
"""

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

AXES = {"x": 0, "y": 1, "z": 2}
END_SHARE = 6  # the last sixth of the tool at each end is measured to tell the tip from the handle


def arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="prepare_asset.py")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--length-mm", type=float, required=True)
    parser.add_argument("--along", choices=sorted(AXES), default="z")
    parser.add_argument("--tip", type=int, choices=(1, -1), default=-1)
    parser.add_argument("--thin", type=float, default=1.0)
    parser.add_argument("--texture", type=int, default=512)
    return parser.parse_args(argv)


def bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    points = [vertex.co for vertex in obj.data.vertices]
    low = Vector(min(point[i] for point in points) for i in range(3))
    high = Vector(max(point[i] for point in points) for i in range(3))
    return low, high


def apply(obj: bpy.types.Object, matrix: Matrix) -> None:
    obj.data.transform(matrix)
    obj.data.update()


def one_mesh() -> bpy.types.Object:
    meshes = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    if not meshes:
        raise SystemExit("the file holds no mesh")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(joined.material_slots) > 1:
        # Each material becomes its own glTF primitive, and the viewer measures a tool by its first one.
        raise SystemExit(
            f"the model has {len(joined.material_slots)} materials; bake it to one before preparing it"
        )
    return joined


def tip_sign(obj: bpy.types.Object, axis: int) -> int:
    """1 or -1: the end of `axis` where the model is thinner, measured over the last sixth at each end.

    The measure is the one the viewer uses to find a tool's tip (web/src/viewer/tools.ts, tipSign): the
    furthest a point of that end lies from the model's long axis. Keep the two the same, or a tool is laid
    down by one end here and stood up on the other there.
    """
    low, high = bounds(obj)
    middle = (low + high) / 2
    end = (high[axis] - low[axis]) / END_SHARE
    others = [i for i in range(3) if i != axis]
    reach = [0.0, 0.0]
    for vertex in obj.data.vertices:
        width = math.hypot(*(vertex.co[i] - middle[i] for i in others))
        if vertex.co[axis] <= low[axis] + end:
            reach[0] = max(reach[0], width)
        if vertex.co[axis] >= high[axis] - end:
            reach[1] = max(reach[1], width)
    return -1 if reach[0] < reach[1] else 1


def orient(obj: bpy.types.Object, along: int, tip: int) -> None:
    """Turn the model so that its longest side runs along `along`, tip towards `tip`, flat side down."""
    low, high = bounds(obj)
    size = high - low
    longest = max(range(3), key=lambda i: size[i])
    unit = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))]
    turn = (unit[longest] * tip_sign(obj, longest)).rotation_difference(unit[along] * tip)
    apply(obj, turn.to_matrix().to_4x4())
    if along != AXES["z"]:
        # Lying down: of the two other sides, the smaller one is the tool's thickness and goes vertical.
        low, high = bounds(obj)
        size = high - low
        across = next(i for i in range(3) if i not in (along, AXES["z"]))
        if size[AXES["z"]] > size[across]:
            apply(obj, Matrix.Rotation(math.pi / 2, 4, unit[along]))


def resize(obj: bpy.types.Object, along: int, length_m: float, thin: float) -> None:
    low, high = bounds(obj)
    factor = length_m / (high[along] - low[along])
    scale = Vector((factor * thin, factor * thin, factor * thin))
    scale[along] = factor
    apply(obj, Matrix.Diagonal(scale).to_4x4())
    low, high = bounds(obj)
    apply(obj, Matrix.Translation(-(low + high) / 2))


def finish_material(obj: bpy.types.Object, texture: int) -> None:
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    for slot in obj.material_slots:
        if slot.material is None or not slot.material.use_nodes:
            continue
        for node in slot.material.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                # A glTF file with no metallicFactor means "fully metallic", which turns black plastic into
                # dark chrome. Keep a value only when something feeds it.
                if not node.inputs["Metallic"].is_linked:
                    node.inputs["Metallic"].default_value = 0.0
                if not node.inputs["Roughness"].is_linked:
                    node.inputs["Roughness"].default_value = 0.55
            if node.type == "TEX_IMAGE" and node.image is not None:
                width, height = node.image.size
                if max(width, height) > texture:
                    share = texture / max(width, height)
                    node.image.scale(max(1, round(width * share)), max(1, round(height * share)))


def main(argv: list[str]) -> int:
    args = arguments(argv[argv.index("--") + 1 :] if "--" in argv else argv[1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.source))
    obj = one_mesh()
    orient(obj, AXES[args.along], args.tip)
    resize(obj, AXES[args.along], args.length_mm / 1000, args.thin)
    finish_material(obj, args.texture)
    obj.name = args.target.stem
    for key in list(obj.keys()):
        del obj[key]
    args.target.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(args.target),
        export_format="GLB",
        export_apply=True,
        export_yup=True,
        export_animations=False,
        export_image_format="JPEG",
        export_image_quality=85,
    )
    low, high = bounds(obj)
    size = " x ".join(str(round((high[i] - low[i]) * 1000, 1)) for i in range(3))
    print(f"prepare_asset: {args.target.name} is {size} mm, tip {args.tip:+d} on {args.along}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
