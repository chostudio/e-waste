# Spec input: bpy-worker

**Built on 2026-11-20 with Claude Code, not in Kiro:** `blender/README.md`. The runner of the contract below followed on 2026-11-22, in `backend/agents/bpy_worker/`: `none`, a `local` subprocess runner that the contract did not name, and `podman` (written, never run against Podman); `openshift-job` is refused. The rest of this page is the original input.

Paste the section below into a new Kiro spec (design-first) named `bpy-worker`. The steering file `.kiro/steering/blender.md` loads automatically for `blender/**`. The `blender-dev` custom agent in `.kiro/agents/` is set up for this work.

---

Build the headless Blender worker.

- **Input:** a `ScenePlan` (`schemas/scene_plan.schema.json`), the `StepGraph`, the device envelope `VerifiedProduct.product.dimensions_mm`, and, when the job's category template names one, its dimension table.
- **Output:** a static GLB, an exploded GLB and an exploded USDZ, a thumbnail, and a `ModelManifest` (`schemas/model_manifest.schema.json`).

It runs as `blender -b --factory-startup --python-exit-code 1 --python blender/worker.py -- <in_dir> <out_dir>`, where `<in_dir>` holds `scene_plan.json`, `step_graph.json`, `verified_product.json` and, when there is one, the dimension table as `dimensions.json`. Without `--python-exit-code 1`, an uncaught exception would still exit 0. It executes the plan with fixed code and never runs model-written Python.

**Requirements (EARS).**

1. THE worker SHALL create one object per ScenePlan part, named with the part id. It SHALL build parametric shapes (`box`, `cylinder`, `disc`, `ring`, `plate`) from `dims`, and load `cached_asset` parts (tools and build extras) from `assets/`. `position` and `rotation_deg` are in device (world) coordinates even when `parent` is set: `parent` only groups nodes, and the worker SHALL keep each child's world transform when it parents it. WHERE a box or plate has `corner_radius`, it SHALL round the four upright corners inside the box. WHERE a part has `pieces`, it SHALL build them into the part's one mesh in place of the part's own shape, and SHALL refuse the plan when a piece reaches outside the part's own shape and dims (added 2026-12-01, built with Claude Code).
2. THE worker SHALL store each part's ScenePlan metadata as custom properties, so it exports to glTF `extras`: `part_id` (the ScenePlan `id`), `shape` and `material`, plus `asset_ref` for `cached_asset` parts. It SHALL store nothing the ScenePlan does not carry: salvage value and sources stay in the PartsList, which the worker never reads.
3. THE worker SHALL export a static GLB of the assembled device with no animations, converting millimetres to metres, and write its key to `glb_key`.
4. THE worker SHALL compute each part's bounding box in millimetres and its explode vector, and write both to the manifest. Tools (`cached_asset` parts that are not `inv_` items), build extras (`inv_` ids) and static context parts get a zero vector. Every other part gets the direction of the `anim.vector_mm` of the first teardown step whose `anim.target` is that part and whose `anim.type` is `translate`, or a zero vector when no such step exists. The vector's length is the part's place in the teardown order: 1 for the first part the steps take out and 1/n for the last of n, falling evenly, so that parts which leave the same way separate in the exploded pose instead of rising together (changed on 2026-11-21; every such vector had length 1 before, and the lid still covered the platter). That length is where the part ends up: a child's own vector is what is left after the travel of its nearest moved ancestor, because the viewer and the exploded files add a parent's offset to its child's. A translate of no length is not a part's first translate. The worker reads no PartsList, so `access_path` is not an input.
5. THE worker SHALL copy each StepGraph step's `anim` and a camera preset name into `manifest.steps`, and write camera presets as `{position, target}`.
6. WHEN `export.usdz_exploded` is true (the default), THE worker SHALL export one static exploded pose twice: as a GLB for Android Scene Viewer (`exploded_glb_key`) and as a USDZ for AR Quick Look (`usdz_key`). Otherwise both keys are null.
7. WHEN `export.thumbnail` is true, THE worker SHALL render a 640 x 480 px thumbnail with Cycles on CPU, denoised.
8. THE worker SHALL exit non-zero, with a JSON error naming the part, when a device part falls more than 10% outside the envelope, or when an id is duplicated. The envelope is `VerifiedProduct.product.dimensions_mm`, which the schema does not require. When it is missing, the worker SHALL use the `envelope` of `dimensions.json` (x, y, z read as w, h, d), and with neither it SHALL skip the envelope check and log a warning instead of failing. The envelope follows the ScenePlan coordinate convention: x in [-w/2, w/2], y in [-h/2, h/2], z in [0, d]. Build extras (`inv_` ids) and tools (`cached_asset` parts that are not `inv_` items) rest on a bench beside the device and are exempt, as in the `modeler` spec input's requirement 2. Static context parts are device parts and are checked.
9. THE worker SHALL finish the demo HDD plan in under 60 seconds on 2 vCPU, so the Job's 600-second deadline never fires.

**Properties and tests.**

- For any valid ScenePlan, every part id appears once in the manifest.
- Both GLBs pass glTF-Validator with zero errors.
- Node names equal the part ids, and each node's `extras.part_id` equals its name, in both GLBs.
- For any plan, the envelope check rejects a device part placed more than 10% outside the envelope and never rejects a tool or an `inv_` extra, wherever it sits.
- For any plan, every object's world position equals its ScenePlan `position`, with or without a `parent`.
- For any plan and StepGraph, a tool, an `inv_` extra or a part that no teardown step translates has a zero explode vector, and every other part's vector points along its first teardown `translate`; the lengths of those vectors, in teardown order, fall evenly from 1 to 1/n.

The demo plan is `schemas/examples/hdd_demo/scene_plan.json`. Its sizes come from `templates/dimensions/hdd_35.json`, the file that the `hdd_35` category template's `dimensions_ref` names.

**Runner contract (already used by `deploy/`).** The modeling worker starts the bpy worker according to `BLENDER_RUNNER`: `none` (tests: skip Blender, use the pre-baked demo files), `podman` (judges' VM: one container from `BLENDER_IMAGE` through the Podman socket, sharing the `BLENDER_WORK_VOLUME` volume), or `openshift-job` (create a Job from `deploy/openshift/templates/blender-job.yaml`, replacing `IN_PREFIX` and `OUT_PREFIX` with the job's S3 prefixes and using `APP_IMAGE` for the fetch and upload containers). The worker container itself never holds S3 credentials.

**Out of scope.** Baked per-step clips. They are a stretch goal: AR plays only one timeline, and the viewer builds the step clips.
