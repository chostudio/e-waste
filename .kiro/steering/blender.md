---
inclusion: fileMatch
fileMatchPattern: ["blender/**", "assets/**", "templates/dimensions/**", "deploy/containers/Containerfile.blender"]
---

# Blender worker

The worker turns a ScenePlan into files for the web viewer and for AR. It runs with fixed code, headless, on CPU, as an arbitrary non-root UID. Background: `docs/research/06-3d-pipeline.md` and `docs/research/12-reuse-3d-assets.md`.

## Runtime

- Blender 5.2 LTS from the official Linux x86-64 tarball, unpacked onto UBI 9; there is no arm64 Linux build. Run it as `blender -b --factory-startup --python-exit-code 1 --python blender/worker.py -- <in_dir> <out_dir>`; without `--python-exit-code 1`, an uncaught exception still exits 0. `<in_dir>` holds the job's `scene_plan.json`, `step_graph.json` and `verified_product.json`: the plan to build, the steps to copy into the manifest and to derive explode vectors from, and the device envelope. When the job's category template names a dimension table, `<in_dir>` also holds it as `dimensions.json`, the fallback envelope.
- Set `BLENDER_USER_RESOURCES` and `TMPDIR` to a writable directory, and `chgrp -R 0` plus `chmod -R g=u` on it. OpenShift runs the container as a random UID in group 0.
- Check frames: render a small thumbnail with Cycles and `--cycles-device CPU`. EEVEE needs a GPU.

## Building the scene

- Units are millimetres in the plan. Scale by 0.001 for glTF metres. Blender is Z-up; the glTF exporter converts to Y-up.
- **Coordinates** follow the ScenePlan schema: the device's bottom face sits on z = 0 and the device is centred on X and Y, so every device part lies inside x in [-w/2, w/2], y in [-h/2, h/2], z in [0, d] of `VerifiedProduct.product.dimensions_mm`, give or take the 10% margin that the envelope check allows. That field is optional: without it, the envelope is the `envelope` (x, y, z read as w, h, d) of `dimensions.json`, and with neither, the worker skips the envelope check and writes a warning to its log. Tools and build extras (`inv_` ids) rest on a bench beside the device and are exempt from that envelope. Static context parts that no step moves, such as the base casting, are allowed and appear in the manifest like any other part.
- **Parents group, they do not offset.** `position` and `rotation_deg` are in device (world) coordinates even when `parent` is set. `parent` only groups nodes, and the worker keeps each child's world transform when it parents it (in bpy, set `matrix_parent_inverse` to the parent's inverse world matrix, or restore `matrix_world` after parenting).
- **One object per ScenePlan part.** Name the object with the part id, and store the part's ScenePlan metadata as custom properties so they export to glTF `extras`: `part_id` (the ScenePlan `id`), `shape` and `material`, plus `asset_ref` on `cached_asset` parts. Store nothing the ScenePlan does not carry: salvage value and sources stay in the PartsList, which the worker never reads.
- **Parametric first.** Part sizes come from the dimension table that the category template's `dimensions_ref` names, for example `templates/dimensions/pc_fan_120.json` for the `pc_fan` template. Never guess the file name from the category. The Modeler copies those sizes into each part's `dims`, and the worker builds from `dims` only. Use cached assets only for tools and build extras listed in `assets/ASSETS.md`.
- Materials come from the fixed set in the ScenePlan enum, as principled BSDFs: colour, metallic, roughness, a clear coat for the board and the black plastic, nothing the glTF exporter cannot map (no anisotropy). `model.glb` has no textures and no UV maps, because the web viewer lays out its own on a mesh that has none (`web/src/viewer/finish.ts`) and replaces the values by material name. The AR files and the thumbnail get a roughness map on `aluminium_brushed`, a colour map on `pcb_green`, generated in code, and the clear coat (`dress_for_ar`); `model.glb` has no coat, since the viewer would not reset it.

## Export

- **Static GLB:** the assembled device, no animations. Export extras. The viewer builds the step clips. Its key is `glb_key` in the manifest.
- **Explode vectors** come from the StepGraph, by role. Tools, build extras (`inv_` ids) and static context parts get a zero vector. Every other part gets the unit vector of the `anim.vector_mm` of the first teardown step whose `anim.target` is that part and whose `anim.type` is `translate`, and a zero vector when no such step exists. The worker never reads a PartsList, so `access_path` plays no part here.
- **Exploded GLB:** one static exploded pose, each part offset along its explode vector, for Android Scene Viewer. Its key is `exploded_glb_key`. A part's explode vector points along its first teardown `translate`, and its length is the part's place in the teardown order (1 for the first part out, 1/n for the last of n), so parts that leave the same way separate.
- **Exploded USDZ:** the same pose, exported with Blender's USD exporter, for AR Quick Look on iOS. Its key is `usdz_key`.
- **Post-process** both GLBs: run glTF-Validator, then glTF Transform compression with node names kept. `join` and `flatten` would merge part nodes and break the step player.
- **manifest.json:** follows `schemas/model_manifest.schema.json`, with the four file keys (`glb_key`, `exploded_glb_key`, `usdz_key`, `thumbnail_key`), each part's bounding box in millimetres and its explode vector.

## Licensing

Poly Haven assets are CC0. Sketchfab CC BY assets need credit in `assets/ASSETS.md` and in the manifest's `attribution`. Our bpy code is MIT, which is GPL-compatible as Blender's Python API requires.
