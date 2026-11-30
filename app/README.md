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

`src/data/stepGraph.json` and `src/data/manifest.json` are the HDD demo's `StepGraph` and `ModelManifest` (see `schemas/`). `assets/models/hdd.glb` is the spike model, which has 9 of the manifest's 17 parts: steps whose part is missing from the GLB (the head dock, the clock-kit parts) show their text but animate nothing until the bpy worker's full model replaces it.

## Layout

```
App.tsx               layout switch (wide / narrow), shared state
src/viewer/           ViewerCanvas (gestures + r3f Canvas), ModelScene, CameraRig, Guides, math (poses, orbit)
src/ui/               StepList, StepDetail, Pill
src/data/             types, demo data, JSON
src/theme.ts          colours, radii, breakpoint
```
