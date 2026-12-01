# Spikes

Throwaway prototypes that de-risk decisions D2 and D3 before Kiro credits go into them. None of this code ships: the real worker and viewer are rebuilt in Kiro from `docs/kiro-inputs/bpy-worker.md` and `docs/kiro-inputs/web-client.md`. What the spikes proved is recorded here so the specs can rely on it.

## bpy-hdd: headless Blender builds the HDD and exports what the viewer needs

Ran on 2026-11-09 on a 4-core Ubuntu VPS, CPU only, with `uv run --python 3.13 --with bpy==5.2.3 python build_hdd.py hdd_35.json out`.

| Check | Result |
|---|---|
| Parametric parts from `templates/dimensions/hdd_35.json` | 9 objects named by part id (`base`, `lid`, `pcb`, `platter_1`, `platter_clamp`, `spindle_motor`, `head_arm`, `vcm_top_plate`, `vcm_magnet_bottom`) |
| GLB node names equal part ids, custom properties reach glTF `extras` | yes, verified by parsing the GLB JSON chunk |
| Static GLB size | 118 KB, no compression |
| Cycles CPU thumbnail, 16 samples, 320×240 | about 6 seconds |
| USDZ export of the exploded pose | 74 KB, Blender's own USD exporter |
| `manifest.json` validates against `schemas/model_manifest.schema.json` | yes (`schemas/examples/hdd_demo/model_manifest.json` started as this file and now covers the full 17-part, 16-step demo) |
| Whole run including the one-time 384 MB `bpy` download | under 5 minutes; the build itself takes seconds |

Caveats: the `bpy` wheel warns that MeshOptimizer is unavailable, so meshopt compression must happen in glTF Transform afterwards. The Cycles thumbnail is dark because the spike has one sun lamp and a dark world; the real worker needs a three-point light or an HDRI. The platter, clamp, magnet and arm sizes are placeholders marked `measure` in the dimension table.

## bpy-hdd, second run: the example ScenePlan builds, and matches the example manifest

`blender/worker.py` replaced this script on 2026-11-20, and `fixtures/demo/model/` now holds the worker's bake. What follows records the spike run.

The first run hard-codes 9 parts. The example chain in `schemas/examples/hdd_demo/` describes 17 parts and 16 steps, and nothing had built it. `build_from_plan.py` executes that `scene_plan.json` with fixed code, the way the real worker will. Ran on 2026-11-20 on the same VPS with `uv run --python 3.13 --with bpy==5.2.3 python build_from_plan.py ../../schemas/examples/hdd_demo out_plan`. The output is in `fixtures/demo/model/`.

| Check | Result |
|---|---|
| One object per ScenePlan part, named by part id | 17 objects: 11 device parts, 4 build extras (`inv_` ids), 2 tools |
| World position equals the plan's `position`, with and without a `parent` | yes, for all 17 (`head_flex_block` is parented to `head_arm`) |
| Envelope check: device parts within `VerifiedProduct.product.dimensions_mm` plus 10% | passes; tools and `inv_` extras are exempt |
| Bounding boxes and explode vectors against the hand-written `model_manifest.json` | equal for all 17 parts, within 0.05 mm and 0.002 |
| Manifest steps against the StepGraph: same ids, same `anim`, every camera preset defined, every target a scene part | yes, 16 steps |
| Node names and `extras.part_id` in the static and the exploded GLB | equal to the part ids in both |
| Written `manifest.json` against `schemas/model_manifest.schema.json` | valid |
| File sizes | static GLB 120 KB, exploded GLB 120 KB, exploded USDZ 81 KB |

What this run does not show:

- **The tools are placeholders.** `assets/` has no downloaded models (`assets/ASSETS.md`), so the screwdriver is two cylinders and the spudger a box, sized like the example manifest's boxes (209 mm and 120 mm long). The manifest's `attribution` list is therefore empty.
- **The drive does not look closed.** The plan draws the base as a 3 mm plate, so the model reads as two plates with the internals between them. The Modeler should add thin wall parts as static context parts.
- **The thumbnail is still dark.** Metallic materials need an environment map or three lights in Cycles too.
- **No viewer has loaded these files.** The first viewer spike handles only `translate` steps. This chain also has a `none` step, a `rotate` step, tool animations and a parented part.
- glTF-Validator was not run.

One trap for the worker spec: with the `bpy` wheel, `import bmesh` fails unless `import bpy` runs first.

## viewer: static GLB plus manifest gives the LEGO-style manual at runtime

Built with Vite 8, React 19.3, three 0.187, `@react-three/fiber` 9.8.2 and `@react-three/drei` 10.7.9. Checked on 2026-11-09 in desktop Chrome.

| Check | Result |
|---|---|
| Load GLB, map manifest part ids to scene nodes | all 9 parts found |
| Tap step k: snap every part to its pose after k−1, then animate step k | works; clicking step 6 then step 5 returns the head arm, as the spec requires |
| Ghosting: parts removed in earlier steps at 30% opacity | works (`depthWrite` off and `renderOrder` 1 for ghosts) |
| Outline on the moving part | drei `<Outlines>`, no postprocessing pass |
| Explode slider from manifest `explode_vector` | works |
| Camera preset per step | drei `CameraControls.setLookAt(..., true)` |
| AR link | `<a rel="ar" href="hdd_exploded.usdz">` with a thumbnail child, as Apple requires |
| Environment lighting | metallic parts render black without an environment map; `RoomEnvironment` through `PMREMGenerator` fixes it with no network fetch |

![step 5](viewer-step5.jpg) ![exploded](viewer-exploded.jpg)

Not yet checked: a real iPhone (Safari transparency sorting and AR Quick Look), a mid-range Android phone, and frame rate. Those are the week-1 phone tests in `docs/research/README.md`. One tooling note: the Claude desktop app's built-in browser pane renders nothing from R3F while the pane is hidden; test the viewer in a normal browser window.

Run locally: `cd spikes/viewer && npm install && npm run dev`. The GLB, USDZ, thumbnail and manifest in `public/` come from the bpy spike.
