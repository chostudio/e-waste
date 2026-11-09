---
inclusion: fileMatch
fileMatchPattern: ["blender/**", "assets/**", "templates/dimensions/**", "deploy/containers/Containerfile.blender"]
---

# Blender worker

The worker turns a ScenePlan into files for the web viewer. It runs with fixed code, headless, on CPU, as an arbitrary non-root UID. Background: `docs/research/06-3d-pipeline.md` and `docs/research/12-reuse-3d-assets.md`.

## Runtime

- Blender 5.2 LTS from the official Linux x86-64 tarball, unpacked onto UBI 9; there is no arm64 Linux build. Run it as `blender -b --factory-startup --python blender/worker.py -- <plan.json> <out_dir>`.
- Set `BLENDER_USER_RESOURCES` and `TMPDIR` to a writable directory, and `chgrp -R 0` plus `chmod -R g=u` on it. OpenShift runs the container as a random UID in group 0.
- Check frames: render a small thumbnail with Cycles and `--cycles-device CPU`. EEVEE needs a GPU.

## Building the scene

- Units are millimetres in the plan. Scale by 0.001 for glTF metres. Blender is Z-up; the glTF exporter converts to Y-up.
- **One object per ScenePlan part.** Name the object with the part id, and store part metadata (id, salvage value, source pointer) as custom properties so they export to glTF `extras`.
- **Parametric first.** Build parts from `templates/dimensions/<category>.json`. Use cached assets only for tools and build extras listed in `assets/ASSETS.md`.
- Materials come from the fixed set in the ScenePlan enum. Use simple principled BSDFs, no textures in v1.

## Export

- **GLB:** static, no animations. Export extras. The viewer builds the step clips.
- **Post-process:** run glTF-Validator, then glTF Transform compression with node names kept. `join` and `flatten` would merge part nodes and break the step player.
- **USDZ:** one static exploded pose, exported with Blender's USD exporter, for AR Quick Look.
- **manifest.json:** follows `schemas/model_manifest.schema.json`, with each part's bounding box in millimetres and its explode vector.

## Licensing

Poly Haven assets are CC0. Sketchfab CC BY assets need credit in `assets/ASSETS.md` and in the manifest's `attribution`. Our bpy code is MIT, which is GPL-compatible as Blender's Python API requires.
