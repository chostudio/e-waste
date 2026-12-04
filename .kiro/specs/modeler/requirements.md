# Requirements: Modeler and bpy worker

The Modeler reads a `VerifiedProduct`, a `PartsList`, a `StepGraph` and a dimension table, and writes a `ScenePlan` (`schemas/scene_plan.schema.json`). It writes no Blender code. The bpy worker (`blender/worker.py`) executes the plan with fixed code and writes the model files and a `ModelManifest` (`schemas/model_manifest.schema.json`). Both were first written outside Kiro, on 2026-11-20 to 2026-12-01, from the hand-written inputs `docs/kiro-inputs/modeler.md` and `docs/kiro-inputs/bpy-worker.md`. This spec states what they do and what the tests prove. Rules for the worker are also in `.kiro/steering/blender.md`.

Terms. A **device part** is a ScenePlan part that is not a bench item. A **bench item** is a tool (a `cached_asset`) or a build extra (an id that starts with `inv_`); it rests beside the device. A **static context part** is a device part that no step moves, such as the base casting. The **envelope** is `(w, h, d)`: x in [-w/2, w/2], y in [-h/2, h/2], z in [0, d], with the bottom face on z = 0 and the device centred on X and Y. The **tool table** is the two rows in the spec input (`screwdriver_spin` with a tool text that holds `torx` gives `torx_screwdriver`; `spudger_pry` with any text gives `spudger`). All lengths are millimetres, Z up, in the ScenePlan; the exported files are in metres, Y up.

## Requirement 1: The plan holds what the steps use

**User story:** As the viewer, I want every part a step names to exist in the scene, so that no step animates nothing.

#### Acceptance criteria

1. THE Modeler SHALL emit one ScenePlan part for each PartsList part that a step lists in `parts`, names as `anim.target` or names as `camera.focus`.
2. THE Modeler SHALL emit one part for each inventory item (an `inv_` id) that a step animates, and SHALL NOT emit an inventory item that no step uses.
3. THE Modeler MAY add static context parts that no step moves (PartsList parts that no step uses, and details of the casing that hang on a part as its `parent`); each appears in the manifest like any other part.
4. EVERY `anim.target` and every `camera.focus` of the StepGraph SHALL be a part id of the ScenePlan.

## Requirement 2: Tools

**User story:** As the viewer, I want the tool a step plays its animation on to be in the scene, so that the animation has a node to move.

#### Acceptance criteria

1. WHEN a step's `anim.tool_anim` is `screwdriver_spin` and its `tool` text holds `torx` (any case), or `spudger_pry` and its `tool` text is not blank, THE Modeler SHALL map the step to the tool part `torx_screwdriver` or `spudger`; a step whose tool matches no row maps to nothing.
2. THE Modeler SHALL add each mapped tool once, as a `cached_asset` whose id equals its `asset_ref`.
3. THE plan SHALL NOT hold a tool part that no step maps to.
4. A `cached_asset` SHALL name an `asset_ref` that is in the asset cache (`assets/ASSETS.md`: `torx_screwdriver` and `spudger`); every other part, a device part or an inventory item, SHALL be a parametric shape, and a `cached_asset` SHALL take no `pieces`.

## Requirement 3: Part geometry

**User story:** As the maker, I want the model to have the sizes of the real parts, so that the steps look right.

#### Acceptance criteria

1. EVERY device part and inventory item SHALL be a `box`, `plate`, `cylinder`, `disc` or `ring` with the dims its shape reads (`x y z`, `diameter thickness`, or `diameter inner_diameter thickness`), and EVERY dims value SHALL be greater than 0.
2. WHEN the dimension table lists a part (under `parts`, or under `build_extras` by its id with or without the `inv_` prefix), THE part SHALL take the table's shape, if it gives one, and the table's sizes unchanged.
3. THE dimension table SHALL be the file that the `dimensions_ref` of the category template names; the template is the `kind: "template"` source of the PartsList. A job with no template source, or a template whose `dimensions_ref` is null, SHALL have no table. A path outside `templates/` SHALL be refused.
4. A `corner_radius` SHALL be on a box or plate only and SHALL be at most half of the shorter of `x` and `y`; a ring's `inner_diameter` SHALL be smaller than its `diameter`.
5. EVERY piece of a part SHALL have the dims its shape reads and SHALL lie inside the part's own shape and dims, up to 0.01 mm, so that the part is never bigger than its dims say.

## Requirement 4: The envelope

**User story:** As the maker, I want the model to be the size of the device, so that a wrong dimension is caught before a model is built.

#### Acceptance criteria

1. EVERY device part, static context parts included, SHALL lie within the envelope plus 10% of its size on each side, measured as the worker measures it: the corners of the shape's own box, turned by `rotation_deg` (X, then Y, then Z) and moved to `position`.
2. `position` and `rotation_deg` SHALL be world coordinates whatever the part's `parent`; the check SHALL not read `parent`.
3. TOOLS and inventory items SHALL be exempt from the check, wherever they sit.
4. THE envelope SHALL be `VerifiedProduct.product.dimensions_mm`; WHEN that is missing, the `envelope` of the dimension table (x, y, z read as w, h, d); WHEN there is neither, no envelope applies, THE request SHALL say so, THE Modeler SHALL log a warning, and no part is checked against one.

## Requirement 5: Part ids are node names

**User story:** As the viewer, I want to find a part's node by its PartsList id.

#### Acceptance criteria

1. EVERY part id of the ScenePlan SHALL be unique.
2. EVERY part id SHALL be a valid node name: a lower-case letter, then letters, digits and underscores, at most 63 characters in all.
3. EVERY `parent` SHALL be the id of a part of the plan, and no part SHALL be its own ancestor.

## Requirement 6: The answer is checked, and the demo needs no model call

**User story:** As the operator, I want a wrong plan caught in the stage that wrote it, and the demo to run with no model call and no Blender.

#### Acceptance criteria

1. THE Modeler SHALL check the answer with the generated ScenePlan model plus the rules of requirements 1 to 5; WHEN a live answer breaks a rule, it SHALL get one repair retry that quotes the rule, and WHEN a replayed answer breaks one, the stage SHALL fail.
2. THE Modeler SHALL drop the nulls that the JSON Schema forbids (and only those) and validate the result against `schemas/scene_plan.schema.json`.
3. THE model request SHALL hold the product, the parts, the steps without their instructions and warnings, the dimension table, and the list of parts the plan must hold; rewording an instruction SHALL NOT change the request, and a whole float SHALL be written as an integer, so that the replay fixture key does not move.
4. THE demo job SHALL reach `ready` with the Modeler reading its seeded fixture and no model call; the committed fixture SHALL be the one `seed_fixture modeler` writes.
5. THE example plans (`schemas/examples/*/scene_plan.json`) SHALL pass every rule.

## Requirement 7: Revision after a failed bounding-box check

**User story:** As the maker, I want a plan that the worker refuses to be corrected once instead of failing the job.

#### Acceptance criteria

1. WHEN the worker reports a failed bounding-box check, THE Modeler SHALL revise the plan once, quoting the worker's error. **Not built:** the stage raises the report (`WorkerFailed.part`) and nothing reads it. Requirement 4 catches the same fault before the worker runs, so the Modeler already revises it through requirement 6.1.

## Requirement 8: The demo scene is pre-baked

**User story:** As a judge, I want the demo never to wait for a Blender run.

#### Acceptance criteria

1. THE repository SHALL keep the demo HDD scene baked in `fixtures/demo/model/`: the static GLB, the exploded GLB, the exploded USDZ, the thumbnail and a manifest that holds every plan part once and every step once.
2. WHEN a job is a replay job, THE bpy worker stage SHALL run no Blender, store nothing, and return the baked manifest.

## Requirement 9: The worker builds the plan

**User story:** As the viewer, I want one node per part, in the place the plan says.

#### Acceptance criteria

1. THE worker SHALL create one object per ScenePlan part, named with the part id, and SHALL stop with an error that names the part WHEN Blender would not keep the exact name.
2. THE worker SHALL build each parametric shape from its `dims` only, and SHALL load a `cached_asset` from `assets/<asset_ref>.glb` with its credit file `assets/<asset_ref>.json`, which it adds to the manifest's `attribution`; an `asset_ref` that is not a plain name, a missing credit file, or no asset and no placeholder SHALL stop the worker with an error that names the part.
3. EVERY object's world position SHALL equal its ScenePlan `position` within 0.01 mm, with or without a `parent`; `parent` only groups nodes, and the worker SHALL keep each child's world transform when it parents it.
4. WHERE a box or plate has `corner_radius`, THE worker SHALL round its four upright corners inside the box; the part's size stays the plan's.
5. WHERE a part has `pieces`, THE worker SHALL build them into the part's one mesh in place of its own shape, and SHALL refuse a plan whose piece reaches outside the part's own shape and dims.
6. THE worker SHALL refuse a repeated id, a `parent` that is not in the plan, and a part that is its own ancestor, by name.

## Requirement 10: Metadata and materials

**User story:** As the viewer, I want each node to say which part it is, and only that.

#### Acceptance criteria

1. THE worker SHALL store `part_id`, `shape` and `material` on each object as custom properties, and `asset_ref` on a `cached_asset`, so that they export as glTF `extras`; it SHALL store nothing else, because salvage value and sources stay in the PartsList.
2. THE worker SHALL give each part one of the nine fixed materials; `model.glb` SHALL carry no texture and no clear coat, and the exploded GLB, the USDZ and the thumbnail SHALL carry the textures and the coat.

## Requirement 11: The static GLB and the units

**User story:** As the viewer, I want a static model in metres and Y up.

#### Acceptance criteria

1. THE worker SHALL export a static GLB of the assembled device with no animations, and write its key to `glb_key`.
2. THE conversion from the plan's millimetres, Z up, to glTF's metres, Y up, SHALL be exact: (x, y, z) mm becomes (x/1000, z/1000, -y/1000) m, and a rotation is the same basis change; a node's world position and orientation, composed down the hierarchy and converted back, SHALL equal the plan's, and for a part with no rotation the glTF geometry bounds, converted back, SHALL equal the manifest's `bbox_mm`, each to within 0.005 mm (the exporter writes a translation under about 0.003 mm as zero).

## Requirement 12: Bounding boxes and explode vectors

**User story:** As the viewer, I want each part's box, and the way and the distance it moves when the model is exploded.

#### Acceptance criteria

1. EVERY part id SHALL appear once in `manifest.parts`, in plan order, with `node_name` equal to the id and `bbox_mm` measured by Blender in millimetres.
2. A bench item and a part that no teardown step translates (a static context part, for one) SHALL have a zero explode vector.
3. EVERY other part's vector SHALL point along `anim.vector_mm` of the first teardown step that targets it with a `translate` of some length; a translate of no length SHALL NOT be a part's first.
4. THE length of those vectors, in the order of the parts' first translates, SHALL fall evenly from 1 for the first part to 1/n for the last of n, so that parts that leave the same way separate.
5. A child's own vector SHALL be what is left after the travel of its nearest ancestor that has a vector, so that parent plus child is the child's place in the order.

## Requirement 13: Steps and cameras

**User story:** As the viewer, I want each step's animation and a camera for it.

#### Acceptance criteria

1. THE worker SHALL copy each StepGraph step's `anim` into `manifest.steps`, with the name of a camera preset, and write the presets as `{position, target}`.
2. A teardown step's camera SHALL look at its focus part where the part is before the step; a build step's, where it is after the step; a child is looked at where its parent has carried it.
3. EVERY camera angle that the StepGraph schema allows SHALL have a place to stand; a step whose target or focus is not a part of the plan SHALL stop the worker with an error that names the part.

## Requirement 14: The exploded pose

**User story:** As a phone user, I want to see the device exploded in AR.

#### Acceptance criteria

1. WHEN `export.usdz_exploded` is true (the default), THE worker SHALL export one static pose in which each part is 80 mm along its explode vector from where it rests, twice: as a GLB (`exploded_glb_key`) and as a USDZ (`usdz_key`); a child rides with its parent, so each part moves by its own vector only.
2. OTHERWISE both keys SHALL be null and neither file written.

## Requirement 15: The thumbnail

**User story:** As the maker, I want a picture of the model in the job list.

#### Acceptance criteria

1. WHEN `export.thumbnail` is true (the default), THE worker SHALL render a 640 x 480 px thumbnail with Cycles on CPU, denoised, of the device parts, and write its key to `thumbnail_key`; otherwise the key is null.

## Requirement 16: The worker refuses what it cannot build

**User story:** As the operator, I want a bad plan to fail fast, with the part named, and to leave no files that pass for a result.

#### Acceptance criteria

1. WHEN a device part reaches more than 10% of the envelope's size outside it, THE worker SHALL exit with code 1, write `{"error": ..., "part": <id>}` to `error.json` and to stderr, and write no model file; bench items SHALL never be refused for their place.
2. THE envelope SHALL be the product's `dimensions_mm`, else the `envelope` of `dimensions.json`; WHEN there is neither, THE worker SHALL skip the check and write a warning to its log.
3. WHEN the inputs cannot be read as a plan (a missing key, a bad type), THE worker SHALL exit with code 1 and a JSON error, and a failed run SHALL leave none of an earlier run's files in the output folder.
4. THE worker SHALL run as `blender -b --factory-startup --python-exit-code 1 --python blender/worker.py -- <in_dir> <out_dir>`, so that an uncaught exception exits non-zero.

## Requirement 17: Time

**User story:** As the operator, I want the 600 s job deadline never to fire on the demo.

#### Acceptance criteria

1. THE worker SHALL finish the demo HDD plan, all five files, in under 60 seconds.

## Requirement 18: The runner contract

**User story:** As the operator, I want the worker started the same way in tests, on a laptop and on the judges' VM, with no credentials in the worker.

#### Acceptance criteria

1. THE stage SHALL start the worker according to `BLENDER_RUNNER`: `none` (no runner: the job fails and says why), `local` (`BLENDER_COMMAND` as a subprocess), or `podman` (one container from `BLENDER_IMAGE` on the `BLENDER_WORK_VOLUME` volume, removed whatever happens); `openshift-job` and any other value SHALL be refused by name.
2. THE stage SHALL give the worker `scene_plan.json`, `step_graph.json`, `verified_product.json` and, when the job has a dimension table, `dimensions.json`; the work folder SHALL be removed in every outcome.
3. THE worker process SHALL get a short list of environment variables and nothing else, and the Podman container no network and none of the stage's environment, so that the worker never holds S3 credentials.
4. THE stage SHALL store the files of the manifest under `jobs/<job id>/model/` only when the manifest is a valid ModelManifest and names only files of the output folder; WHEN an upload fails part-way, the files stored so far SHALL be removed.
5. A worker that fails SHALL fail the job with its error text and part, cut to 300 characters and without any absolute path; one that dies with no report SHALL fail it with its exit code; one that overruns the time limit SHALL be stopped with everything it started.

## Requirement 19: The fit report

**User story:** As the developer of a plan, I want to see a wrong plan in numbers without opening a picture.

#### Acceptance criteria

1. THE fit tool (`blender/fit.py`) SHALL report, for each measurable device part, how far it reaches outside the envelope, and, for each pair of device parts, how deep they cut into each other; a part on its parent, two parts on one parent, bench items and parts tipped about X or Y SHALL NOT be a clash.
2. EVERY example plan SHALL fit: no part reaches more than 0.5 mm outside its envelope, and no pair of parts cuts more than 0.1 mm into each other.

## Out of scope

- Generated meshes (Meshy, Tripo): any result would have to be cached because providers delete outputs.
- Baked per-step clips: AR plays one timeline, and the viewer builds the step clips.
- glTF-Validator and glTF Transform compression of the two GLBs (`.kiro/steering/blender.md`, "Post-process"): not run by the worker or by a test today.
