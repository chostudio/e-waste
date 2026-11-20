# Cached assets

The bpy worker loads a `cached_asset` ScenePlan part from this directory by its `asset_ref`: `assets/<asset_ref>.glb`. It builds every device part, and every build extra it can, as a parametric primitive instead (`.kiro/steering/blender.md`). Only the assets listed here may be cached, and each one keeps the credit shown in this file and in the `attribution` list of every `ModelManifest` that uses it.

Every asset is downloaded once, by hand, into this directory. The worker never fetches from Poly Haven or Sketchfab at run time (`docs/research/README.md`, "Modeler"). Sources, licenses and the search that found these models: `docs/research/12-reuse-3d-assets.md` ("Ready-made models" and the "Reuse table") and its evidence file `docs/research/evidence/12-reuse-3d-assets.json`, ids 21–27.

**Status, 2026-11-20:** neither model is downloaded yet. The worker (`blender/worker.py`) therefore builds both tools as placeholder shapes from `placeholders.json` in this directory, logs that it did, and leaves them out of the manifest's `attribution`.

How the worker resolves an `asset_ref`:

1. `assets/<asset_ref>.glb` exists: it imports the file, joins its meshes into one node, and adds the credit in `assets/<asset_ref>.json` (`asset`, `license`, `author`, `url`, as in `schemas/model_manifest.schema.json`) to the manifest. A model without that credit file stops the bake.
2. Otherwise, `placeholders.json` has the `asset_ref`: it builds the listed primitives, each `{shape, dims, offset}` in millimetres around the part's origin.
3. Otherwise the bake stops with an error that names the part.

A model must be at real size in metres, with its origin where the ScenePlan's `position` should land.

## In use

| `asset_ref` | Local file | Source model | Author | License | How we change it | Used by |
|---|---|---|---|---|---|---|
| `torx_screwdriver` | `assets/torx_screwdriver.glb` | Poly Haven "Screwdriver", a flathead screwdriver: https://polyhaven.com/a/screwdriver | PierreB3D. CC0 does not require the credit, but we keep it. | CC0 (https://polyhaven.com/license) | Flat blade replaced by a parametric Torx T8 tip (2.40 mm, `templates/dimensions/hdd_35.json`); converted from glTF to one GLB; textures dropped, because the worker gives every part a material from the ScenePlan's fixed set | `hdd_demo` |
| `spudger` | `assets/spudger.glb` | Sketchfab "Spuder 22/01/2023": https://sketchfab.com/3d-models/21dff65c27e345f88da699fe75ab4267 | TsuyamaiBoido. CC BY requires this credit, here and in each manifest's `attribution`. | CC BY 4.0 | Rescaled to a measured spudger; textures dropped, as above | `hdd_demo` |

The manifest's `attribution` entries use the same model names, authors, licenses and URLs as this table.

The authors and the CC BY version were read on 2026-11-09 from the API records that the research evidence already cites: `https://api.polyhaven.com/info/screwdriver` (evidence id 23, field `authors`) and `https://api.sketchfab.com/v3/models/21dff65c27e345f88da699fe75ab4267` (evidence id 27, fields `user.displayName` and `license`, which names CC BY 4.0). Those two fields are not in the evidence file yet. At download, check that both records still give the same author and license.

## Adding an asset

1. Use a CC0 or CC BY model. Prefer Poly Haven, whose assets are all CC0. A CC BY model needs its author's name recorded here and in the manifest.
2. Cache tools and build extras only. Device parts are always parametric.
3. Save it as `assets/<asset_ref>.glb`, add a row to the table, and add the matching `attribution` entry to every manifest that uses it.
4. Use a URL that already appears in `docs/research/`, or add the model to the research evidence first.
