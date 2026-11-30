# e-waste app (Expo)

One Expo (React Native) codebase for the 3D teardown and build manual: iOS, Android and web, same design, two layouts.

- **Wide (web, tablet):** clickable step list on the left, 3D viewer on the right with a floating toolbar.
- **Narrow (phone):** viewer on top, step card below with Back / All steps / Next, squarer corners.

## Run

```sh
npm install
npm run web      # browser
npm run ios      # or: npm start, then scan the QR code in Expo Go
npm run android
```

## What it does

- Orbit (drag), zoom (pinch or wheel, clamped between 7 cm and 55 cm), Reset view.
- Soft slate background with key, fill and under lights (no environment map, so it renders the same on every platform).
- **Guides** toggle: floor grid (10 mm cells) and X/Y/Z axes. **Rulers** toggle: tick rulers on the width, depth and height edges, labelled with units (mm every 50 mm, or inches every inch) and the overall size at each end. **Units** toggles metric and imperial.
- **Phone:** the 3D view stays clear. Guides, Rulers, Units and Reset live under a three-bar menu popup in the header (it does not move the viewer), Replay sits top-right of the viewer, and the explode slider only appears while you zoom.
- Each step plays its animation at runtime (translate, rotate, fade), highlights the moving part, ghosts earlier parts, and flies the camera to the step's preset. Explode slider offsets parts by their manifest vectors.
- Arrow keys step through on the web.

## Data

`src/data/stepGraph.json` and `src/data/manifest.json` are the HDD demo's `StepGraph` and `ModelManifest` (see `schemas/`). `assets/models/hdd.glb` is the bpy worker's baked model of the demo, all 29 parts of the manifest.

The three files are copies, and a backend test (`backend/jobs/tests/test_demo_chain.py`) fails when one drifts:

| File here | Copied from |
|---|---|
| `assets/models/hdd.glb` | `fixtures/demo/model/model.glb` |
| `src/data/manifest.json` | `fixtures/demo/model/manifest.json` |
| `src/data/stepGraph.json` | `schemas/examples/hdd_demo/step_graph.json` |

After a new bake, copy them again.

What the viewer does with the baked model (`src/viewer/ModelScene.tsx`):

- It keeps the model's scene graph. The model parents 13 parts to others (the lid's screws and label to the lid, the four walls to the base, the head contact block to the head arm), so a child moves and fades with its parent.
- The two tool models (`torx_screwdriver`, `spudger`) stay hidden: this viewer plays no tool animation. They are AI-generated and sit outside the repository's open-source licence (`assets/ASSETS.md`).
- The clock-kit parts (ids that start with `inv_`) lie beside the drive from the start. During the teardown they are drawn faintly, as the web client draws them.
- The rulers and the size readout measure the drive alone, without the tools and the kit.

## Layout

```
App.tsx               layout switch (wide / narrow), shared state
src/viewer/           ViewerCanvas (gestures + r3f Canvas), ModelScene, CameraRig, Guides, math (poses, orbit)
src/ui/               StepList, StepDetail, Pill
src/data/             types, demo data, JSON
src/theme.ts          colours, radii, breakpoint
```
