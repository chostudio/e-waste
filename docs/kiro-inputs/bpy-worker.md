# Spec input: bpy-worker

Paste the section below into a new Kiro spec (design-first) named `bpy-worker`. The steering file `.kiro/steering/blender.md` loads automatically for `blender/**`.

---

Build the headless Blender worker.

- **Input:** a `ScenePlan` (`schemas/scene_plan.schema.json`) and the `StepGraph`.
- **Output:** a static GLB, an exploded USDZ, a thumbnail, and a `ModelManifest` (`schemas/model_manifest.schema.json`).

It runs as `blender -b --factory-startup --python blender/worker.py -- <plan.json> <out_dir>` and executes the plan with fixed code. It never runs model-written Python.

**Requirements (EARS).**

1. THE worker SHALL create one object per ScenePlan part, named with the part id. It SHALL build parametric shapes (`box`, `cylinder`, `disc`, `ring`, `plate`) from `dims`, and load `cached_asset` parts from `assets/`.
2. THE worker SHALL store each part's metadata as custom properties, so it exports to glTF `extras`.
3. THE worker SHALL export a static GLB with no animations, converting millimetres to metres.
4. THE worker SHALL compute each part's bounding box in millimetres and an explode vector from its `access_path` direction, and write both to the manifest.
5. THE worker SHALL copy each StepGraph step's `anim` and a camera preset name into `manifest.steps`, and write camera presets as `{position, target}`.
6. THE worker SHALL export one static exploded pose as USDZ.
7. WHEN `export.thumbnail` is true, THE worker SHALL render a 320 px thumbnail with Cycles on CPU.
8. THE worker SHALL exit non-zero, with a JSON error naming the part, when a part falls outside the device envelope by more than 10%, or when an id is duplicated.
9. THE worker SHALL finish the demo HDD plan in under 60 seconds on 2 vCPU, so the Job's 600-second deadline never fires.

**Properties and tests.**

- For any valid ScenePlan, every part id appears once in the manifest.
- The GLB passes glTF-Validator with zero errors.
- Node names equal the part ids.

The demo plan is built from `templates/dimensions/hdd_35.json`.

**Out of scope.** Baked per-step clips. They are a stretch goal: AR plays only one timeline, and the viewer builds the step clips.
