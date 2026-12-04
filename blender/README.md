# Blender worker

`worker.py` turns a ScenePlan into the files the viewer and AR use. Built with Claude Code on 2026-11-20 from `docs/kiro-inputs/bpy-worker.md` (requirements 1 to 9), not in Kiro.

| File | Holds |
|---|---|
| `worker.py` | the Blender part: shapes, materials, parenting, export, thumbnail |
| `scene_rules.py` | everything decided from numbers, with no Blender: ids, the envelope, explode vectors, camera presets, the manifest |
| `tests/test_scene_rules.py` | tests of those rules; they run anywhere |
| `fit.py` | how well a plan's parts fit, in millimetres, from the plan alone: how far a part reaches outside the device, how deep two parts cut into each other. `python fit.py <scene_plan.json> <width> <depth> <height>` prints the table |
| `tests/test_fit.py` | tests of the fit numbers, and that every example plan stays within 0.5 mm of overhang and 0.1 mm of clash |
| `tests/test_bake.py` | bakes real files; skipped unless Blender's Python module `bpy` is installed |
| `prepare_asset.py` | run by hand in Blender, once per tool model: makes a model from outside fit the worker and the viewer (`assets/ASSETS.md`). Not part of the worker, and it has no tests |

## Run

```bash
cd blender
uv run --no-project --with pytest --with hypothesis pytest tests                # rules only, a second
uv run --no-project --python 3.13 --with bpy==5.2.3 --with pytest --with jsonschema --with hypothesis pytest tests
uv run --no-project --python 3.13 --with bpy==5.2.3 python worker.py -- <in_dir> <out_dir>
```

The `bpy` wheel is a 384 MB download the first time. In the image the same script runs under `blender -b` (`deploy/containers/blender-entrypoint.sh`).

`<in_dir>` holds `scene_plan.json`, `step_graph.json`, `verified_product.json` and, optionally, `dimensions.json`. `<out_dir>` gets `model.glb`, `model_exploded.glb`, `model_exploded.usdz`, `thumbnail.png` and `manifest.json`. The manifest's four `*_key` values are those file names; whoever stores the files elsewhere rewrites the keys (the backend's bpy worker stage does, to `jobs/<job id>/model/<file name>`).

A plan that cannot be built ends with exit code 1 and `<out_dir>/error.json`: `{"error": "...", "part": "<part id>"}`.

## Rules the spec input leaves open, and what the worker does

- **Camera presets.** A StepGraph step names a `focus` part and an `angle`. A teardown step looks at the part where it is before the step; a build step, where it is after. The camera stands at a fixed offset per angle (`CAMERA_OFFSETS_MM`). A preset is named `<angle>_<focus>`, with `build_` in front for a build step. These rules reproduce the hand-written `schemas/examples/hdd_demo/model_manifest.json` exactly; `side` is the one angle that file never uses.
- **Exploded pose.** Each part sits 80 mm times its explode vector away, as the manifest schema says for the viewer's slider at 1. A child also rides with its parent. Since 2026-11-21 a vector's length is the part's place in the teardown order (1 for the first part out, 1/n for the last of n): with unit vectors the parts that lift the same way rose together, and the lid still covered the platter in the exploded files.
- **Softened edges.** Since 2026-11-22 the worker rounds every sharp edge of a parametric shape a little (`soften`: at most 0.5 mm, at most 22% of the shape's thinnest side, two steps), shades the shape smooth and exports normals weighted by face area. A box with razor edges catches no light on them and reads as a flat drawing; the part's bounding box does not change. The look was tried first in a hosted Blender scene (Higgsfield's 3D Jutsu, Blender 5.2), where a still took about two minutes to render, so nothing of the product depends on that service.
- **Materials and the thumbnail.** Since 2026-12-04 metals use their physical reflectance; the AR files (`model_exploded.glb`, `.usdz`) carry the clear coat of the board and the black plastic, a generated roughness map on `aluminium_brushed` and a colour map with traces, pads and chips on `pcb_green` (`dress_for_ar`), while `model.glb` stays untextured for the web viewer. The thumbnail is 640 x 480, 64 samples with OpenImageDenoise, lit by three area lights over a floor, the whole bake takes about 9 s on an M-series Mac.
- **Rounded corners and pieces.** Since 2026-12-01 a box or plate may carry `corner_radius` in its dims, which rounds its four upright corners, and a part may carry `pieces`: several primitives, each `{shape, dims, offset}`, built into the part's one mesh. The part's own shape and dims stay the box that every rule measures, and `check_shapes` (`scene_rules.py`) refuses a piece that reaches outside it. Pieces are not joined by a boolean: two that overlap need different heights, or their faces flicker.
- **Asset models.** See `assets/ASSETS.md`. Since 2026-11-22 the two tool models are in the repository (AI-generated, with that word in their credit); a tool whose file is missing is drawn as a placeholder shape. `prepare_asset.py` in this folder turns a model from outside into what the worker loads: real size, origin in the middle of its box, the tip the right way, a small texture.

## Not done

- glTF-Validator and glTF Transform compression (`.kiro/steering/blender.md`, "Post-process").
- The backend side is built since 2026-11-22 (`backend/agents/bpy_worker/`; `backend/README.md`, "The bpy worker stage"): the stage fills `<in_dir>`, starts this worker, stores the files under `jobs/<job id>/model/` in S3 and rewrites the manifest's keys. What it has and has not run:
  - `BLENDER_RUNNER=local` ran this worker through the bpy wheel (the third command above) in two backend tests on macOS arm64: the demo plan, and a plan with the lid moved out of the envelope, whose `error.json` the stage read. The same runner with a `blender -b` install has never run.
  - `BLENDER_RUNNER=podman`, the judges' VM, has never run against Podman: its tests check the API calls it sends to a fake socket.
  - `BLENDER_RUNNER=openshift-job` is not built; the stage refuses it.
  - The demo job still gets the files baked in `fixtures/demo/model/` and runs no Blender.
- Two of `worker.py`'s error messages hold an absolute path of the machine it runs on: "no asset or placeholder named ... in (the assets folder)", and "the inputs cannot be read as a plan: ..." when it wraps an `OSError`, whose text names the file. The backend cuts paths out of the text before a user sees it (`backend/agents/bpy_worker/run.py`, `failure`); the worker itself still writes them.
- Requirement 9 asks for under 60 seconds on 2 vCPU; it was timed on a 4-core VPS only.

## Checks on 2026-11-22

After the demo scene gained walls, lid screws and a label (29 parts), the explode rule changed and the two tool models arrived: 33 rule tests and 23 bake tests pass with Blender 5.2.3 (`bpy` wheel) on the VPS. `scene_rules.py` has had no mutation run since the explode rule changed.

## Checks on 2026-11-20

- 30 rule tests and 22 bake tests pass with Blender 5.2.3 (`bpy` wheel) on the VPS; the demo plan bakes in about 3 seconds there.
- Mutation tests of `scene_rules.py` (`uv run --no-project --with mutmut --with pytest --with hypothesis mutmut run` in this folder): 366 mutants, 346 killed, 19 survived, 1 timed out (a parent-cycle mutant that loops). The survivors were not looked at one by one.
- `worker.py` has no mutation run: its tests need Blender.
