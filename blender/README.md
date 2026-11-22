# Blender worker

`worker.py` turns a ScenePlan into the files the viewer and AR use. Built with Claude Code on 2026-11-20 from `docs/kiro-inputs/bpy-worker.md` (requirements 1 to 9), not in Kiro.

| File | Holds |
|---|---|
| `worker.py` | the Blender part: shapes, materials, parenting, export, thumbnail |
| `scene_rules.py` | everything decided from numbers, with no Blender: ids, the envelope, explode vectors, camera presets, the manifest |
| `tests/test_scene_rules.py` | tests of those rules; they run anywhere |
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

`<in_dir>` holds `scene_plan.json`, `step_graph.json`, `verified_product.json` and, optionally, `dimensions.json`. `<out_dir>` gets `model.glb`, `model_exploded.glb`, `model_exploded.usdz`, `thumbnail.png` and `manifest.json`. The manifest's four `*_key` values are those file names; whoever stores the files elsewhere rewrites the keys.

A plan that cannot be built ends with exit code 1 and `<out_dir>/error.json`: `{"error": "...", "part": "<part id>"}`.

## Rules the spec input leaves open, and what the worker does

- **Camera presets.** A StepGraph step names a `focus` part and an `angle`. A teardown step looks at the part where it is before the step; a build step, where it is after. The camera stands at a fixed offset per angle (`CAMERA_OFFSETS_MM`). A preset is named `<angle>_<focus>`, with `build_` in front for a build step. These rules reproduce the hand-written `schemas/examples/hdd_demo/model_manifest.json` exactly; `side` is the one angle that file never uses.
- **Exploded pose.** Each part sits 80 mm times its explode vector away, as the manifest schema says for the viewer's slider at 1. A child also rides with its parent. Since 2026-11-21 a vector's length is the part's place in the teardown order (1 for the first part out, 1/n for the last of n): with unit vectors the parts that lift the same way rose together, and the lid still covered the platter in the exploded files.
- **Asset models.** See `assets/ASSETS.md`. Since 2026-11-22 the two tool models are in the repository (AI-generated, with that word in their credit); a tool whose file is missing is drawn as a placeholder shape. `prepare_asset.py` in this folder turns a model from outside into what the worker loads: real size, origin in the middle of its box, the tip the right way, a small texture.

## Not done

- glTF-Validator and glTF Transform compression (`.kiro/steering/blender.md`, "Post-process").
- The backend side: starting this worker from the modeling queue (`BLENDER_RUNNER=podman`) and moving files to S3. The `bpy_worker` stage is still a stand-in that serves `fixtures/demo/model/`.
- Requirement 9 asks for under 60 seconds on 2 vCPU; it was timed on a 4-core VPS only.

## Checks on 2026-11-22

After the demo scene gained walls, lid screws and a label (29 parts), the explode rule changed and the two tool models arrived: 33 rule tests and 23 bake tests pass with Blender 5.2.3 (`bpy` wheel) on the VPS. `scene_rules.py` has had no mutation run since the explode rule changed.

## Checks on 2026-11-20

- 30 rule tests and 22 bake tests pass with Blender 5.2.3 (`bpy` wheel) on the VPS; the demo plan bakes in about 3 seconds there.
- Mutation tests of `scene_rules.py` (`uv run --no-project --with mutmut --with pytest --with hypothesis mutmut run` in this folder): 366 mutants, 346 killed, 19 survived, 1 timed out (a parent-cycle mutant that loops). The survivors were not looked at one by one.
- `worker.py` has no mutation run: its tests need Blender.
