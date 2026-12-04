# First impression and detailed look: plan

Written 2026-12-04 at 11:31 PT. Read-only checkout: the design worktree (branch `feat/design-pass`, HEAD `1556b7d`). The submission is due at 14:00 PT. Synthesis C8 puts the visual freeze at about 12:45 PT, which leaves about 75 minutes of build. The "Build now" list below is about 75 minutes of required work, plus 15 minutes of optional items that are dropped first.

## What the code says (changes the syntheses)

> **Superseded in part by `review.md` section 2.** Two statements below are false on `main`: `web/public/` already
> exists (item 6), and `vA_pcb` carries a 180-degree rotation, so not every node has an identity transform
> (item 1). The explode table in B2 is also replaced by the review's vertical-only table.

1. **The detailed drive is an open drive with no lid.** `drive_detailed.glb` has 11 nodes: `vD_base`, `vD_base_detail`, `vD_head_flex_block`, `vD_head_arm`, `vD_head_dock`, `vA_pcb`, `vD_platter_1`, `vD_platter_clamp`, `vD_spindle_motor`, `vD_vcm_magnet_bottom`, `vD_vcm_top_plate`. Each one has an identity transform: positions are baked into the vertices, in metres with Y up, the same frame as `model.glb`. You see the platter, arm and magnets at once, so it is a good hero.
2. **`kit_detailed.glb` is not a finished clock.** It is the kit laid out flat on a bench mat (`bench_mat_build` at z ≈ 0.19 m, hands lying flat beside it). Its names (`kit_*`) do not map onto the app's `inv_*` parts. Synthesis H1 ("show the finished clock live") would need assembled poses written by hand, so it moves to "After submission".
3. **The explode can reuse the manifest's own numbers without loading the manifest.** The 10 drive parts in `fixtures/demo/model/manifest.json` have no parent. Their `explode_vector` values are: base 0, spindle_motor 0, pcb (0,0,-0.111), vcm_magnet_bottom (0,0,0.222), head_arm (0.190,0.152,0.228), head_flex_block (-0.190,-0.152,0.439), platter_1 (0,0,0.444), platter_clamp (0,0,0.556), vcm_top_plate (0,0,0.778), head_dock (0,0,0.889). With `EXPLODE_MM = 80` (`viewer/pose.ts`) and `toScene` (`viewer/coords.ts`), the hero gives the same explode as the manual. One table is enough, and it is checked against the fixture by a test.
4. **The look is a blueprint, and a test locks it.** The tokens are `--bg #0d3276` and `--accent #ffd23f`. `theme.test.ts` fails if `theme.ts` and `style.css` drift apart. The graphite palette from synthesis C6 would break this and split the Start screen's look from the Manual's. Keep the blue paper.
5. **Parts of the Viewer can be reused but are not exported.** `addStudio`, `Backdrop`, `BenchShadow` and the lamp set are module-private in `web/src/viewer/Viewer.tsx`. The 3D pieces already in the bundle are `CameraControls` (with a working idle spin, `controls.rotate(delta * SPIN_RAD_PER_S)`), `ContactShadows`, `PerformanceMonitor` with the `quality.ts` ladder, and `useGLTF(url, false, true)`. The installed `drei` also ships `Html`.
6. **The entry chunk has no three.js today.** `App.tsx` loads `ManualScreen` lazily. `web/public/` does not exist, so the hero assets would be the first files in it. Caddy (`deploy/vm/Caddyfile`) serves `/srv/client` and already sets the type `model/gltf-binary` for `*.glb`.
7. **The live-uploads flag is off by default** (`screens/start.ts`). So the only primary action on the judges' build is "Try the recorded demo", and it starts the replay, not the manual directly.
8. **The old poster cannot be reused.** `shot-detailed-ao.png` is 1280x800 on a graphite `#10141c` background, from a different camera, so it would not crossfade cleanly. The poster has to be captured from the hero itself (item B5).
9. **Heavy checks run on a separate machine.** `vite build` and the test suites run there, not on the laptop used for the demo.

## Build now (about 75 min required, plus 15 min optional)

### B1. Hero asset in the client (5 min)
- **Files:** new `web/public/hero/drive.glb`, a copy of `work/look/realtime/drive_detailed.glb` (a git-ignored working folder) (486 KB). No fixture is touched.
- **Libraries:** none.
- **Acceptance:** after `npm run build`, `dist/hero/drive.glb` exists and its `shasum` matches the source.
- **Sources:**
  - https://gltf-transform.dev/cli (no `optimize`: it renames or joins nodes)
  - https://threejs.org/docs/pages/DRACOLoader.html (no Draco)

### B2. Explode table and intro timing as pure functions, test first (10 min)
- **Files:** new `web/src/start/hero.ts` and `web/src/start/hero.test.ts`. No React in `hero.ts`.
- **What it contains:**
  - `partIdOf(node)`: strips `/^v[DA]_/` and maps `base_detail` to `base`.
  - `HERO_EXPLODE`: the 10 vectors from finding 3.
  - `heroOffset(id, s)`: `toScene(scale(v, EXPLODE_MM * s))`.
  - `heroLift(s)`: how far to raise the whole group so the PCB, which explodes downward, never sinks under the bench.
  - `introAt(t)`: assembled for 0.4 s, then `easeInOutCubic` to the exploded value 0.6 over 1.6 s, then hold. Each part starts `rank × 70 ms` later, outer parts first: vcm_top_plate, head_dock, clamp, platter, flex, arm, magnet, pcb.
- **Tests:**
  - The table equals `explode_vector` in `fixtures/demo/model/manifest.json`, read with `node:fs`, the way `theme.test.ts` reads the stylesheet.
  - `partIdOf` maps all 11 node names.
  - `heroLift(s) ≥ 0`, and `heroLift(s)` added to the PCB's offset is ≥ 0.
  - `introAt(0) = 0`, `introAt(10) = 0.6`, and the value never decreases.
- **Sources:**
  - https://superhivemarket.com/products/explodeview/docs ("keep the animation short (1–2 seconds) and use Stagger")
  - https://discourse.threejs.org/t/how-can-i-split-a-glb-model-into-all-parts-in-react-three-fiber/32084

### B3. `HeroScene.tsx`: the live drive, lit by the manual's own studio (30 min)
- **Files:**
  - New `web/src/start/HeroScene.tsx`.
  - `web/src/viewer/Viewer.tsx` gets export-only changes: export `addStudio`, move the four lamps into an exported `<StudioLights/>`, and export the shadow part of `BenchShadow`. There is no behaviour change in the manual.
- **Libraries:** all already pinned: `@react-three/fiber` 9.8.2 (`Canvas`, `useFrame`) and `@react-three/drei` 10.7.9 (`useGLTF`, `CameraControls`, `ContactShadows`, `PerformanceMonitor`). Use `THREE.MathUtils.damp`. No new dependency.
- **Canvas:**
  - `frameloop="demand"` with `invalidate()` inside `useFrame` while animating or spinning.
  - `gl={{ alpha: true }}` so the CSS grid paper shows through. Do not use `Backdrop`, which is opaque and would show its darker corners as a box on the page.
  - `dpr` from `initialQuality` / `nextQuality` (`quality.ts`), with `PerformanceMonitor`, exactly as the manual does it.
  - `onCreated={addStudio}`, plus a `webglcontextlost` listener: call `preventDefault()` and report "lost" to the parent.
- **Shadow:** `ContactShadows` with the manual's values. Leave out the pool-of-light mesh: its additive blending writes alpha = 1 on a transparent canvas and would draw a dark disc.
- **Model:**
  - Load with `useGLTF("/hero/drive.glb", false, true)` and call `useGLTF.preload` with the same arguments at module top.
  - Keep Blender's exported materials. Do not run `dressRig`: it needs the manifest's Rig and would overwrite the film's roughness and metalness values.
  - Every frame, set `node.position` to `heroOffset(partIdOf(node.name), p)` plus `heroLift`.
- **Camera:**
  - `CameraControls makeDefault`. The opening pose is the film's three-quarter view from above, starting near position (-0.10, 0.13, 0.17) m and target (0, 0.008, 0); tune it once by eye.
  - Clamp the polar angle (`minPolarAngle 0.2`, `maxPolarAngle 1.35`, never under the bench) and the distance (`min/maxDistance` 0.15 to 0.4).
  - Idle spin uses the manual's `controls.rotate(delta * 0.25, 0, true)`, and stops for good on `controlstart`.
- **Explode / Assemble:** a real DOM button, owned by the parent, sets the target to 0 or 0.6. `useFrame` damps toward it with λ ≈ 6.
- **Reduced motion:** under `prefers-reduced-motion`, render the exploded pose at once, with no spin and no intro.
- **Ready signal:** once the GLB has loaded and one frame has been drawn, call `onReady()`.
- **Acceptance:**
  - At 1440x900 the drive assembles, then explodes in about 2 s, then turns slowly.
  - A drag stops the spin. Explode and Assemble animate both ways.
  - No part goes below the bench shadow.
  - The manual still renders as before: open the demo manual and check step 1 and the finished step.
- **Sources:**
  - https://threejs.org/docs/pages/MeshStandardMaterial.html ("always specify an environment map" for metal)
  - https://drei.docs.pmnd.rs/staging/contact-shadows
  - https://drei.docs.pmnd.rs/loaders/gltf-use-gltf
  - https://r3f.docs.pmnd.rs/advanced/scaling-performance
  - https://drei.docs.pmnd.rs/performances/performance-monitor
  - https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion
  - https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html

### B4. Start screen: the drive replaces the empty view; poster first, then live (20 min)
- **Files:** `web/src/screens/StartScreen.tsx`, `web/src/style.css`, `web/src/App.tsx` (the comment only: three.js now also loads on the start screen after first paint, on wide screens).
- **Libraries:** React `lazy` and `Suspense`. The existing `ErrorBoundary` or a small boundary inside the component.
- **`HeroView`** replaces `EmptyView`:
  - A `<figure className="drawing-view hero">` with an `<img src="/hero/poster.webp" fetchPriority="high" width height alt="...">`.
  - The lazy `HeroScene` stacked absolutely on top of it, inside a box sized with CSS `aspect-ratio` (4/3 wide, 1/1 narrow), so there is zero layout shift.
  - The canvas has `opacity: 0` and fades to 1 over 400 ms on `onReady`, and only then does the poster fade out.
- **When to mount the live canvas:** only when `matchMedia("(min-width: 900px) and (hover: hover)")` matches, `canvas.getContext("webgl2")` is not null, and after `requestIdleCallback` (with a `setTimeout(…, 200)` fallback). Phones and tablets keep the poster: this removes the iOS memory and context-loss risk, and judges use laptops. On context loss or a boundary error, unmount the canvas and keep the poster.
- **Wide layout (≥ 900px):**
  - `.drawing` gets `grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); grid-template-areas: "copy view" "key view" "key title"`. The view becomes the dominant area, and the key list moves under the copy.
  - `.page.start` gets `max-width: 1280px`.
  - Keep the frame, ticks, zone marks and the dash-dot centre lines (`.view-centre`) as an SVG behind the canvas: the blueprint identity stays as texture.
- **Balloons:** they keep meaning **pipeline steps** in the key list (the decision from synthesis B3). The balloon-and-leader graphic around the empty outline goes, because the view is no longer empty.
- **Caption and controls:**
  - Figcaption: `Device: 3.5-inch hard drive (the demo's)`.
  - Below the view, in the mono label style, a hint "Drag to turn" and the Explode/Assemble button (a real `<button>`, 48 px target).
  - Give the canvas wrapper `role="img"` and an `aria-label`.
- **Title block:** it becomes true data: Title `3.5-inch hard drive`, Scale `1:1, live 3D`, Sheet `1 of 1`.
- **Copy:** the owner picks the headline (his voice). Keep the headline and lead as plain text that renders at once, with no fade. One action stays accent-coloured: "Try the recorded demo". Suggested label change, also his call: "See the hard drive become a clock".
- **Acceptance:**
  - At 1440x900 the headline, the primary CTA and the whole drive are above the fold.
  - The first painted frame shows the poster, never an empty box.
  - With WebGL disabled (Chrome flag) the poster stays and nothing errors.
  - The saved-job card and the `liveUploads` branch still render.
- **Sources:**
  - https://web.dev/articles/optimize-lcp ("Never lazy-load your LCP image")
  - https://web.dev/articles/optimize-cls ("aspect-ratio")
  - https://vite.dev/guide/features#dynamic-import
  - https://temrysh.com/ (WebGL over plain HTML with a one-class fallback)
  - https://venusaurelia.com/en (poster first, "View 360° — drag")
  - https://www.nngroup.com/articles/homepage-design-principles/
  - https://research.google/blog/users-love-simple-and-familiar-designs-why-websites-need-to-make-a-great-first-impression/

### B5. Poster captured from the hero itself (10 min)
- **Files:** new `web/public/hero/poster.webp`, plus one `<link rel="preload" as="image" href="/hero/poster.webp" fetchpriority="high">` in `web/index.html`.
- **Capture:**
  - A dev-only query flag (`?poster`, read in `HeroScene`) holds progress at 0 (assembled, which is the intro's first frame, so the crossfade cannot be seen), turns the spin off and sets `preserveDrawingBuffer: true`.
  - At 1440x900 in Chrome, take `canvas.toDataURL("image/png")` with alpha, decode it to PNG, then run `cwebp -q 82 -alpha_q 90`.
  - Target 60-200 KB.
- **Acceptance:** with the network throttled, the poster and the live frame line up with no jump when the canvas fades in. The poster is transparent, so the grid shows through it as it does through the canvas.
- **Sources:**
  - https://web.dev/articles/lcp
  - https://venusaurelia.com/en (`hero-sunset4k-desktop-poster.webp`)

### B6. Checks, one look, review, push (about 10 min; runs on a separate machine)
- `(cd web && npx tsc --noEmit && npm run build && npm test)`.
- Entry chunk free of three.js: `grep -l WebGLRenderer web/dist/assets/index-*.js` must print nothing. `HeroScene` and `ManualScreen` must share one three.js chunk; check `dist/assets` names and sizes.
- Look once at one small sheet: 1440x900 in Chrome and in Safari, the first frame and the exploded frame. Then, per the project rules: commit, `/code-review <level> 1556b7d..HEAD`, `review-done`, `git push`.
- Judges see this only after the client is rebuilt on the VM: `scripts/vm-push.sh` (`deploy/vm/README.md`). That is the owner's step, if the image is not rebuilt there.

### Optional, in this order, only before the freeze
- **O1. AgX A/B on the hero only (5 min).** `gl={{ alpha: true, toneMapping: AgXToneMapping }}`, with exposure retuned between 0.92 and about 1.2. Keep it only if the platter and lid look closer to the film; otherwise keep ACES. Do not touch the manual's Canvas today.
  - Sources: https://discourse.threejs.org/t/is-agx-tonemapping-implemented-correctly/60609 , https://r3f.docs.pmnd.rs/api/canvas
- **O2. Part tags after the explode (15-20 min).** Four or five drei `<Html center>` tags (`PLATTER`, `SPINDLE MOTOR`, `ACTUATOR ARM`, `VCM MAGNET`, `PCB`) as children of their nodes, so they follow the explode.
  - Use letters A-E so they never clash with the pipeline balloons 1-5.
  - Show them only when progress > 0.55. Leave `distanceFactor` unset, use no `transform`, no `occlude="blending"`, and `zIndexRange={[20, 0]}`.
  - Mono font, 14 px minimum (the project rule is nothing under 14 px, which overrides synthesis G's 11 px).
  - Check for overlap at 1280x720 and 1440x900.
  - Sources: https://drei.docs.pmnd.rs/misc/html , https://raw.githubusercontent.com/pmndrs/drei/master/src/web/Html.tsx , https://modelviewer.dev/examples/annotations/
- **O3. Live craft line in the figcaption (5-10 min).** `gl.info.render.triangles` and a running-average fps from `useFrame`, for example "32,446 triangles · live". Never hard-code 120.
  - Source: https://temrysh.com/ ("Frame rate, this device")

## After submission
- Scroll-driven disassembly ending on the clock face (drei `ScrollControls`, a progress ref, a stage table), behind a flag, and only after the safari-gate check (synthesis A7, B8, E4).
- A finished-clock hero: author the assembled kit poses on the platter in Blender (or take them from the step graph's build steps), then show the drive and the kit together (synthesis H1).
- Swapping the detailed geometry into the manual viewer for parts whose sizes match (`pcb`, `platter_1`, `platter_clamp`, `spindle_motor`, `base` with the walls hidden). Re-measure the bounding boxes first. The actuator parts differ by 35-61 mm (`REFERENCES.md`) (synthesis H5).
- AgX for the manual as well, once the A/B is judged across steps (synthesis D1).
- A `webglcontextlost` and `webglcontextrestored` handler in `Viewer.tsx`, remounting by a React key (synthesis F4).
- N8AO with SMAA: it needs the owner's yes for three new dependencies, plus a measurement with `frameloop="demand"` (synthesis D4).
- Guided hotspots: a saved `setLookAt` per part, prev/next with J/K, an idle tour, and the same data for the manual steps (synthesis G4).
- Hover link between tag and part, using the `Outlines` portal pattern (synthesis G3). A facing-away dim (synthesis G5).
- A spec line from real pipeline counts (parts, hazards), read from the job, never typed in (synthesis A1, B7).
- A plotter draw-on intro for the sheet lines (synthesis B5). A display web font (synthesis G2).
- Manual step grammar: "Step N · Remove X", a tool chip (synthesis B6).
- Lighthouse desktop run on `vite preview`: LCP ≤ 2.5 s, CLS 0 (synthesis F6).
- The label photo as a decal, after redaction is designed (`PLAN.md` option C).

## Skip, and why
- **Graphite palette or a new accent:** it breaks `theme.test.ts` and the blueprint look that every other screen and the manual backdrop use. "Coherent product experience" is a judging criterion.
- **`kit_detailed.glb` in the hero today:** it is a flat layout on a mat with no assembled pose, and its names do not map onto `model.glb`.
- **New dependencies** (gsap and ScrollTrigger, `@react-three/postprocessing`, `n8ao`, zustand, Theatre.js): each needs an install approval, and drei and React state already do the job.
- **Draco, meshopt, `gltf-transform optimize`, decimation:** the file is 486 KB and already measured at the 120 Hz cap. These steps risk renamed nodes and soft bevels.
- **drei `Stage` or `Environment preset=`:** they fetch an HDRI from a CDN, and `Stage` adjusts the camera itself. The studio built in code already covers lighting.
- **Anisotropy, baked AO, lightmaps:** the detailed GLBs have no UVs and no tangents.
- **`dressRig` or `finish.ts` on the hero:** it would overwrite Blender's material values with the procedural finishes made for the primitives.
- **The pool-of-light mesh and `Backdrop` on the hero:** opaque output on a transparent canvas draws a dark box or disc.
- **Scroll-jacking, a press-to-start loader gate, endless auto-motion without a stop:** they add risk and friction. The spin stops on the first touch and is off under reduced motion.
- **Html `transform`/`sprite` modes and `occlude="blending"`:** the text comes out blurry, and the tags stop being clickable.
- **Stack talk on the hero** ("32k triangles" as a headline): put it in the Devpost text. At most it goes in the small optional craft caption (O3).
- **The live canvas on phones and tablets:** poster only. It avoids iOS context loss, and judges use laptops.

## Risks
- **Safari (macOS):**
  - The canvas is transparent and its opacity fades in CSS; check once in Safari 17 or later.
  - Context loss falls back to the poster.
  - Test `requestIdleCallback`: Safari ships it only recently, so keep the `setTimeout` fallback.
  - The hero is a fixed-size canvas with no scroll animation. The safari-gate items still apply to "canvas rendering" and the "hero section": one Safari look at 1440x900 is the minimum. A real iPhone only needs to show the poster plus working buttons.
- **iOS:** the live canvas is gated off by `(min-width: 900px) and (hover: hover)`. An iPad with a trackpad may match the gate, so one look there is enough. The fallback is the poster.
- **Bundle:** the entry chunk must stay free of three.js (B6 grep). Three.js now downloads on the start screen after idle, but only on wide screens with hover, and then it is already cached when the manual opens. `chunkSizeWarningLimit` stays at 1400.
- **Recorded demo chain:** no file under `fixtures/` or `schemas/examples/hdd_demo/` changes. `Viewer.tsx` gets exports only. Acceptance means opening the demo manual and checking step 1, one mid step and the finished step look as before. The hero has its own GLB under `web/public/hero/`, so the manual's model path is untouched.
- **First paint:**
  - The poster is preloaded with `fetchpriority="high"`, the text is never faded, and the box is sized by `aspect-ratio`.
  - The canvas becomes visible only after its first drawn frame. With `frameloop="demand"` a missing `invalidate()` after load would leave the canvas empty, but it stays invisible over the poster rather than showing as a blank.
- **Compression:** Caddy's `encode zstd gzip` may not compress `model/gltf-binary`. That is 486 KB at worst and it does not block anything. Check with `curl -sI -H 'Accept-Encoding: gzip'` on the VM after deploy.
- **Time:** it is 11:31 PT now, with the freeze at about 12:45. If B3 is not rendering correctly by about 12:20, ship B4 with the poster only (still a big step up from the dashed outline) and keep the canvas behind a flag. Run `npm run build` and the tests on a separate machine.