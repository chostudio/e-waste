"""Render the teardown of our Blender film again through one camera straight above the bench, the way the real
clip is filmed, so the atlas can compare the same view of both.

    python render_top.py <scene.blend> <out dir> [first last step [texture root]]   (bpy 5.2 as a Python module)

The scene is the Cycles copy of film v1 (work/blender/evolution/08-cycles/scene.blend). The camera hangs over the
drive's middle with the drive's long side upright and filling about half the picture's height, as in the real
clip. Collections kept in the file for side-by-side experiments (painted and generated variants) are hidden; the
film's own look, lights and bench stay as they are. Cycles on the CPU, 640 x 360, 32 samples, denoised; depth of
field and motion blur off. Writes <out dir>/0000.png ... and <out dir>/frames.txt (the scene frame of each picture).
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

DRIVE = "vD_base"  # the drive body the film shows (collection "Rebuilt D")
EXPERIMENTS = ("Painted", "Compare", "AI shell")  # collection names that never appear in the film
DRIVE_SHARE = 0.5  # the drive's long side over the picture's height, as in the real clip
LENS, SENSOR = 35.0, 36.0  # mm


def relink(root: Path) -> None:
    """The scene points at textures by absolute path on the laptop; on another machine the same files sit under
    `root` with their path inside the repository kept (…/e-waste/<path> becomes root/<path>)."""
    missing = []
    for im in bpy.data.images:
        if im.source != "FILE" or im.packed_file or Path(bpy.path.abspath(im.filepath)).exists():
            continue
        tail = im.filepath.split("/e-waste/", 1)[-1]
        if (root / tail).exists():
            im.filepath = str(root / tail)
            im.reload()
        else:
            missing.append(im.name)
    print("missing images:", missing or "none")


def top_camera(scene) -> bpy.types.Object:
    drive = bpy.data.objects[DRIVE]
    corners = [drive.matrix_world @ Vector(c) for c in drive.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    centre = (lo + hi) / 2
    along_x = (hi.x - lo.x) >= (hi.y - lo.y)
    long_side = max(hi.x - lo.x, hi.y - lo.y)
    view_h = long_side / DRIVE_SHARE
    view_w = view_h * 16 / 9
    data = bpy.data.cameras.new("atlas_top")
    data.lens, data.sensor_width, data.sensor_fit = LENS, SENSOR, "HORIZONTAL"
    data.dof.use_dof = False
    cam = bpy.data.objects.new("atlas_top", data)
    scene.collection.objects.link(cam)
    cam.location = (centre.x, centre.y, hi.z + view_w / 2 / (SENSOR / 2 / LENS))
    cam.rotation_euler = (0, 0, math.pi / 2 if along_x else 0)  # picture's up runs along the drive's long side
    return cam


def main() -> None:
    blend, out = sys.argv[1], Path(sys.argv[2])
    first, last, step = (int(a) for a in sys.argv[3:6]) if len(sys.argv) > 5 else (1, 1261, 12)
    bpy.ops.wm.open_mainfile(filepath=blend)
    scene = bpy.context.scene
    relink(Path(sys.argv[6]) if len(sys.argv) > 6 else Path(blend).parent / "repo")
    for coll in bpy.data.collections:
        if coll.name.startswith(EXPERIMENTS):
            coll.hide_render = True

    scene.frame_set(first)
    cam = top_camera(scene)
    # The film switches cameras with timeline markers; a marker emptied of its camera still switches, so drop them.
    scene.timeline_markers.clear()
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.render.use_freestyle = False
    scene.render.use_motion_blur = False
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 640, 360, 100
    scene.render.image_settings.file_format = "PNG"

    out.mkdir(parents=True, exist_ok=True)
    done = []
    for n, f in enumerate(range(first, last + 1, step)):
        scene.frame_set(f)
        scene.render.filepath = str(out / f"{n:04d}.png")
        bpy.ops.render.render(write_still=True)
        done.append(f)
        print("frame", f, flush=True)
    (out / "frames.txt").write_text("\n".join(map(str, done)))
    print("camera at", tuple(round(c, 3) for c in cam.location))


if __name__ == "__main__":
    main()
