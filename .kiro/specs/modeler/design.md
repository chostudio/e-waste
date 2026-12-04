# Design: Modeler and bpy worker

## Overview

The Modeler is one model call between two pieces of plain code. Code works out what the plan must hold (`needs`), the model writes the ScenePlan, and `rules.problems` checks the answer inside the output model, so a broken live answer gets the repair retry. The bpy worker never calls a model: it reads the plan and builds it. Everything it decides from numbers (ids, envelope, explode vectors, cameras, manifest) is in `blender/scene_rules.py`, which needs no Blender, so Hypothesis can test it fast; `blender/worker.py` only builds meshes and exports. The backend does not import `blender/`, which runs in its own image. Where both check the same thing, the wording of the error is the worker's, so one fault reads the same wherever it is caught, and a test per side pins the same numbers.

```
VerifiedProduct, PartsList, StepGraph, dimension table
   │  run.dimension_table     the template's dimensions_ref, never guessed from the category
   ▼  rules.needs             parts, inventory items, tools, context parts the plan must hold
   ▼  request.blocks          one request, no step instructions: the fixture key does not move
   ▼  llm.run                 Plan = generated ScenePlan + rules.problems (repair retry on failure)
   ▼  rules.tidy, validate    drop the forbidden nulls, then the JSON Schema
ScenePlan
   │  bpy_worker.run          input folder, runner (none, local, podman), store the files
   ▼  blender/worker.py       scene_rules checks ─▶ bpy objects ─▶ model.glb ─▶ AR dress ─▶ thumbnail, exploded GLB and USDZ
files + ModelManifest         parts (bbox, explode vector), steps, cameras, attribution
```

## Components

| Module | Role | Requirements |
|---|---|---|
| `backend/agents/modeler/rules.py` | `needs`, `tool_part`, `envelope`, `bounding_box`, `problems`, `tidy`; pure | 1.1 to 1.4, 2.1 to 2.4, 3.1 to 3.5, 4.1 to 4.4, 5.1 to 5.3, 6.2 |
| `backend/agents/modeler/request.py` | the model request, cut to what placing parts needs | 4.4, 6.3 |
| `backend/agents/modeler/run.py` | `dimension_table`, `Plan`, `run`; the repair retry; the warning when no envelope applies | 3.3, 4.4, 6.1, 6.2, 6.4 |
| `backend/agents/modeler/prompt.md` | what the model is told (not a requirement of its own; a change to it moves the fixture key) | 6.4 |
| `backend/agents/bpy_worker/` (`run.py`, `runners.py`, `podman.py`) | the stage that starts the worker and stores its files | 8.2, 18.1 to 18.5 |
| `blender/scene_rules.py` | `check_unique_ids`, `check_parents`, `check_shapes`, `check_envelope`, `explode_vectors`, `camera_presets`, `build_manifest`; pure | 9.5, 9.6, 12.1 to 12.5, 13.1 to 13.3, 16.1, 16.2 |
| `blender/worker.py` | objects, materials, GLB, exploded GLB and USDZ, thumbnail, `error.json` | 9.1 to 9.4, 10.1, 10.2, 11.1, 11.2, 14.1, 14.2, 15.1, 16.1 to 16.4, 17.1 |
| `blender/fit.py` | the fit report (overhang and clash) from the plan alone | 19.1, 19.2 |
| `fixtures/demo/model/` | the demo bake | 8.1 |

## Data flow details

- **What the plan holds.** `needs` reads the PartsList ids in order. A part is a device part when a step names it in `parts`, `anim.target` or `camera.focus`; an inventory item when it is the `anim.target` of a step and starts with `inv_`; a tool when `tool_part` maps a step; the rest of the PartsList is optional context. `rules._coverage` checks the plan against the same lists, so the request and the validator cannot disagree.
- **Envelope.** `rules.bounding_box` turns the corners of the shape's own box by Blender's XYZ Euler matrix (Z after Y after X) and moves them to `position`. `parent` is never read, because `position` is a world coordinate. A cylinder, disc and ring use `diameter x diameter x thickness` as their box, as Blender's `bound_box` does. The margin is 10% of the envelope's whole size on each side, and on z from 0 to d.
- **World coordinates under a parent.** The worker builds every object at its world position, then sets `child.parent` and `matrix_parent_inverse` to the parent's inverted world matrix, so the child keeps its world transform; it then checks every object's world position against the plan, within 0.01 mm. The glTF exporter writes the child's transform relative to its parent, and the viewer composes them again.
- **Units.** The worker builds in metres (`MM = 0.001`) in Blender's Z-up frame and exports with `export_yup=True`, so (x, y, z) mm is (x/1000, z/1000, -y/1000) m in the file. `bbox_mm` is measured in Blender before export, in millimetres, Z up.
- **Explode vector.** A part's *first* teardown translate of some length fixes its direction; the order of those first translates gives its length share `(n - place) / n`. The share is where the part ends up. A child's own vector is that place minus the travel of its nearest ancestor that has one, because the viewer and the exploded files add a parent's offset to its child's; the exploded files move each object by its own vector only.
- **Refusal.** Any `PlanError` removes every output file, writes `{"error", "part"}` to `error.json` and stderr, and exits 1. An error that is not a `PlanError` (a missing key, a bad type) is wrapped in one. The stage reads `error.json`, cuts it to 300 characters and replaces absolute paths before it becomes `Job.error`.
- **Demo.** A replay job returns the manifest baked beside the files and runs nothing. The test of the baked manifest compares it with the demo plan, and the Modeler's tests compare the boxes of the baked manifest with `rules.bounding_box`, so the Modeler's envelope arithmetic is checked against what Blender measured.

## Correctness properties

The properties are Hypothesis tests. Backend properties are in `backend/agents/modeler/tests/` (`test_modeler.py` and `test_properties.py`); worker properties are in `blender/tests/` (`test_scene_rules.py` needs no Blender; `test_bake_properties.py` bakes random plans with the real worker).

1. **Unique ids.** Repeating any part of any example plan is reported as a repeated id. _Validates: Requirements 5.1_
2. **Anim targets exist.** Removing the part that any step animates is reported, for every part of every example. _Validates: Requirements 1.4_
3. **Needed parts are needed.** Removing any part that `needs` lists (device part, inventory item, tool) is reported by name. _Validates: Requirements 1.1, 1.2, 2.2_
4. **Context parts are optional.** Removing any static context part, with the details that hang on it, leaves no problem. _Validates: Requirements 1.3_
5. **Tool table.** For any step's `tool` text and `tool_anim`, a mapped tool is required in the plan, and a tool that no step maps is reported. _Validates: Requirements 2.1, 2.2, 2.3_
6. **Positive dims.** Any non-positive dims value fails the generated model. _Validates: Requirements 3.1_
7. **Dims a shape reads.** Deleting any dim a shape reads is reported. _Validates: Requirements 3.1_
8. **Table sizes.** Scaling any size of a part the table lists, by any factor but 1, is reported. _Validates: Requirements 3.2_
9. **Corner radius.** A `corner_radius` is reported exactly when the shape is not a box or plate, or it is more than half the shorter side. _Validates: Requirements 3.4_
10. **Pieces.** A box piece of any size and offset is reported exactly when it reaches more than 0.01 mm outside the part's own box. _Validates: Requirements 3.5_
11. **Envelope.** For a part of any shape, size, turn, place and parent, the envelope problem is reported exactly when a corner of the turned box lies outside the envelope plus 10%. A move of three times the envelope's largest side leaves it for a device part and never for a bench item. _Validates: Requirements 4.1, 4.2, 4.3_
12. **Quarter turns.** A turn of a multiple of 90 degrees about one axis swaps the extents of the box exactly and keeps its centre. _Validates: Requirements 4.1_
13. **Envelope source.** The envelope is the product's, else the table's, else none, for any sizes. _Validates: Requirements 4.4_
14. **Node names.** Any id that is not a lower-case letter followed by at most 62 letters, digits or underscores is reported. _Validates: Requirements 5.2_
15. **Parents.** A tree of parents is accepted; hanging its root below any descendant is reported; an unknown parent is reported. _Validates: Requirements 5.3_
16. **Rules never raise.** For any plan the generated model can carry (nulls everywhere the model allows them), `rules.problems` and `rules.tidy` return text and do not raise. _Validates: Requirements 6.1_
17. **Tidy.** `tidy` removes the nulls the schema forbids and nothing else. _Validates: Requirements 6.2_
18. **Names and metadata.** For random plans, both GLBs hold exactly one node per part id, and each node's `extras` are `part_id`, `shape` and `material` of the plan. _Validates: Requirements 9.1, 10.1, 12.1_
19. **Conversion is exact.** For random plans with parents and turns, every node's world position and orientation, composed down the glTF hierarchy and converted back from metres, Y up, equal the plan's `position` and `rotation_deg`; for a part with no turn above it, the geometry bounds converted back equal the manifest's box. _Validates: Requirements 9.3, 11.2_
20. **Boxes.** For random plans of any primitive shape, rounded corners included, the manifest's box is the shape's own box, turned and moved. _Validates: Requirements 4.1, 12.1_
21. **Envelope check.** A box inside the envelope passes; one more than a tenth outside is refused by name; one less than a tenth outside passes; a tool or build extra is never refused. _Validates: Requirements 16.1_
22. **Explode vectors.** Bench items and untranslated parts have a zero vector; a part's vector is along its first translate of some length; the lengths fall evenly from 1 to 1/n. _Validates: Requirements 12.2, 12.3, 12.4_
23. **Place in the order.** For any forest of parents, with any mix of bench items and translated parts, the sum of a part's own vector and its ancestors' vectors is its share times the unit of its first translate. _Validates: Requirements 12.2, 12.3, 12.4, 12.5_
24. **Exploded pose.** For random plans, each part of the exploded GLB is at its rest position plus 80 mm times the sum of its own and its ancestors' vectors. _Validates: Requirements 14.1_

## Test and code map

Test names end in the requirement ids they cover, as in `__modeler_4_1`. The stage tests of the runner contract are in `backend/agents/bpy_worker/tests/`, which this spec does not edit; their names carry the older `__runner_contract`, `__bpy_worker_8` and `__modeler_5` suffixes.

| Requirement | Code | Tests |
|---|---|---|
| 1.1 to 1.4 | `rules.needs`, `rules._coverage` | `test_modeler.py` (`..._modeler_1_1`, `_1_2`, `_1_3`, `_1_4`), properties 2 to 4 |
| 2.1 to 2.4 | `rules.tool_part`, `TOOL_TABLE`, `_shapes`, `_coverage` | `..._modeler_2_1`, `2_2_2_3`, `2_4`, property 5 |
| 3.1 to 3.5 | `rules._shapes`, `_table_sizes`, `_pieces`, `run.dimension_table` | `..._modeler_3_1` to `3_5`, properties 6 to 10 |
| 4.1 to 4.4 | `rules.bounding_box`, `_inside_envelope`, `envelope`; `request.envelope_text`; `run.run` | `..._modeler_4_1`, `4_3`, `4_4`, properties 11 to 13, 20; baked-demo boxes |
| 5.1 to 5.3 | `rules._unique_ids`, `_node_names`, `_parents`; `scene_rules.check_*` | `..._modeler_5_1`, `5_2`, `5_1_5_3`, properties 1, 14, 15 |
| 6.1 to 6.5 | `run.Plan`, `rules.tidy`, `request.blocks`, `seed_fixture` | `..._modeler_6_1`, `6_2`, `6_3`, `6_4`, `6_5`, properties 16, 17 |
| 7.1 | not built | none |
| 8.1, 8.2 | `fixtures/demo/model/`, `bpy_worker.run` | `..._modeler_8_1`; `test_a_replay_job_gets_the_baked_manifest_and_nothing_runs__modeler_5` |
| 9.1 to 9.6 | `worker.build_part`, `primitive_object`, `add_box`, `scene_rules.check_*` | `test_bake.py` (`..._modeler_9_1_10_1`, `9_2`, `9_3`, `9_4`, `9_6_16_1`), `test_scene_rules.py` (`9_4`, `9_5`, `9_6`), properties 18, 19 |
| 10.1, 10.2 | `worker.build_part`, `dress_for_ar` | `..._modeler_9_1_10_1`, `..._modeler_10_2` |
| 11.1, 11.2 | `worker.export_glb` | `..._modeler_11_1_14_1_15_1_17_1`, properties 19, 20 |
| 12.1 to 12.5 | `scene_rules.explode_vectors`, `build_manifest` | `test_scene_rules.py` (`12_1` to `12_5`), `..._modeler_12_1_12_3`, properties 22, 23 |
| 13.1 to 13.3 | `scene_rules.camera_presets` | `test_scene_rules.py` (`13_1` to `13_3`), `..._modeler_13_1` |
| 14.1, 14.2 | `worker.run` | `..._modeler_14_1`, `..._modeler_11_1_14_1_15_1_17_1`, property 24 |
| 15.1 | `worker.render_thumbnail` | `..._modeler_15_1` |
| 16.1 to 16.4 | `scene_rules.check_envelope`, `worker.main`, `BLENDER_COMMAND` | `..._modeler_16_1`, `16_2`, `16_3`, property 21; `test_the_default_command_is_the_specs_blender_line__runner_contract` |
| 17.1 | the whole worker | `..._modeler_11_1_14_1_15_1_17_1` |
| 18.1 to 18.5 | `bpy_worker.runners`, `podman`, `run` | the `__runner_contract`, `__bpy_worker_8` and `__orchestrator_7` tests of `backend/agents/bpy_worker/tests/` |
| 19.1, 19.2 | `blender/fit.py` | `test_fit.py` (`..._modeler_19_1`, `19_2`) |

## Decisions and limits

- **Two rule sets, one wording.** The Modeler's envelope and shape rules repeat the worker's, because the worker runs in its own image and a plan the worker refuses costs a Blender run and a failed job. The cost is that two copies can drift. Properties 11 and 20 pin the Modeler's arithmetic to a formula and to what Blender measured.
- **The box is not the mesh.** A turned part's measured box is the turned corners of its own box, which is larger than its rounded or round geometry. The check is therefore a little stricter than the shape: a cylinder turned 45 degrees about Z reaches `diameter x sqrt(2)` in the check and `diameter` in fact. Pieces that do not fill the part's box make the real part smaller than its box, never larger.
- **Requirement 7 is not built.** The first spec input asked for a revision after the worker's failed bounding-box check. The Modeler's own check (4.1) runs on the plan first, with the worker's rule and message, and a plan that breaks it gets the repair retry (6.1). What is missing is a revision when the check passes in the Modeler and fails in the worker, which only a difference between the two copies could cause.
- **Not post-processed.** The two GLBs are not run through glTF-Validator or glTF Transform. The properties read the GLB JSON directly.
- **What the exporter drops.** Blender's glTF exporter writes a translation component under about 2e-6 m (0.002 mm) as zero. A probe on 2026-12-04 kept 3e-6 m and dropped 1e-6 m and 1.95e-6 m. A part placed 0.002 mm off an axis therefore moves by 0.002 mm in the file. That is under the worker's own 0.01 mm check, so the properties of 9.3 and 11.2 allow 0.005 mm.
- **A float that rounds.** Explode vectors are rounded to 4 decimals in the manifest, so a sum along a chain of parents is exact to about 1e-3, and the exploded files to about 0.05 mm at 80 mm.
- **Hypothesis on the generated models.** `st.from_type(ScenePlan)` raised a `TypeError` while drawing on 2026-12-04 (the generated `exclusiveMinimum` filter compares a `None` with 0), so property 16 draws plan dictionaries by hand, with a null wherever the generated model allows one.
