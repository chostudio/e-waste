# What the web viewer can reuse instead of building

## TL;DR

- **No open-source project ships our viewer.** None found combines step playback, ghosting, exploded view and AR on r3f under a usable license (inference). The closest code is MIT `three-cad-viewer`, whose short `explode()` is worth porting [1][2][3][4][5].
- **The core is plain three.js and drei, not a library.** Build each step as a `VectorKeyframeTrack` on `partId.position` [18][20] and play it with drei `useAnimations` [25], `LoopOnce` and `clampWhenFinished` [23]. A part returns when its action is stopped or played backwards [6][24].
- **Use drei `<Outlines>` for the moving part, not a postprocessing pass.** Outlines is an inverted hull with no composer [31]; the postprocessing Outline needs an `EffectComposer` [32].
- **Use drei `CameraControls` for camera presets.** It wraps MIT `camera-controls` [41][42][43], which has `setLookAt(…, true)` transitions and `fitToBox` [44][45], and it already sets `touch-action: none` [47].
- **Use react-modal-sheet for the step list, not vaul.** vaul says it is unmaintained [59]. react-modal-sheet is MIT, has snap points, and leaves the canvas behind it interactive [61][62][63].
- **Skip `<model-viewer>` for v1, or pin three.js to 0.183.** model-viewer 4.4.0 declares `three ^0.183.0` and asks users to stay on that version [55][56]. Plain `rel="ar"` and Scene Viewer links (lane 07) need no library.
- **Avoid copying code from ExplodeView, cadog and the 2025–26 hackathon repos.** ExplodeView's license is contradictory [13][14], cadog is AGPL [16], and code without a license stays under exclusive copyright [17].

## Findings

### 1. Instruction viewers (need 1)

- **three-cad-viewer** (MIT [5]) renders tessellated CAD trees in three.js [1]. Its `explode()` [2] moves each part along its bounding-box centre minus the model centre [3], as one position track from 0 to the scaled offset [4]. Reusable: that algorithm. Not reusable: the viewer itself, which is vanilla three.js with its own data format (inference).
- **buildinginstructions.js** renders LEGO instructions with three.js and LDraw [7] and is public domain [8]. Tied to LDraw parts; reusable only as UX ideas (inference).
- **The three.js LDraw example** shows step *k* by hiding groups whose step is above *k* [9]. Reusable: that one-line filter.
- **GB3D** (GitBuilding, MIT [11]) scrubs a Blender-authored explosion with a slider [10]. Last npm release 2021 (unverified): unmaintained.
- **gltf-exploder** offers explode modes, an axial vector and a custom direction strategy [12]. Single author, 7 stars, Chinese-only docs (unverified): read, do not depend.
- **ExplodeView** shows a BSL-1.1 badge [13] but a README License section saying MIT [14]. Avoid.
- **cadog** (Zenodo, 2025) makes CAD implosion animations [15] and is AGPL-3.0-or-later [16]. Avoid copying.
- **Hackathon prior art.** CADEX and Assembl3D have no license file (unverified: GitHub API), so their code stays under exclusive copyright [17]. Physical Studio Code and EasyPiece-y list no public repository (unverified).

### 2. Step animation from data (need 2)

- **Built-in three.js is enough.** A `KeyframeTrack` is times plus values for one property [18]; `AnimationClip.parse` builds a clip from JSON [19]. Track names bind as `nodeName.property` [20], `[ ] . : /` are reserved [21], and `sanitizeNodeName` strips unsupported characters [22], so `PartsList.id` should be `[A-Za-z0-9_-]` (inference).
- **Move and return.** Track `${id}.position`, times `[0, d]`, values `[p0, p0 + v]`; play `LoopOnce` with `clampWhenFinished` to hold the end pose [23]. Undo with `timeScale = -1` [24] or `stop()`, which restores rest transforms [6]. drei `useAnimations` takes our clips plus an existing root [25], so runtime clips work on a `useGLTF` scene.
- **Tween libraries** are needed only for slider smoothing; the mixer covers steps (inference).
  - maath 0.10.8 `easing.damp3` damps three.js vectors per frame [26], but the repo is now the renamed `math` package with plain-array types [27].
  - The `@react-spring/three` README still targets react-three-fiber v6 [28].
  - GSAP is free for commercial use [29], but bars use in no-code tools competing with Webflow [30]; not an OSI license (inference).

### 3. Ghosting and highlight (need 3)

- **Outline the moving part with drei `<Outlines>`**, a child mesh drawing an inverted hull of its parent [31]. The postprocessing `Outline` needs `<EffectComposer autoClear={false}>` [32], an extra pass on phones (inference); postprocessing is Zlib [33] and supports three.js 0.168 to below 0.188 [34]. Stretch only.
- **Ghosting recipe** (no library): clone each part's material, since glTF materials are shared (inference); set `transparent`, `opacity = 0.3` and `depthWrite = false` [35][36]; keep the active part opaque; set `renderOrder` on ghosts [37]. Sorting "may not work in all cases" [38], and disabling depth writes avoids holes (inference).
- **iOS Safari.** Sorting behaves the same everywhere (inference). The iOS-specific risk is memory: a 2025 report shows an iOS 26-only crash when switching between large models [39]. Dispose the previous GLTF and keep the GLB small (inference).

### 4. Exploded view (need 4)

No library is worth a dependency. `Box3.setFromObject` gives each part's world box [40]; port three-cad-viewer's direction rule [3] and per-part track [4] with its MIT notice [5]. Prefer the manifest's `access_path` vector when present (inference).

### 5. Camera presets and touch (need 5)

- **drei `CameraControls`** wraps `camera-controls` (MIT) [41][42][43] and replaces lane 07's hand-written tween: `setLookAt(px, py, pz, tx, ty, tz, true)` animates to a step preset [44], `fitToBox(part, true)` frames the moving part [45], and two fingers dolly and truck by default [46].
- **Touch.** `camera-controls` sets `touch-action: none` [47], so the page does not scroll or zoom under the canvas.
- **drei `Bounds`** frames everything and needs `makeDefault` on the controls [48].
- **Battery.** `frameloop="demand"` while idle [49]; drei `PerformanceMonitor` to lower `dpr` when fps drops [50].

### 6. AR from the web (need 6)

- **`<model-viewer>`** (Apache-2.0 [54]) generates the USDZ on the fly when `quick-look` has no `ios-src` [51], but without animations [52]; `exportScene` returns the model as a GLB Blob [53]. Its peer range is three `^0.183.0` [55] and its README asks users to stay on the tested version [56], so an r3f app on r187 needs a pin or `--legacy-peer-deps` (inference).
- **Static exploded model.** Simplest: Blender also exports `manual_exploded.glb` and `.usdz` with parts at their exploded offsets, linked with `rel="ar"` and Scene Viewer as in lane 07 (inference).
- **USDZ in the browser.** r187's `USDZExporter` can bake animation clips [57] and has a `quickLookCompatible` option [58]. The runtime clips could become one Quick Look teardown loop, built client-side: a stretch goal for a real iPhone (inference).

### 7. Mobile UI (need 7)

- **Bottom sheet.** vaul is unmaintained [59]. **react-modal-sheet** (MIT [63]) uses Motion [60] and has snap points [61]; its root has `pointerEvents: 'none'` [62], so with no `Sheet.Backdrop` the canvas stays orbitable.
- **Capture.** `<input type="file" accept="video/*" capture="environment">` is simplest; `capture` is not Baseline [64], and desktop falls back to a file picker (inference). `MediaRecorder` is available across browsers since April 2021 [65]; choose a format with `isTypeSupported` [66].
- **Upload.** About 20 lines of XHR: `xhr.upload` gives progress [67]. Progress listeners force a CORS preflight [68], so the bucket CORS must allow `PUT` from the app origin. Uppy's AwsS3 plugin, signed by a custom function [69], is the heavier off-the-shelf option (inference).

### 8. Starter template and PWA (need 8)

- **Template.** The R3F docs start from `npm create vite` [70]: use the official `react-ts` template. The most-starred community template pins drei 9 and fiber 8 [71] and shows no license (unverified). Current: three 0.187.0, fiber 9.8.2, drei 10.7.9 (unverified: npm).
- **PWA.** vite-plugin-pwa is zero-config [72], but nothing needs offline use (inference). If added, keep GLBs out of the precache: Workbox skips files over 2 MiB by default [73].

## Reuse table

Versions, dates and star counts come from the npm registry and GitHub API on 2026-11-08 and are unverified unless cited.

| Need | Project or package | URL | License | Latest release / last commit | Maintained | How we use it | Risk |
|---|---|---|---|---|---|---|---|
| 1, 4 | three-cad-viewer | github.com/bernhard-42/three-cad-viewer | MIT [5] | 5.1.3, 2026-10-12 | yes | Port `explode()` | Not r3f |
| 1, 2, 6 | three.js r187: LDraw example, animation, USDZExporter | github.com/mrdoob/three.js | MIT (unverified) | r187, 2026-10-30 | yes | Step filter [9], clips [18], client USDZ [57] | Name sanitizing [22] |
| 1 | buildinginstructions.js | github.com/LasseD/buildinginstructions.js | Public domain [8] | commit 2026-10-23 | yes | UX ideas | LDraw only |
| 1 | GB3D | gitlab.com/gitbuilding/gb3d | MIT [11] | 0.2.0, 2021-11-01 | no | Reference | Stale |
| 4 | gltf-exploder | npmjs.com/package/gltf-exploder | MIT (unverified) | 1.0.2, 2026-06-08 | unclear | Read modes [12] | 7 stars |
| 1 | ExplodeView | npmjs.com/package/explodeview | BSL-1.1 vs MIT [13][14] | 1.0.24, 2026-04-24 | yes | Avoid | License conflict |
| 1 | cadog | zenodo.org/records/17142741 | AGPL-3.0+ [16] | 2025-09-17 | unclear | Avoid | Copyleft |
| 2, 3, 5 | @react-three/drei | github.com/pmndrs/drei | MIT (unverified) | 10.7.9, 2026-09-25 | yes | Animations, outlines, camera [25][31][43] | None |
| 2 | maath | github.com/pmndrs/math | MIT (unverified) | 0.10.8, 2024-07-07 | no [27] | Slider damping | Frozen |
| 2 | GSAP | gsap.com | Standard no-charge [29] | 3.15.1, 2026-11-04 | yes | Not needed | Restriction [30] |
| 2 | @react-spring/three | github.com/pmndrs/react-spring | MIT (unverified) | 10.1.2, 2026-06-24 | yes | Not needed | Stale docs [28] |
| 3 | @react-three/postprocessing | github.com/pmndrs/react-postprocessing | MIT (unverified) | 3.2.2, 2026-10-21 | yes | Stretch | Extra pass [32] |
| 5 | camera-controls | github.com/yomotsu/camera-controls | MIT [42] | 3.1.2, 2025-11-17 | yes | Via drei | None |
| 6 | @google/model-viewer | github.com/google/model-viewer | Apache-2.0 [54] | 4.4.0, 2026-10-09 | yes | Optional | three pin [55] |
| 7 | react-modal-sheet | github.com/Temzasse/react-modal-sheet | MIT [63] | 5.7.0, 2026-11-07 | yes | Step sheet | Needs `motion` [60] |
| 7 | vaul | github.com/emilkowalski/vaul | MIT (unverified) | 1.1.2, 2024-12-14 | no [59] | Avoid | Unmaintained |
| 7 | Browser APIs: `capture`, MediaRecorder, XHR | developer.mozilla.org | n/a | n/a | yes | Capture, upload [65][67] | `capture` not Baseline [64] |
| 7 | @uppy/aws-s3 | github.com/transloadit/uppy | MIT (unverified) | 6.3.1, 2026-11-03 | yes | Fallback | Weight |
| 8 | create-vite `react-ts` | github.com/vitejs/vite | MIT (unverified) | vite 8.3.6, 2026-11-05 | yes | Scaffold [70] | None |
| 8 | vite-plugin-pwa | github.com/vite-pwa/vite-plugin-pwa | MIT (unverified) | 2.0.0, 2026-10-03 | yes | Optional | 2 MiB precache [73] |
| 8 | vite-r3f-ts-template | github.com/pachoclo/vite-r3f-ts-template | none (unverified) | commit 2026-06-08 | partly | Avoid | Fiber 8 [71] |

## Implications for e-waste

- **Adopt:** `npm create vite@latest client -- --template react-ts` [70]; drei `useAnimations` with runtime clips [25], `Outlines` [31], `CameraControls` [43], `PerformanceMonitor` [50]; react-modal-sheet with motion [60]; an XHR presigned PUT [67].
- **Adapt:** port three-cad-viewer `explode()` with its MIT notice [3][4][5]; copy the LDraw step filter [9]; optionally maath `damp3` for the slider [26]; add a `THIRD_PARTY_NOTICES.md` (inference).
- **Avoid:** vaul [59], GSAP [30], ExplodeView [13][14], cadog [16], unlicensed hackathon code [17], a postprocessing outline in v1 [32], and `<model-viewer>` unless three.js is pinned to 0.183 [55][56].
- **Manifest contract:** restrict `PartsList.id` to `[A-Za-z0-9_-]` [21][22]; each step lists part ids, a motion vector, a duration and a camera `{position, target}` for `setLookAt` [44].

**Minimal file layout** (proposal):

```
client/src/viewer/
  ViewerScreen.tsx   Canvas (frameloop="demand"), sheet, toolbar
  manifest.ts        types + runtime validation of manifest.json
  useManual.ts       useGLTF; map part id -> Object3D; dispose on unmount
  clips.ts           step -> AnimationClip (VectorKeyframeTrack per part)
  StepPlayer.tsx     useAnimations(clips, scene); snap to k-1, play k
  ghosting.ts        clone materials; opacity 0.3, depthWrite false, renderOrder
  explode.ts         ported explode(): access_path or bbox direction
  CameraRig.tsx      drei CameraControls; setLookAt(..., true) per step
  StepSheet.tsx      react-modal-sheet, snap points, no backdrop
  ar.ts              rel="ar" and Scene Viewer URLs
client/src/capture/
  CaptureInput.tsx   <input type="file" accept="video/*" capture="environment">
  uploadPresigned.ts XHR PUT with upload.onprogress
```

## Risks and open questions

- Does ghosting with `depthWrite=false` look right on the HDD's nested parts, and does memory hold on iOS 26 [38][39]? Test on a real iPhone in the week-1 spike.
- `useAnimations` with clips built after load may need a memoised `clips` array to avoid rebinding; whether `useGLTF`'s cache shares materials across remounts is unverified (inference).
- Does `USDZExporter` animation output play in Quick Look on iOS 26 [57][58]? Untested.
- gltf-exploder's and the hackathon repos' licenses were read from the npm and GitHub APIs only (unverified).
- Devpost and MDPI returned HTTP 403 to WebFetch, so Physical Studio Code, EasyPiece-y and an MDPI *Computers* 2025 paper on open assembly documentation were not read.

## Sources

1. three-cad-viewer Readme. https://raw.githubusercontent.com/bernhard-42/three-cad-viewer/master/Readme.md
2. three-cad-viewer viewer.ts. https://raw.githubusercontent.com/bernhard-42/three-cad-viewer/master/src/core/viewer.ts
3. three-cad-viewer viewer.ts. https://raw.githubusercontent.com/bernhard-42/three-cad-viewer/master/src/core/viewer.ts
4. three-cad-viewer viewer.ts. https://raw.githubusercontent.com/bernhard-42/three-cad-viewer/master/src/core/viewer.ts
5. three-cad-viewer LICENSE. https://raw.githubusercontent.com/bernhard-42/three-cad-viewer/master/LICENSE
6. three-cad-viewer Changes.md (v5.1.2). https://raw.githubusercontent.com/bernhard-42/three-cad-viewer/master/Changes.md
7. buildinginstructions.js README. https://raw.githubusercontent.com/LasseD/buildinginstructions.js/master/README.md
8. buildinginstructions.js LICENSE. https://raw.githubusercontent.com/LasseD/buildinginstructions.js/master/LICENSE
9. three.js r187 LDraw example. https://raw.githubusercontent.com/mrdoob/three.js/r187/examples/webgl_loader_ldraw.html
10. GB3D README. https://gitlab.com/gitbuilding/gb3d/-/raw/master/README.md
11. GB3D README. https://gitlab.com/gitbuilding/gb3d/-/raw/master/README.md
12. gltf-exploder 1.0.2 README. https://cdn.jsdelivr.net/npm/gltf-exploder@1.0.2/README.md
13. ExplodeView 1.0.24 README. https://cdn.jsdelivr.net/npm/explodeview@1.0.24/README.md
14. ExplodeView 1.0.24 README. https://cdn.jsdelivr.net/npm/explodeview@1.0.24/README.md
15. cadog, Zenodo record API (2025-09-17). https://zenodo.org/api/records/17142741
16. cadog, Zenodo record API. https://zenodo.org/api/records/17142741
17. No License (choosealicense.com). https://choosealicense.com/no-permission/
18. KeyframeTrack (three.js docs). https://threejs.org/docs/pages/KeyframeTrack.html
19. AnimationClip (three.js docs). https://threejs.org/docs/pages/AnimationClip.html
20. PropertyBinding.js, r187. https://raw.githubusercontent.com/mrdoob/three.js/r187/src/animation/PropertyBinding.js
21. PropertyBinding.js, r187. https://raw.githubusercontent.com/mrdoob/three.js/r187/src/animation/PropertyBinding.js
22. PropertyBinding (three.js docs). https://threejs.org/docs/pages/PropertyBinding.html
23. AnimationAction (three.js docs). https://threejs.org/docs/pages/AnimationAction.html
24. AnimationAction (three.js docs). https://threejs.org/docs/pages/AnimationAction.html
25. drei docs: useAnimations. https://raw.githubusercontent.com/pmndrs/drei/master/docs/abstractions/use-animations.mdx
26. maath 0.10.8 README. https://raw.githubusercontent.com/pmndrs/math/maath%400.10.8/README.md
27. pmndrs/math README. https://raw.githubusercontent.com/pmndrs/math/main/README.md
28. @react-spring/three README. https://raw.githubusercontent.com/pmndrs/react-spring/next/targets/three/README.md
29. GSAP Standard License. https://gsap.com/standard-license/
30. GSAP Standard License. https://gsap.com/standard-license/
31. drei docs: Outlines. https://raw.githubusercontent.com/pmndrs/drei/master/docs/abstractions/outlines.mdx
32. react-postprocessing docs: Outline. https://raw.githubusercontent.com/pmndrs/react-postprocessing/master/docs/effects/outline.mdx
33. postprocessing README. https://raw.githubusercontent.com/pmndrs/postprocessing/main/README.md
34. postprocessing package.json. https://raw.githubusercontent.com/pmndrs/postprocessing/main/package.json
35. Material (three.js docs). https://threejs.org/docs/pages/Material.html
36. Material (three.js docs). https://threejs.org/docs/pages/Material.html
37. Object3D (three.js docs). https://threejs.org/docs/pages/Object3D.html
38. WebGLRenderer (three.js docs). https://threejs.org/docs/pages/WebGLRenderer.html
39. Memory limit crash on iOS 26 (three.js forum, 2025-09-14). https://discourse.threejs.org/t/memory-limit-crash-on-ios-26/86978
40. Box3 (three.js docs). https://threejs.org/docs/pages/Box3.html
41. camera-controls readme. https://raw.githubusercontent.com/yomotsu/camera-controls/dev/readme.md
42. camera-controls LICENSE. https://raw.githubusercontent.com/yomotsu/camera-controls/dev/LICENSE
43. drei docs: CameraControls. https://raw.githubusercontent.com/pmndrs/drei/master/docs/controls/camera-controls.mdx
44. camera-controls readme. https://raw.githubusercontent.com/yomotsu/camera-controls/dev/readme.md
45. camera-controls readme. https://raw.githubusercontent.com/yomotsu/camera-controls/dev/readme.md
46. camera-controls readme. https://raw.githubusercontent.com/yomotsu/camera-controls/dev/readme.md
47. camera-controls source. https://raw.githubusercontent.com/yomotsu/camera-controls/dev/src/CameraControls.ts
48. drei docs: Bounds. https://raw.githubusercontent.com/pmndrs/drei/master/docs/staging/bounds.mdx
49. R3F docs: Scaling performance. https://raw.githubusercontent.com/pmndrs/react-three-fiber/master/docs/advanced/scaling-performance.mdx
50. R3F docs: Scaling performance. https://raw.githubusercontent.com/pmndrs/react-three-fiber/master/docs/advanced/scaling-performance.mdx
51. model-viewer docs.json. https://raw.githubusercontent.com/google/model-viewer/master/packages/modelviewer.dev/data/docs.json
52. model-viewer docs.json. https://raw.githubusercontent.com/google/model-viewer/master/packages/modelviewer.dev/data/docs.json
53. model-viewer docs.json. https://raw.githubusercontent.com/google/model-viewer/master/packages/modelviewer.dev/data/docs.json
54. model-viewer LICENSE. https://raw.githubusercontent.com/google/model-viewer/master/LICENSE
55. model-viewer 4.4.0 package.json. https://raw.githubusercontent.com/google/model-viewer/v4.4.0/packages/model-viewer/package.json
56. model-viewer package README. https://raw.githubusercontent.com/google/model-viewer/master/packages/model-viewer/README.md
57. USDZExporter.js, r187. https://raw.githubusercontent.com/mrdoob/three.js/r187/examples/jsm/exporters/USDZExporter.js
58. USDZExporter.js, r187. https://raw.githubusercontent.com/mrdoob/three.js/r187/examples/jsm/exporters/USDZExporter.js
59. vaul README. https://raw.githubusercontent.com/emilkowalski/vaul/main/README.md
60. react-modal-sheet README. https://raw.githubusercontent.com/Temzasse/react-modal-sheet/main/README.md
61. react-modal-sheet README. https://raw.githubusercontent.com/Temzasse/react-modal-sheet/main/README.md
62. react-modal-sheet styles.ts. https://raw.githubusercontent.com/Temzasse/react-modal-sheet/main/src/styles.ts
63. react-modal-sheet LICENSE. https://raw.githubusercontent.com/Temzasse/react-modal-sheet/main/LICENSE
64. MDN: HTML attribute capture. https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/capture
65. MDN: MediaRecorder. https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder
66. MDN: MediaRecorder.isTypeSupported(). https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/isTypeSupported_static
67. MDN: XMLHttpRequest.upload. https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload
68. MDN: XMLHttpRequest.upload. https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload
69. @uppy/aws-s3 README. https://raw.githubusercontent.com/transloadit/uppy/main/packages/@uppy/aws-s3/README.md
70. R3F docs: Installation. https://raw.githubusercontent.com/pmndrs/react-three-fiber/master/docs/getting-started/installation.mdx
71. pachoclo/vite-r3f-ts-template package.json. https://raw.githubusercontent.com/pachoclo/vite-r3f-ts-template/main/package.json
72. vite-plugin-pwa README. https://raw.githubusercontent.com/vite-pwa/vite-plugin-pwa/main/README.md
73. vite-pwa docs: FAQ. https://raw.githubusercontent.com/vite-pwa/docs/main/guide/faq.md
