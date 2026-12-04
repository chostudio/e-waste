# Cached assets

The bpy worker loads a `cached_asset` ScenePlan part from this directory by its `asset_ref`: `assets/<asset_ref>.glb`. It builds every device part, and every build extra it can, as a parametric primitive instead (`.kiro/steering/blender.md`). Only the assets listed here may be cached, and each one keeps the credit shown in this file and in the `attribution` list of every `ModelManifest` that uses it.

No asset is fetched at run time (`docs/research/README.md`, "Modeler"): every file here was put in by hand.

**Status, 2026-11-22:** both tool models are in this directory. They are AI-generated, made by the team with Higgsfield on 2026-11-21 (see "Generated assets" below). Before that the worker drew both tools as placeholder shapes from `placeholders.json`, which stays as the fallback for an asset whose file is missing.

How the worker resolves an `asset_ref`:

1. `assets/<asset_ref>.glb` exists: it imports the file, joins its meshes into one node, keeps the model's own material and texture, and adds the credit in `assets/<asset_ref>.json` (`asset`, `license`, `author`, `url`, as in `schemas/model_manifest.schema.json`) to the manifest. A model without that credit file stops the bake.
2. Otherwise, `placeholders.json` has the `asset_ref`: it builds the listed primitives, each `{shape, dims, offset}` in millimetres around the part's origin.
3. Otherwise the bake stops with an error that names the part.

A model must be at real size in metres, with its origin in the middle of its box, because the viewer treats a part's node origin as the middle of its box. `blender/prepare_asset.py` makes any model so (see "Preparing a model").

## In use

| `asset_ref` | Local file | Where it comes from | Size after preparing | License | Used by |
|---|---|---|---|---|---|
| `torx_screwdriver` | `assets/torx_screwdriver.glb` (77 kB) | Generated: a studio picture by Higgsfield's `seedream_5_0_flash`, turned into a model by `sam_3_3d` | 18.6 x 18.8 x 160 mm, tip towards -Z | AI-generated, under the Higgsfield Terms of Use; not under this repository's open-source licence | `hdd_demo` |
| `spudger` | `assets/spudger.glb` (64 kB) | Generated the same way | 10.9 x 120 x 8.3 mm, the tapered end towards +Y | the same | `hdd_demo`, `bluetooth_speaker` |

What the generated screwdriver is not: its tip is a rough shape, not a six-point Torx star, and its handle is that of a plain screwdriver. It shows which tool a step takes and where it goes; it is not a drawing of a specific product.

## Generated assets

- **How they were made.** One clean picture of a single tool on a white background, seen slightly from above, with no hands, text or logo; then image-to-3D on that picture. On 2026-11-21 a picture cost 0.5 Higgsfield credits and a model 1 credit. The source pictures, the prompts and the job ids are kept outside the repository, in the team's notes.
- **What the terms say** (https://higgsfield.ai/terms-of-use-agreement, "Last updated: October 23, 2026", read 2026-11-22): "Company does not claim ownership of any of your Inputs or Outputs, nor does it restrict your commercial use of Outputs", and "you may transfer or sublicense your rights in Outputs to your clients or other third parties". The same terms forbid using Outputs "to train, fine-tune, distill, or otherwise transfer knowledge to any machine-learning model", and forbid passing an Output off as human-made.
- **What follows for this repository.** The two model files are published as AI-generated, with that word in their credit, and they are **not covered by the repository's open-source licence**: whoever reuses them is bound by the terms above, the ban on model training included. Everything else in the repository stays under its own licence. Nobody on the team is a lawyer. Jakhangir decided on 2026-11-22 to keep them; Chris, who owns the repository, has yet to confirm before it goes public. If the answer becomes no, delete the two `.glb` files and their `.json` credits, bake the demo model again, and the worker falls back to the placeholder shapes.
- **A copy in the Expo app.** `app/assets/models/hdd.glb` is a copy of the baked demo model, so it holds the two generated tools as well. The app keeps them hidden (it plays no tool animation), and the same terms cover the copy. After the two files are deleted or the model is baked again, copy the new bake there (`app/README.md`, "Data").
- **Never as a device part.** A generated model may stand for a tool or a build extra. Device parts stay parametric, sized from sources (`templates/dimensions/`).
- **One generated picture** was in the client until 2026-12-02, when the start screen became a drawn sheet for any device and the file was deleted: `web/src/assets/hero.jpg`, the hard drive on a workbench at the top of the start screen (Higgsfield's `seedream_5_0_flash`, cropped and shrunk to 960 pixels). The screen labelled it "Illustration made with an AI image model". The same terms and the same exclusion from the open-source licence apply to it. It shows no real product: the drive carries no label, and the screwdriver beside it has a cross tip, not a Torx one.

## Preparing a model

```bash
blender -b --factory-startup --python-exit-code 1 --python blender/prepare_asset.py -- \
    <in.glb> assets/torx_screwdriver.glb --length-mm 160 --along z --tip -1 --thin 0.68
blender -b --factory-startup --python-exit-code 1 --python blender/prepare_asset.py -- \
    <in.glb> assets/spudger.glb --length-mm 120 --along y --tip 1 --thin 0.8
```

The script scales the model to the given length, turns its longest side onto the given axis with the thin end (the tip) the given way, moves its origin to the middle of its box, stops a material with no metallic value from rendering as metal, shrinks the texture to 512 pixels and writes it as JPEG. The viewer finds a tool's tip the same way, as the thin end of its longest side (`web/src/viewer/tools.ts`), so a prepared tool stands on its tip when a step uses it. After changing an asset, bake the demo scene again and replace `fixtures/demo/model/` and the parts of `schemas/examples/hdd_demo/model_manifest.json`.

The two commands above were run on 2026-11-22 with Blender 5.3.0 on macOS; the bake that uses the result ran with Blender 5.2.3.

## Open models that were looked at first

Not downloaded. Kept here because the research already cites them, in case the generated models have to go.

| `asset_ref` | Source model | Author | License |
|---|---|---|---|
| `torx_screwdriver` | Poly Haven "Screwdriver", a flathead screwdriver: https://polyhaven.com/a/screwdriver | PierreB3D | CC0 (https://polyhaven.com/license) |
| `spudger` | Sketchfab "Spuder 22/01/2023": https://sketchfab.com/3d-models/21dff65c27e345f88da699fe75ab4267 (download needs a login) | TsuyamaiBoido | CC BY 4.0 |

Sources, licenses and the search that found them: `docs/research/12-reuse-3d-assets.md` ("Ready-made models" and the "Reuse table") and its evidence file `docs/research/evidence/12-reuse-3d-assets.json`, ids 21–27.

## Adding an asset

1. Use a CC0 or CC BY model, or generate one as described above. A CC BY model needs its author's name recorded here and in the manifest; a generated one needs the words "AI-generated" in its credit.
2. Cache tools and build extras only. Device parts are always parametric.
3. Prepare it with `blender/prepare_asset.py`, save it as `assets/<asset_ref>.glb` with its credit file, add a row to the table, and bake again so every manifest that uses it carries the credit.
4. For an open model, use a URL that already appears in `docs/research/`, or add the model to the research evidence first.

## Frames on the atlas page

The web client's `/atlas` page (`web/public/atlas/`, made by `scripts/atlas/`) shows stills from three sources. They are not worker assets, but they ship with the client, so their credits are kept here too.

| Source | What ships | Where it comes from | License |
|---|---|---|---|
| Real teardown | 665 stills, 1 a second, scaled to 448 px wide and smaller | "Hard Disk Drive Teardown ASMR Part 2 \| No Talking, No Music" by Tek4You, https://www.youtube.com/watch?v=RSPVUHy0hKQ, uploaded 2026-07-02 | CC BY (YouTube's metadata: "Creative Commons Attribution license (reuse allowed)"); the page names the author, the title and the link |
| Our film, close-ups | stills of our film v1 | our own Blender scene | this repository's licence, except the generated pictures below |
| Our scene from above | the same scene rendered again from one camera above the bench | our own Blender scene | the same |

## The start screen's drive

| File | What it is | Where it comes from | License |
|---|---|---|---|
| `web/public/hero/drive.glb` (486 kB, 20,240 triangles) | the open 3.5-inch drive shown live on the start screen | our own Blender model from the film (variant D), modelled by hand with a teardown video frame as reference; nothing generated or downloaded | this repository's licence |

Generated pictures visible in our stills: the drive lid's label (Higgsfield `seedream_5_0_flash`) and the two tools of the table above. The page says so. No still from any other video is used: the reference frame of the clip `xDO8-BTKMlc`, which has no reuse licence, sits only in a hidden comparison collection of the Blender file, and `scripts/atlas/render_top.py` keeps that collection out of the render.

## Covers of the sample videos

The start screen's sample cards (`web/public/samples/`) each show one real frame of a teardown or unboxing video, cropped 4:3. The 2.5-inch drive's label is blurred, so no serial number shows. Each card names the video's author.

| File | From | License |
|---|---|---|
| `hdd35.jpg` | "Hard Disk Drive Teardown ASMR Part 2" by Tek4You, https://www.youtube.com/watch?v=RSPVUHy0hKQ | CC BY |
| `router.jpg` | Jaybon Sapilan, https://www.youtube.com/watch?v=JHnmEgwWRFs | CC BY |
| `mouse.jpg` | Out of the BOX UNBOXING, https://www.youtube.com/watch?v=xpzzsreXcZQ | CC BY |
| `controller.jpg` | Angry Canadian Gamer, https://www.youtube.com/watch?v=jDANqx1G21U | CC BY |
| `hdd25.jpg` | Mostly Helpful, https://www.youtube.com/watch?v=kG2I9Gfz9k8 | CC BY |
| `dvd.jpg` | Carlos Mikael, https://www.youtube.com/watch?v=ic_L5zn-418 | CC BY |
