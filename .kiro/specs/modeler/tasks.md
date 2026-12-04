# Tasks: Modeler and bpy worker

Branch `kiro/spec-modeler`. The Modeler and the worker were built before this spec (2026-11-20 to 2026-12-01, outside Kiro); tasks 1 to 12 name the code that already meets each requirement and the tests that prove it, and task 13 is the work this branch added. The test names carry the requirement ids (`__modeler_4_1`). Tests of the runner contract stay in `backend/agents/bpy_worker/tests/` under their older suffixes.

- [x] 1. What the plan holds and the tool table (`agents/modeler/rules.py`: `needs`, `tool_part`, `_coverage`). Properties 2 to 5. _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4_
- [x] 2. Part geometry (`rules._shapes`, `_table_sizes`, `_pieces`; `run.dimension_table`). Properties 6 to 10. _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_
- [x] 3. The envelope (`rules.bounding_box`, `_inside_envelope`, `envelope`; the request's envelope line; the warning in `run.run`). Properties 11 to 13, 20. _Requirements: 4.1, 4.2, 4.3, 4.4_
- [x] 4. Ids and parents (`rules._unique_ids`, `_node_names`, `_parents`). Properties 1, 14, 15. _Requirements: 5.1, 5.2, 5.3_
- [x] 5. The stage (`run.py`, `request.py`, `prompt.md`): output model with the rules, repair retry, `tidy`, replay of the seeded fixture. Properties 16, 17. _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_
- [x] 6. The demo bake in `fixtures/demo/model/` and the replay path of the stage. _Requirements: 8.1, 8.2_
- [x] 7. Building the plan (`worker.py`: objects, shapes, rounded corners, pieces, parents, assets, credits; `scene_rules.check_*`). Properties 18, 19. _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_
- [x] 8. Metadata, materials, the static GLB and the units (`worker.build_part`, `dress_for_ar`, `export_glb`). Property 19. _Requirements: 10.1, 10.2, 11.1, 11.2_
- [x] 9. Manifest: boxes, explode vectors, steps and cameras (`scene_rules.explode_vectors`, `camera_presets`, `build_manifest`). Properties 20, 22, 23. _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 13.1, 13.2, 13.3_
- [x] 10. Exploded GLB and USDZ, thumbnail, time (`worker.run`, `render_thumbnail`). Property 24. _Requirements: 14.1, 14.2, 15.1, 17.1_
- [x] 11. Refusals and `error.json` (`scene_rules.check_envelope`, `worker.main`). Property 21. _Requirements: 16.1, 16.2, 16.3, 16.4_
- [x] 12. The runner contract and the fit report (`agents/bpy_worker/`, `blender/fit.py`). _Requirements: 18.1, 18.2, 18.3, 18.4, 18.5, 19.1, 19.2_
- [x] 13. This branch: the spec; the test names re-keyed to the requirement ids (names only, no assertion changed); the properties that no test covered (3, 4, 7 to 13, 15, 16, 18 to 20, 23, 24); every requirement traced in the table of `design.md`. _Requirements: 4.1, 5.3, 9.1, 9.3, 11.2, 12.5, 14.1_
- [ ] 14. Revise the plan once when the worker reports a failed bounding-box check, quoting its error (the stage already raises `WorkerFailed.part`; nothing reads it). Not built: see "Decisions and limits" in `design.md`. _Requirements: 7.1_
