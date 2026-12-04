## A. Awwwards single-object scroll stories

Five lanes. Only two references were opened and quoted with any depth: Venus Aurelia (A1, A5) and temrysh.com (A4, which read the HTML and the minified JS). The Shrinking Apartment (A2) is known only from a third-party description page and its Awwwards tags. NASA (A3) could not be reached at all. None of the lanes watched a site run in a real browser, so every motion or scroll mechanic below is our own design inspired by a quoted pattern. It was not copied from source. The recommendations are ordered by value per hour, given about 2 hours of build time.

Local facts checked for this synthesis:
- `work/look/realtime/shot-detailed-ao.png` already exists and can be the poster frame.
- `web/src/viewer/Viewer.tsx` already imports drei helpers (OrbitControls, Environment or ContactShadows family). The hero can reuse the viewer's setup instead of starting over.

### 1. One-object hero with real HTML copy over a live canvas, falling back to the drawing sheet (about 45-60 min, do this first)
- **Layout:** StartScreen becomes two layers. One full-viewport R3F `<Canvas>` holds `drive_detailed.glb` alone: centred, slow auto-rotate, ContactShadows plus the viewer's existing environment light. Real HTML sits over it: one headline, one short promise line, one primary CTA ("Start teardown", which opens the HDD manual) and one visually quieter secondary ("Film your gadget"). Today's two equal buttons lose their equal weight.
- **Fallback:** if `getContext('webgl2')` returns null or the Canvas error boundary trips, render today's engineering-drawing sheet unchanged. It is already built, so this costs almost nothing.
- **Spec line:** add a short spec line under the headline (3.5 in drive · N parts · N hazards · 1 wall clock), using the pipeline's real counts.
- Evidence:
  - temrysh.com opens on a WebGL film and keeps the content as plain HTML. Its fallback is one class switch, `classList.add(\`nofilm\`)` (https://temrysh.com/assets/main-JOz82xtS.js, https://temrysh.com/).
  - Venus Aurelia's hero has one short tagline ("Built for the hour after sunset."), a spec list and a primary button with a secondary one (https://venusaurelia.com/en, https://venusaurelia.com).

### 2. Instant poster, then fade in the live model, with no blocking loader (about 15-20 min)
- **Poster:** put `shot-detailed-ao.png` (or a fresh still of the drive) behind the canvas as a CSS background, so the first paint is already the Blender-quality drive.
- **Fade-in:** call `useGLTF.preload` for both detailed GLBs and wrap the model in Suspense. When the model is ready, fade the canvas opacity in over about 400 ms.
- **Optional loader:** a small mono `useProgress` percentage in a corner ("Preparing the teardown 42%"). Never a press-to-start gate.
- Evidence:
  - Venus Aurelia gates its first view with a "Preparing the yacht" counter and paints a poster first (`hero-sunset4k-desktop-poster.webp`) (https://venusaurelia.com/en).
  - temrysh.com uses no spinner. It inlines critical CSS and preloads one font (https://temrysh.com/).
  - Our assets total 0.86 MB, so a poster plus a fade beats a full loader screen.

### 3. Drag to rotate, auto-rotate until touched, plus a short scripted intro move (about 25-30 min)
- **Controls:** OrbitControls with damping, clamped polar angle, zoom off (or tightly clamped) and `autoRotate` that stops on the first pointer-down. Add a small Reset button.
- **Intro move:** on load, a 2-3 s eased dolly-in with a slight orbit, written into the camera inside `useFrame`, then control passes to the user. This gives the cinematic feel without scroll-jacking.
- Evidence:
  - The only 3D interaction confirmed on Venus Aurelia is "View 360° — drag the yacht, or…" (https://venusaurelia.com/en).
  - Shrinking Apartment ends on "Drag to turn the map." (https://awedeco.com/t/the-shrinking-apartment/).

### 4. Balloons 1-5 anchored to real parts as hotspots (about 20-30 min)
- **Anchoring:** keep today's numbered balloons, but place them with drei `<Html>` at the world positions of the matching nodes. Strip the `vD_`/`vA_` prefixes to match `model.glb` names.
- **Behaviour:** clicking a balloon opens the manual at that part.
- **Check:** test at 1280x720 and 1440x900, because Html labels can overlap.
- Evidence:
  - Venus Aurelia orbits its object with "a hotspot per stage" (https://www.awwwards.com/sites/venus-aurelia-105).
  - Shrinking Apartment pairs each stage with a heading and a figure, for example "Houston: 976 sq ft" (https://awedeco.com/t/the-shrinking-apartment/).

### 5. Live craft caption: triangles, MB and live fps (about 10-15 min)
- **What:** a mono line in a corner such as "32,446 triangles · 0.86 MB · 118 fps".
- **Source of the numbers:** fps from a `useFrame` running average and triangles from `gl.info.render.triangles`. Never hard-code 120.
- **Why:** it backs up the "like in Blender, but live" claim for the Design and Presentation judges.
- Evidence: temrysh.com shows its own cost live, under the label "Frame rate, this device" (https://temrysh.com/).

### 6. Reduced-motion and touch paths (about 10 min)
- **Behaviour:** under `prefers-reduced-motion` or `(hover: none)`, turn off the auto-rotate and the intro move and cap DPR at 1.5. Full quality stays the default, because judges use laptops.
- Evidence: temrysh.com cuts the work on touch, `q.count=Math.round(q.count*.5)` (https://temrysh.com/assets/main-JOz82xtS.js).

### 7. Stretch: scroll-driven disassembly that ends on the clock face (60-90 min, only if items 1-5 are shipped and green)
- **Mechanics:** a sticky canvas over a 300-400vh track. Scroll progress goes into a ref (not React state) that `useFrame` reads. A table of `{nodeName, start, end, dir}` makes parts leave in a fixed order: cover and screws, then the PCB, then the magnets, then the actuator. The platter stays to the end and becomes the clock face, and the CTA fades in over it.
- **Captions:** one caption at a time per stage. The two CTAs stay visible from the first frame.
- **Tooling:** drei ScrollControls needs no new dependency.
- **Flag:** ship it behind a flag, with item 1 as the default.
- Evidence:
  - Shrinking Apartment: "pieces leave in a fixed order, starting with the extras", driven by "Scroll and watch one apartment lose its furniture…" (https://awedeco.com/t/the-shrinking-apartment/).
  - Awwwards tags it "GSAP, and Three.js", "Scrolling" (https://www.awwwards.com/sites/the-shrinking-apartment).
  - Venus Aurelia: "One scroll takes the camera round her…" (https://www.awwwards.com/sites/venus-aurelia-105).

### 8. Optional: chapter rail tied to the pipeline (about 15-20 min)
- **What:** a small numbered rail (I Identify · II Parts · III Hazards · IV Builds · V Manual) on the start screen or the manual. It reads as one coherent product, which is part of the Design criterion.
- Evidence: Venus Aurelia labels its chapters "IV · Aboard" (https://venusaurelia.com/en).

### Skip, and why
- **Multi-scene WebGL film** (temrysh's four scenes, VEYL/NACRE's film archive): several hours of shader and choreography work, and a half-finished film looks worse than the current clean sheet.
- **Copying Venus Aurelia's scroll-orbit camera literally:** A1 could not confirm how it works (the fetch returned text only). Only the Awwwards description supports it, so it stays at stretch level (item 7).
- **Press-to-start loader gate** (the helm wheel): it adds a click between the judge and the product. Our assets are small enough to skip it.
- **NASA (nasateamw.com) 3D-plus-photo pairing:** no content was verified, and a local network filter flagged the domain. Do not build on it, and do not open it on the demo laptop until it has been checked.
- **Exact fonts or easing from the references:** no lane saw font names or timings. Pick our own pairing: a large display face plus a mono for labels and balloon numbers, which keeps the engineering-drawing identity.
- **The noscript fallback:** irrelevant for a React SPA. The WebGL check plus the drawing-sheet fallback covers the real risk.

### Build order if time runs short
1. Items 1 and 2 (about 75 min).
2. Item 3 (+30 min).
3. Items 5 and 6 (+20 min).
4. Item 4 if anything is left. Items 7 and 8 only on spare time.

Before saying it is ready, run the Web checks (`tsc`, build, tests) and do one look at 1440x900 in Safari and Chrome.

## B. Teardown and exploded-view storytelling

Repo check (read-only, branch feat/design-pass) changes the cost of the top items. `web/src/viewer/pose.ts` already has `explodeOffset(model, id, slider)`, which moves each part along its manifest `explode_vector` (80 mm per slider unit, ancestors included, with tests). `Viewer.tsx` already takes an `explode` prop (0..1) and bakes a studio environment map with PMREM. `ManualScreen.tsx` already has an explode range slider. `StartScreen.tsx` (178 lines) has no Canvas: it is an SVG sheet, and its balloons 1-5 stand for the **pipeline steps** ("what the app does, in order"), not for parts. The GLBs on disk are `drive_detailed.glb` 486 KB and `kit_detailed.glb` 365 KB.

So the explode does not need new per-node offsets. What remains is putting the existing Viewer on the first screen and staging it.

### Ranked by value per hour

**1. The first screen shows the real detailed drive, which explodes by itself on load. Then the user gets orbit, an Explode/Assemble toggle and the existing slider. (~40-50 min)**
- Mount the existing `Viewer` in place of the empty dashed outline. Load the detailed meshes, mapped onto the model's part ids by stripping the vD_/vA_ prefix.
- Animate `explode` from 0 to about 0.6 over 2-3 s with damping in `useFrame` (no snapping). Then hand control to the user through a toggle and the slider already used in ManualScreen.
- Do not hijack page scroll. Honour `prefers-reduced-motion` by showing the exploded pose without animation.
- Why it ranks first: it hits the owner's "like in Blender" goal and the Design criterion at once, and most of the code already exists. One explode value also links the first screen to the manual.
- Sources:
  - https://www.builder.io/blog/webgl-scroll-animation ("single 3D model driven by scroll"; eases toward a progress target)
  - https://21st.dev/@ezam0000/components/ezpz-exploded-showcase.md ("Explode and reassemble parts, rotate the model ... inspect individual pieces"). Feature checklist only.
  - https://discourse.threejs.org/t/3d-watch-playground-experience-theatre-js-r3f/77329.md (an R3F hero that is animated first, then inspected up close)

**2. Copy in the teardown voice: a lowercase verdict headline, a one-line deck, the exact device name and nothing else. (~15 min)**
- The headline states a finding rather than a feature. The idea: the dead drive is full of parts worth keeping. The deck reads "3.5-inch hard drive → wall clock; the platter becomes the clock face". Keep two buttons and no extra chrome.
- Sources:
  - https://www.ifixit.com/Teardown ("We took the Duo all the way down to the gears.")
  - https://www.ifixit.com/News/119895/iphone-duo-teardown (title plus verdict deck)
  - https://teenage.engineering/products/op-1 (short lowercase headline, plain spec lists)
  - https://www.dezeen.com/2022/08/19/nothing-phone-1-design/ ("lovely tech ... is always just covered")

**3. Curate 4-5 hero parts with leader lines and real labels; dim the rest. (~30-45 min)**
- Hero parts: platter, spindle motor, actuator arm with voice coil, magnet, PCB.
- Draw thin orthogonal leaders to small uppercase mono labels that track the parts (drei `Html`, or SVG points projected each frame). Use real component names and specs, such as "T8 Torx" for the screws. Use the same names in the labels, the parts list and the manual steps.
- Show hierarchy through opacity, not stroke weight: the hovered part's leader is bright and the others are dim. Hovering a part lifts it slightly and shows its name; clicking it opens the manual.
- Decision for the owner: balloons 1-5 now mean pipeline steps. Either keep them as steps and give parts their own letters, or remap the balloons to parts. Do not mix the two meanings.
- Sources:
  - https://androidcentral.com/phones/nothing-phone-1-design-interview ("There are over 400 components ... assembled in layers.")
  - https://www.dezeen.com/2022/08/19/nothing-phone-1-design/ ("Massimo Vignelli's New York City subway map", a line system)
  - https://www.ifixit.com/Guide/How+to+create+a+Teardown/12 ("TR8 Torx Security Screwdriver", exact names)
  - https://chrislemke.github.io/website_designs/examples/Blueprint_Technical.html ("All lines maintain a consistent 1px or 2px weight.")

**4. Typeset the drawing sheet so it reads as premium. CSS and SVG only, nothing in R3F. (~30-40 min)**
- One deep field color, one accent, and white text at 90/60/30% opacity tiers.
- 1px hairlines and a 20/100 px grid at 3-8% opacity, with square corners and L-shaped corner brackets.
- One large display face set tight, and 10-11 px uppercase mono labels with letter-spacing.
- Real dimension lines with end ticks around the drive. The 101.6 mm width of a 3.5-inch drive turns decoration into information.
- Skip sci-fi fonts.
- Sources:
  - https://kombai.com/gallery/inspirations/cobalt-blueprint/ ("1px rule with end-ticks for dimension callouts")
  - https://chrislemke.github.io/website_designs/examples/Blueprint_Technical.html ("Graph-paper grid at 3-8% opacity, with 20px minor and 100px major divisions.")

**5. Open with a plotter-style draw-on that hands over to 3D. (~20-30 min)**
- Draw the sheet frame, then the outline, then the leaders, in under 1.5 s.
- The flat line work then fades out as the meshes fade in, and the labels stay attached.
- The drawing doubles as the loading state, so the first paint is never empty while the GLB loads. Use CSS and SVG only, and respect reduced motion.
- Sources:
  - https://chrislemke.github.io/website_designs/examples/Blueprint_Technical.html ("Clip-path animation traces the border path ... mimicking a plotter pen")
  - https://www.builder.io/blog/webgl-scroll-animation (preload, and avoid pop-in on the first frame)

**6. Manual steps in teardown grammar. (~25-35 min)**
- Step titles take the form "Step N · Remove X", with a counter such as "3 of 12".
- Each step gets a tool chip (the named tool) and one short caption, plus one consistent camera per step.
- Sources:
  - https://www.ifixit.com/Teardown/iPhone+16+Teardown/181220 ("Remove mirror damper")
  - https://www.ifixit.com/Guide/How+to+create+a+Teardown/12 (tools named explicitly)

**7. A salvage score card, built only from real pipeline fields. (~20-30 min, conditional)**
- A 0-10 score with three visible lines: parts kept, hazards, tools needed.
- Build it only if the pipeline output already carries these numbers. `score` and `salvage` appear in `web/src/ideas/group.ts`, `web/src/api/types.ts` and the demo fixtures, so check first. An invented number costs more credibility than it earns.
- Source: https://www.ifixit.com/News/75533/how-ifixit-scores-repairability ("Without a free public service manual ... the maximum achievable iFixit score ... is 9.0/10.")

**8. Optional, only if time remains: bind the same damped explode value to scroll over a short page. (~20 min)**
- It must never be the only control, because trackpad inertia makes hijacked scroll feel broken.
- Source: https://www.builder.io/blog/webgl-scroll-animation ("ease[s] the rotation toward a target derived from progress")

### Skip, and why
- **Apple-style image-sequence scroll.** It means rendering many frames, preloading megabytes and a fixed camera that cannot be orbited. That conflicts with an interactive manual and does not fit in 2 hours. (https://setproduct.com/blog/how-to-3d-animate-scroll)
- **Scrubbing a video of the Blender film.** Seeking depends on keyframes ("seeking can be imperfect if keyframes are sparse") and Safari can lag. Keep it only as a last-resort hero fallback. (https://ddingpy.github.io/mynote/posts/building-an-apple-style-scroll-experience-like-the-macbook-neo-page)
- **Theatre.js, drei ScrollControls and other new dependencies.** A damped float on top of the existing `explodeOffset` does the same job.
- **Using the 21st.dev EZPZ component as a drop-in.** It targets other models, so treat it as a pattern only.
- **Marching-ants borders and glow pulses.** They add noise next to the 3D canvas. At most, use one idle marching-ants outline.
- **Lighting work.** The Viewer already bakes a studio environment map, so the platter's reflections are a tuning job, not new work.

## C. Judges and the first five seconds

**Bottom line.** Judges may score from the video, the images and the text alone, so the first screen matters mostly as the opening frame of the video and as a gallery image. It has to look finished on its first painted frame. That means one focal object (the detailed hard drive), one plain sentence saying what the app does, and one specific button into the HDD-to-clock demo. The premium feel should come from lighting, materials and type, not from an unusual layout. The empty dashed outline is the weakest element on the current StartScreen: it shows no payoff and adds visual complexity.

### Ranked recommendations (value per hour of work)

**1. Rewrite the first-screen copy: one plain sentence, a specific CTA, a quiet secondary link (15-20 min).**
- Headline in the iFixit/Restart register, which is defiant and hopeful rather than guilt-driven. Candidates: "Broken is where it starts." or "Film a dead gadget. Get a 3D teardown and what to build from it."
- Subhead names the concrete example: the hard drive whose platter becomes a wall clock.
- Primary CTA: "See the hard drive become a clock" (opens the demo manual). Secondary, as a text link: "Film your own gadget". Avoid "Start", "Get started" and "Learn more".
- Why: judges reward a plain opening statement of "a tool that does X for Y"; a judge must be able to "summarize your app in one sentence"; NN/g asks for a descriptive tagline and CTAs with "high information scent".
- Sources: https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l , https://learn.microsoft.com/en-us/archive/blogs/matt-harrington/tips-for-winning-hackathons , https://www.nngroup.com/articles/homepage-design-principles/ , https://www.ifixit.com/ , https://therestartproject.org/

**2. Replace the dashed outline with the real detailed drive as a single hero object, complete on frame one (45-75 min).**
- Load `drive_detailed.glb` (0.86 MB together with the kit, 120 fps measured on M3 Pro) in the StartScreen canvas: slow auto-rotate, optional drag, soft studio key light plus a rim light, platter catching light.
- Make frame one complete. Show a pre-rendered poster of the same model (a still from the Blender film) and crossfade to live WebGL once the GLB loads. The poster also covers a WebGL failure. The live scene must stay the real three.js model, because judges distrust "JPEGs pretending to be an app"; the poster only covers the load gap.
- Why: aesthetic judgments form in about 50 ms ("impressions were made in the first 50 milliseconds of viewing"), and a blank canvas or a spinner is what gets judged. Rules: Design is "a complete, coherent product experience, not just a technical proof of concept".
- Sources: https://www.nature.com/news/2006/060109/full/news060109-13.html , https://research.google/blog/users-love-simple-and-familiar-designs-why-websites-need-to-make-a-great-first-impression/ , https://kiroween.devpost.com/rules , https://learn.microsoft.com/en-us/archive/blogs/matt-harrington/tips-for-winning-hackathons
- Guard: change only StartScreen. Do not swap the meshes in the Manual's part-highlighting path in the same push; the vD_/vA_ name mapping is a separate risk (lane C1).

**3. Treat the under-3-minute video and 3-5 gallery stills as the main Design and Presentation deliverable (about 30 min, after items 1-2).**
- Judges "may choose to judge based solely on the text description, images, and video" and are "not required to watch beyond three minutes".
- Script one clean pass: hero → film the drive → identify → parts → hazards → builds → 3D manual → the clock. State the problem, the audience and why it matters at the start.
- Stills: the hero, the exploded drive, the finished clock.
- Sources: https://kiroween.devpost.com/rules , https://kiroween.devpost.com/

**4. Cut visual complexity and keep a conventional layout skeleton; keep the blueprint identity only as texture (15-30 min, done together with item 2).**
- Top to bottom: wordmark, headline, subhead, CTA plus text link, with the drive large on the right or centred, all inside a 1440x800 laptop viewport.
- Remove the two equal-weight buttons. The balloons 1-5 split the lanes (C3 says remove, C2 says attach to the model, C5 says keep). Resolution: hide them on the first frame and show them as small hotspots on the drive after the first hover or drag, or when the CTA is hovered. That keeps the drafting identity without adding first-frame clutter.
- A faint grid or hairline is enough to carry the drafting-sheet look.
- Why: users prefer designs that are "both simple (low complexity) and familiar (high prototypicality)"; attention shows "a dramatic drop-off" at the fold.
- Sources: https://research.google/blog/users-love-simple-and-familiar-designs-why-websites-need-to-make-a-great-first-impression/ , https://www.nngroup.com/articles/page-fold-manifesto/

**5. One visual system across Start → Pipeline → Manual (20-30 min, CSS tokens only).**
- At most two typefaces, one accent colour, one easing curve, shared spacing, defined in `style.css` variables and reused.
- Design is scored on a "coherent product experience", so a hero that looks unlike the Manual loses the very point it earned.
- Sources: https://kiroween.devpost.com/rules , https://research.google/blog/users-love-simple-and-familiar-designs-why-websites-need-to-make-a-great-first-impression/

**6. Palette and tone: let the real hardware materials carry the sustainability message, with no eco clichés (10-15 min inside item 5; lower confidence).**
- Use a graphite or near-black ground, off-white text and one cool accent for the CTA and hotspots, plus the drive's own aluminium, mirror platter and copper.
- No leaves, globes, recycling arrows or landfill guilt on screen one.
- The agency behind an Awwwards-listed sustainability site says "curved, eco-materials are used to subtly nod to the technology", and its brief is "Stand for something. Make a point. Be different."
- The specific cyan comes from a single hex on one Awwwards page, so it is a design hypothesis, not evidence. Check contrast of thin labels on the dark ground.
- Sources: https://yourcreative.com.au/projects/sustainable-metal-cloud , https://www.awwwards.com/sites/sustainable-metal-cloud , https://www.awwwards.com/sites/sustainable-horizons

**7. Keep advocacy and the stack off the hero: one factual impact line below the fold or in the footer (5 min).**
- Potential Impact and the Kiro implementation are scored as separate criteria, so they belong in the Devpost text and the footer.
- Judges notice teams that spend time on "stack decisions that could have gone to showing the product". Repair.org's protest register ("We Need Right To Repair") is the tone to avoid on the hero.
- Sources: https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l , https://www.repair.org/ , https://kiroween.devpost.com/rules

**8. Freeze visual changes with a margin for recording and upload (0 min, a decision).**
- "No extensions will be granted. Late Submissions will not be accepted."
- Suggested freeze: about 12:45 PT, leaving roughly 75 min to record, upload to YouTube and fill the form. This time is our judgement, not a rule.
- Source: https://kiroween.devpost.com/rules

### What to skip, and why
- **Scroll-driven part separation or scroll choreography in the hero** (Omega-style). It takes too long for the time left, risks bugs, and "Elaborate UI does not add on top of it" (dev.to).
- **A proof strip saying "32k-triangle model"** on screen one. That is stack talk; put it in the Devpost text.
- **Waste statistics or Halloween/skull tropes on the hero.** No lane source supports them, and the hopeful-agency pattern (iFixit, Restart, Fairphone) does not use them.
- **Mobile-first layout work.** Judges see a laptop-recorded video; only keep mobile from breaking.

### Evidence caveats
- WebFetch returned 403 on the Kiroween pages, so lane C1 read them with curl; the quotes come from that HTML.
- The C4 quotes came from model-summarised page text and may not be verbatim; hero imagery was not seen.
- The Microsoft tips date from 2014.
- The 50 ms result measures visual-appeal ratings, not comprehension.
- The Awwwards pages carry no jury text.

## D. Realistic real-time look in three.js

**What the checkout already has.** I read `web/src/viewer/Viewer.tsx` on feat/design-pass and the two detailed GLBs. Several lane suggestions are already in place:
- The studio environment is built in code (`studio.ts`) and baked once with `PMREMGenerator` in `addStudio`, so nothing is fetched from a CDN.
- `ContactShadows` sits under the part: blur 3.2, opacity 0.72, resolution 512.
- Lighting is one ambient light plus three directional lights. The canvas uses `PerformanceMonitor` and `frameloop="demand"`.
- Tone mapping is the R3F default, which is ACES, with `toneMappingExposure = 0.92`.
- `StartScreen.tsx` has no Canvas yet.
- No postprocessing package is installed. The pins are three 0.187.0, drei 10.7.9 and fiber 9.8.2.

**What the detailed GLBs carry.** I parsed the glTF JSON of both files:
- **drive_detailed.glb:** 13 materials, Blender's Principled values already exported (for example `vD_platter_mirror` has roughness 0.04 and metalness at the default 1). 0 textures. Of 22 primitives, 1 has TEXCOORD_0 and none has TEXCOORD_1 or TANGENT.
- **kit_detailed.glb:** 0 UVs at all.

So the "Blender look" values are already in the files. Anisotropy and baked AO have no UVs or tangents to work with.

### Ranked by value per hour

**1. A/B the tone mapping: AgX first, Neutral as fallback, against today's ACES (5 to 15 min).**
- **Change:** `<Canvas gl={{ toneMapping: THREE.AgXToneMapping }}>`, then retune `EXPOSURE` (0.92 today, the lane suggests about 1.1 to 1.3 for AgX).
- **Why:** a three.js maintainer says the three.js and Blender AgX "implementations are very close". Our reference is the Blender film, and without this change we render ACES.
- **If AgX looks flat or muted:** strengthen the key directional light or switch to `THREE.NeutralToneMapping`. Do not add tone-mapping code.
- **Check:** the backdrop blue still matches the page `--bg`.
- **Scope:** one setting for the start screen and the manual.
- Sources:
  - https://r3f.docs.pmnd.rs/api/canvas
  - https://discourse.threejs.org/t/is-agx-tonemapping-implemented-correctly/60609
  - https://discourse.threejs.org/t/tone-mapping-overview/75204
  - https://github.com/KhronosGroup/ToneMapping/tree/main/PBR_Neutral

**2. Put the hero on the start screen with the existing studio rig, not a new one (20 to 30 min).**
- **What to reuse:** `addStudio`, `Backdrop`, `BenchShadow` and the three directional lights, for the drive_detailed hero. This keeps one look across screens.
- **Why the studio environment matters:** metal is black without an environment map, and the docs say to "always specify an environment map".
- **Never** ship drei `preset=` or `Stage` with its default `environment="city"`. Both fetch HDRIs from a CDN, which the docs say "may fail" in production.
- **If the brushed lid needs a long edge highlight:** add one tall strip `Lightformer` inside a static `<Environment resolution={256}>`. Do not animate it, because that re-bakes the environment map.
- **Shadows:** for a static or turning hero, `ContactShadows frames={1}` bakes the shadow once. Keep the default frame count in the manual, where parts explode apart.
- Sources:
  - https://threejs.org/docs/pages/MeshStandardMaterial.html
  - https://drei.docs.pmnd.rs/staging/environment
  - https://drei.docs.pmnd.rs/staging/lightformer
  - https://drei.docs.pmnd.rs/staging/contact-shadows
  - https://drei.docs.pmnd.rs/staging/stage

**3. Material overrides: only by eye, only where the render is wrong (10 to 15 min).**
- Blender's roughness and metalness are already in the GLB, so a blanket swap table would undo the film's values.
- If one part reads plastic-dull after step 1, tweak only that material's `roughness` first and `envMapIntensity` second. Roughness runs from "0.0 means a smooth mirror reflection" to fully diffuse.
- Clearcoat (`clearcoat ~0.6`, `clearcoatRoughness ~0.15`) is the one physical-material addition that needs no UVs. Use it on the board or flex only if it looks flat; the numbers are the lane's starting points, not from the docs.
- Sources:
  - https://threejs.org/docs/pages/MeshStandardMaterial.html
  - https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/webgl_materials_physical_clearcoat.html

**4. Optional, only if time is left after the layout: N8AO screen-space AO (20 to 40 min, needs a new install).**
- **Needs the owner's yes first:** it adds `n8ao`, `postprocessing` and `@react-three/postprocessing` as new dependencies, and the project rules require a yes before any install.
- **Setup:** set `antialias: false` and add SMAA, because the README says "Hardware antialiasing doesn't work with AO".
- **Settings:** `halfRes`; one quality preset chosen at mount and never changed at runtime; `screenSpaceRadius` of about 24 px, so tuning does not depend on model units; intensity 2 to 3.
- **Make it removable:** add a kill-switch constant.
- **Unverified:** the R3F wiring (the react-postprocessing N8AO page returned 404), and its cost alongside `frameloop="demand"` and the existing `PerformanceMonitor`. The 120 fps figure was measured without AO.
- **Not supported:** WebGPU.
- Source: https://github.com/N8python/n8ao

### Skip, and why
- **Anisotropic brushed aluminium:** needs tangents or UVs, and the GLBs have neither. Source: https://threejs.org/docs/pages/MeshPhysicalMaterial.html
- **Baking AO in Blender:** `aoMap` "Requires a second set of UVs". The meshes have none, so this means unwrapping, 60 to 90 minutes, and possibly breaking the vD_/vA_ node mapping. Baked shadows also go wrong when parts explode apart. Sources: https://threejs.org/docs/pages/MeshStandardMaterial.html, https://discourse.threejs.org/t/help-with-aomap-of-gltf-glb-model/14265, https://discourse.threejs.org/t/ambient-oclusion-vs-lightmaps/31333
- **Lightmaps:** glTF has no slot for them, and they need HDR or EXR textures.
- **AccumulativeShadows:** needs shadow maps and about 100 frames to settle, so it flickers in on load. The existing ContactShadows is enough.
- **Plain SSAO:** noisier, with more settings to tune than N8AO.
- **Stage and environment presets:** they fetch from a CDN, and Stage's `adjustCamera` would fight the manual's own camera framing.
- **RoomEnvironment:** offline and fine, but the custom studio already covers it.

## E. Scroll and explode animation in React

Checked locally (read-only) in `~/Developer/e-waste-design/web`:
- `@react-three/drei` 10.7.9 is installed and ships `node_modules/@react-three/drei/web/ScrollControls.js`, so a scroll scrub needs no new dependency.
- `gsap` and `@gsap/react` are not installed.
- `StartScreen.tsx` has no `<Canvas>` yet, so the hero canvas is new work.
- `style.css` sets `body { overflow-x: hidden }`. `.manual` is `position: fixed; overflow: hidden`.

The recommendations are ordered by value per hour, for about 2 hours of build time.

### 1. One `ExplodedDevice` driven by a single 0..1 progress value, autoplayed once on load (about 45 min, highest value)
- Load `drive_detailed.glb`. For each top-level part (`vD_*`), record its rest position and its world bounding-box centre.
- Offset each part along the Z axis (the HDD is a vertical stack), in proportion to its distance from the centre, plus a small radial term for the PCB and screws. A pure radial explode looks wrong on a flat stack.
- Keep a small authored JSON of per-part offsets (cover, magnet, platter, spindle, PCB) that overrides the computed ones. That lets the hero pose be tuned in minutes.
- Stagger the parts: outer parts leave first, each delayed about 60-90 ms, over 1.4-1.8 s in total. Use `easeInOutCubic` or `THREE.MathUtils.damp` inside `useFrame`. No tween library.
- Autoplay: show the assembled drive, pause 0.4 s, explode, then hold still. This guarantees the first view looks finished even if a judge never scrolls. The same progress ref can later be fed by scroll (item 4).
- Compute offsets in world space and convert them to each parent's local space. Nested nodes or off-centre origins will otherwise move the wrong way.
- Sources: https://discourse.threejs.org/t/how-can-i-split-a-glb-model-into-all-parts-in-react-three-fiber/32084 ("slide along the calculated direction from 000 towards the parts origin"); https://discourse.threejs.org/t/model-explosion-effect/13446 (authored exploded poses from Blender); https://superhivemarket.com/products/explodeview/docs ("keep the animation short (1–2 seconds) and use Stagger for a polished reveal.").

### 2. Motion safety: reduced motion, a still frame after the intro, and real DOM controls (about 20-30 min, cheap and protects the Design score)
- Keep the intro under 5 s and then hold still. No endless auto-rotate. If any idle loop stays, add a visible Pause/Play button. Source: https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html ("starts automatically, (2) lasts more than five seconds").
- Add a `useReducedMotion()` hook (matchMedia plus a change listener). When it is on, render the final exploded pose directly: no scrub, no camera dolly. Source: https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion ("scaling or panning large objects can be vestibular motion triggers").
- Keep Start and Skip as real DOM buttons above the canvas, and make balloons 1-5 focusable buttons. Give the canvas an `aria-label`. Source: https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html.
- Use `frameloop="demand"` once the scene is still, and call `invalidate()` while animating and after the GLB loads. A missing `invalidate()` gives a blank or stale canvas, so check the first paint. Source: https://r3f.docs.pmnd.rs/advanced/scaling-performance.

### 3. Labels that move with the parts (about 15-20 min)
- Parent each numbered balloon's drei `<Html>` anchor to its part group, so it follows the explode. Fade the labels in only after progress > 0.9, to avoid clutter during the motion. Source: https://discourse.threejs.org/t/how-can-i-add-annotations-to-different-mesh-parts-or-textures-and-shift-the-camera-focus-to-them-when-clicked/82114.
- Do not use `distanceFactor` if the camera moves: it freezes the label size during transitions. Use plain fixed-size `Html` for crisp text. Source: https://discourse.threejs.org/t/r3f-react-three-drei-html-distancefactor-scaling-breaks-during-camera-transitions/90429.

### 4. Optional scroll scrub with drei `ScrollControls` (about 30-45 min, do it only after 1-3 ship)
- Wrap only the full-viewport intro canvas in `<ScrollControls pages={3..4} damping={0.25}>`. Read `useScroll().offset` in the same `useFrame` and write it into the progress ref from item 1. Use `range()` per stage (lid off, platter out, platter becomes the clock face).
- Keep the stages in one data table so they are easy to retune.
- Sources: https://drei.docs.pmnd.rs/controls/scroll-controls ("create an HTML scroll container in front of the canvas"; `range(start, length, margin?)`); https://github.com/pmndrs/drei/blob/master/src/web/ScrollControls.tsx.
- Guards:
  - Keep the router-aware buttons outside ScrollControls. `<Scroll html>` is a separate React root (`ReactDOM.createRoot(state.fixed)`), so context does not flow into it.
  - Never mount ScrollControls on ManualScreen or near react-modal-sheet: there must be only one scroll container.
  - Unmount the intro canvas when the route changes, so only one WebGL context exists.
  - Add a "Scroll" cue that hides once offset > 0.02.
  - Leave `pages` and `damping` constant, since changing them rebuilds the DOM.
  - This is a scroll-driven hero, so the safari-gate skill applies.
- If ScrollControls fights the layout, the fallback is a passive scroll listener that writes `clamp((scrollY - trackTop)/(trackHeight - innerHeight))` into the same ref, over a 300vh track with a `position: sticky; top: 0` stage. Source: https://developer.mozilla.org/en-US/docs/Web/CSS/position ("You must specify a threshold with at least one of `top`...").

### What to skip and why
- **GSAP + ScrollTrigger.** It is not installed, which means a new dependency and an install step. The lane found no verified end-to-end R3F pinned-canvas example. It also needs a `ScrollTrigger.refresh()` after the GLB loads and `invalidate()` handling. drei already does the same job. The license is not the blocker: GSAP is free (https://gsap.com/community/standard-license/). The blockers are time and risk.
- **CSS `animation-timeline` for the 3D.** CSS keyframes cannot drive three.js transforms, and mixing a CSS timeline with JS progress for the same motion desyncs. At most use it for the 2D drawing layers, and only if time remains, gated by `@supports` and with `animation-timeline` placed after the `animation` shorthand (https://webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/).
- **`infinite` scroll, parallax drift, easing overshoot, keyboard camera orbit, per-step text alternatives.** These are low value per hour today.
- **Real-iPhone momentum and address-bar tuning.** Judges open the site on laptops, so this is lower priority than laptop Safari plus Chrome.

## F. Performance and loading of a 3D first screen

**What I checked locally (read-only), Dec 4:**
- **The detailed models are small and need no compression.** `drive_detailed.glb` is 486 KB with 11 meshes. `kit_detailed.glb` is 365 KB with 18 meshes. Neither has textures (`images: 0`), and neither uses Draco or meshopt. The only extension is `KHR_materials_specular`. That makes about 30 meshes and 25 materials, so draw calls are far below any budget.
- **The current first screen loads no 3D code.** `web/src/screens/StartScreen.tsx` imports nothing from three.js. `web/src/App.tsx` already loads `ManualScreen` lazily with `React.lazy`, so three.js, R3F and drei sit in a separate chunk today.
- **The manual viewer already has most of the speed settings.** `web/src/viewer/Viewer.tsx` already sets `frameloop="demand"`. Its `dpr` comes from a quality ladder that drei `PerformanceMonitor` steps up and down (`web/src/viewer/quality.ts`).
- **The viewer is missing two things.** There is no WebGL context-loss handler and no poster image. `web/index.html` has no preload links.

So the plan is: keep what works, add a poster first, and reuse the viewer's settings for the hero. Don't spend time on asset compression.

### Ranked recommendations (value per hour)

**1. Show a poster image first; 3D loads later on top of it (~20 min, highest value).**
- Export one still image (WebP, about 100-200 KB) of the detailed drive from Blender or from a canvas screenshot. Use the exact camera and lighting the hero scene will open with.
- Put it in `StartScreen.tsx` as a plain `<img fetchpriority="high">`, inside the eagerly loaded code, never inside the lazy chunk.
- Add `<link rel="preload" as="image">` for it in `web/index.html`.
- Give the poster and the canvas wrapper one box with a fixed size (CSS `aspect-ratio`), with the canvas laid absolutely over the poster. Loading the canvas then shifts no layout (zero CLS).
- Keep the headline and buttons as real text that appears instantly. Do not fade them in, because one of them may be the largest element Lighthouse measures (LCP).
- This also covers the failure cases: if WebGL fails, or the visitor prefers reduced motion, the poster still looks premium.
- Sources:
  - https://web.dev/articles/optimize-lcp ("Never lazy-load your LCP image", and `fetchpriority="high"` on the likely LCP `<img>`)
  - https://web.dev/articles/lcp (the elements that can count as LCP are images, video, background images and text blocks; canvas is not on the list)
  - https://web.dev/articles/optimize-cls ("reserve the required space with CSS `aspect-ratio`")

**2. Load the hero scene lazily after first paint; preload the model; cross-fade in (~25-35 min).**
- Put the hero in `HeroScene.tsx` and load it with `React.lazy(() => import(...))`. Start the import from `requestIdleCallback` (with a `setTimeout` fallback), and also when the pointer enters or focuses the main button.
- Vite already splits a dynamic import into its own chunk and preloads that chunk's dependencies, so no build config is needed.
- Call `useGLTF.preload('/…/drive_detailed.glb')` at the top level of that module, so the 0.85 MB model downloads while the JS chunk downloads.
- Reuse the same three.js/R3F/drei chunk the manual viewer uses. By the time the judge opens the manual, it is already cached.
- Fade the canvas in only after its first frame has been drawn (`onCreated` plus one frame), then fade the poster out. The canvas must never cover the poster while it is still blank.
- Sources:
  - https://vite.dev/guide/features#dynamic-import ("Vite automatically rewrites code-split dynamic import calls with a preload step")
  - https://drei.docs.pmnd.rs/loaders/gltf-use-gltf (`useGLTF.preload`)
  - https://www.hontran.dev/blog/core-web-vitals-for-animation-heavy-sites (a hero canvas can be dynamically imported "so its bundle never blocks first paint")

**3. Use the viewer's Canvas settings on the hero (~10-15 min).**
- Use `frameloop="demand"`, and call `invalidate()` on pointer moves and drags. For a slow turntable, switch to `always` only while it is visible and spinning.
- Cap `dpr` at `[1, 1.5]`: on a retina laptop the cost is pixels, not the ~32k triangles.
- Reuse the existing `PerformanceMonitor` and `nextQuality` ladder instead of writing a new one.
- Pause the hero when the tab is hidden (`visibilitychange`) or when the user leaves the start screen. R3F does not document an off-screen pause, so this must be written by hand.
- If you use demand mode, remember to call `invalidate()` after the model loads. Otherwise the hero freezes on an empty frame.
- Sources:
  - https://r3f.docs.pmnd.rs/advanced/scaling-performance (on-demand rendering via the `frameloop` prop; `invalidate()` "merely requests a new frame"; the 1.5 / 1 / 2 dpr example)
  - https://r3f.docs.pmnd.rs/api/canvas (frameloop is `always`, `demand` or `never`; `dpr` defaults to `[1, 2]`)
  - https://drei.docs.pmnd.rs/performances/performance-monitor (collects average fps over time)

**4. Fall back to the poster when WebGL loses its context (~10-15 min).**
- In `onCreated`, listen for `webglcontextlost` on `gl.domElement`. Call `preventDefault()` and show the poster again.
- On `webglcontextrestored`, remount the scene by changing a React `key`. Keep camera and step state outside the Canvas so a remount does not lose them.
- Add the same handler to `Viewer.tsx`, which has none today.
- Safari typically loses the context when memory runs out or the tab goes to the background. If that happens to a judge, this turns a black box into the poster.
- Sources:
  - https://discourse.threejs.org/t/context-lost-when-backgrounding-safari-on-ios-17-developer-beta-8/55772 ("add a listener to the webglcontextrestored event and recreate all WebGL entities")
  - https://bugs.webkit.org/show_bug.cgi?id=289601 (context loss tied to running out of memory)

**5. Use only one live Canvas at a time, and keep GPU extras small (~5 min, mostly a rule to follow).**
- Unmount the hero Canvas before the manual viewer mounts, or keep the hero to the start screen only.
- Use one small environment map, no shadow maps larger than 1024, and no post-processing on the hero.
- Turn `antialias: false` on only if Safari or iPad shows context loss in a test. The evidence for that fix is one forum report, so do not apply it blindly on desktop.
- Source: https://discourse.threejs.org/t/texture-is-causing-loss-of-context-in-ipados-ios-17-5-1-when-using-react-three-fiber/68643 (disabling antialiasing "makes iPads work again with no memory issues"; anecdotal)

**6. Measure once, then stop (~10 min).**
- Run Lighthouse with the desktop preset on `vite preview` of the production build.
- Confirm that LCP is the poster or the headline and is at or under 2.5 s, and that CLS is 0.
- Check the `vite build` output to confirm the entry chunk contains no three.js.
- Don't chase a score of 100.
- Sources:
  - https://web.dev/articles/lcp ("A good LCP value is 2.5 seconds or less")
  - https://www.utsubo.com/blog/threejs-best-practices-100-tips (rule of thumb: under ~100 draw calls; ours are about 30)

### Skip, and why
- **Draco:** it needs a decoder download (from a CDN by default) and decoding in workers. It would save a few hundred KB on a model that is already 0.85 MB. Source: https://threejs.org/docs/pages/DRACOLoader.html (smaller geometry "at the cost of additional decoding time").
- **KTX2 / Basis textures:** both GLBs have zero images (`gltf-transform`-style inspect done locally), so there is nothing to compress. Source: https://threejs.org/docs/pages/KTX2Loader.html.
- **meshopt via `gltf-transform optimize`:** this is the cheap option if anything is compressed, but skip it today. The gain is small, and `optimize` can join or flatten meshes and rename nodes. That would break the `vD_`/`vA_` node mapping onto `model.glb`, and quantizing could show faceting on the platter. Revisit after submission. Source: https://gltf-transform.dev/cli.
- **Decimating the meshes:** 120 fps was already measured on an M3 Pro, and the draw-call and vertex counts are well under budget.
- **AdaptiveDpr with OrbitControls `regress`:** it only helps if the controls actually call `regress()`. The existing `PerformanceMonitor` ladder already covers lowering quality on slow machines. Source: https://drei.docs.pmnd.rs/performances/adaptive-dpr.
- **Off-screen canvas workers, custom loaders, a rollup visualizer pass:** they don't pay off with about 2 hours left.

## G. Labels and callouts over 3D

What the repo already has (checked in ~/Developer/e-waste-design/web, read-only):
- `src/viewer/Viewer.tsx` already imports drei `CameraControls` (line 473, `makeDefault`) and `Outlines`. It portals `<Outlines thickness={4} color={ACCENT} />` onto every mesh of the current step's target part (line 376).
- There is no `EffectComposer` and no `<Html>` anywhere in `src/`.
- Versions: drei 10.7.9, fiber 9.8.2, three 0.187.0. No zustand.
- Fonts are system stacks only: `--font-mono: ui-monospace, ...` and `--font-body: system-ui, ...` in `src/style.css`.

Because of this, two items below cost less than the lanes estimated. Camera moves can use the existing `CameraControls`. Hover outlines can reuse the existing `Outlines` portal pattern.

### Ranked by value per hour of work

**1. Pin balloons 1-5 to real parts with drei `<Html>`: plain mode, ref-array occlusion, CSS fade (about 25-30 min)**
- Put each balloon (a circle with a number and a hairline) inside `<Html center>` as a child of the part's node in drive_detailed.glb. Map node names by stripping the `vD_`/`vA_` prefix. This replaces the empty dashed outline in `StartScreen.tsx` with the real detailed drive.
- Default (non-transform) mode moves the DOM node with direct style writes each frame, not React re-renders, so 5-8 labels are cheap. This comes from reading the source; nobody profiled it.
- Pass `occlude={[bodyRef, coverRef]}`, not `occlude`/`true`. Whole-scene occlusion raycasts all ~32k triangles once per label per frame (`raycaster.intersectObjects(occlude, true)`).
- In `onOcclude`, toggle an opacity class with a ~150 ms transition instead of the hard display toggle.
- Set `zIndexRange={[20, 0]}` so balloons stay under react-modal-sheet and the header. The default range is huge.
- Leave `distanceFactor` undefined so labels keep a constant, readable size. Do not use `transform`/`sprite`: the docs warn the text "may appear blurry". Do not use `occlude="blending"`: it sets `pointerEvents = 'none'` and the canvas covers the HTML, which breaks clickable balloons.
- Place anchors slightly off the surface and away from silhouettes, because occlusion tests a single point and flickers at edges.
- Sources: https://raw.githubusercontent.com/pmndrs/drei/master/src/web/Html.tsx, https://drei.docs.pmnd.rs/misc/html, https://modelviewer.dev/examples/annotations/ (DOM text "is easier to read and more accessible"), https://discourse.threejs.org/t/hide-labels-that-go-behind-a-gltf/34365

**2. Label typography: small mono tags in the drawing-sheet style (about 15-20 min)**
- Format tags as `01 PLATTER`, `02 SPINDLE`, ... in a mono face at 11px (never smaller for text judges must read), weight 400, line-height 1.2.
- Use 2px-radius boxes with about 8px padding and `font-feature-settings: "tnum"`.
- Keep one accent colour.
- Optionally load Fragment Mono 400 and Manrope 600 in one Google Fonts link with `display=swap`. Keep the existing `--font-mono`/`--font-body` system stacks as fallbacks so a network failure on the judges' machine degrades cleanly.
- Use tight tracking (-0.04em) only on large headline text.
- Evidence: Midlife Engineering (Awwwards SOTD, Jan 18 2026) ships Fragment Mono labels at 11/10/8px next to a Manrope 600 headline, read from its live CSS.
- Sources: https://midlife.engineering, https://www.awwwards.com/sites/midlife-engineering

**3. Two-way hover link between balloon and part (about 25-35 min)**
- Keep one `hoveredPartId` and one `focusedPartId` in React context. Zustand is not installed, so context avoids an install.
- On each logical part group: `onPointerOver` sets the id and calls `e.stopPropagation()`; `onPointerOut` clears it; `useCursor(hovered)`.
- Hovering a balloon sets the same id, so the part and its balloon light up together.
- R3F objects are "transparent to pointer events by default", so without `stopPropagation` the cover and the platter behind it both highlight and the highlight flickers.
- For the highlight, reuse the existing `createPortal(<Outlines .../>, mesh)` pattern from Viewer.tsx, with `screenspace` and a thinner line for hover than for focus. Mount it only while hovered, so idle cost is zero.
- Raycast against the logical part, not every sub-mesh. If pointermove stutters on 32k triangles, raycast a few proxy meshes.
- Check Outlines on the thin platter edge and the PCB, where inverted-hull outlines can gap.
- Sources: https://r3f.docs.pmnd.rs/api/events, https://drei.docs.pmnd.rs/misc/use-cursor, https://drei.docs.pmnd.rs/abstractions/outlines

**4. Sketchfab-style guided hotspots: saved camera pose per balloon, prev/next, J/K, idle auto-tour (about 45-60 min)**
- Each hotspot is `{ node, cameraPosition, cameraTarget, title (short), body (1-2 lines) }`, matching how Sketchfab bundles a marker, a camera pose and text ("Each annotation saves its own camera position and target").
- Click a balloon, or press J/K or the arrow keys, and the camera moves with the existing `CameraControls.setLookAt(..., true)`. CameraControls handles the transition itself, so the lane's "tween fights OrbitControls" risk does not apply. That last point is a repo observation, not a lane source.
- Two-phase state, as in the Sketchfab API: the balloon highlights on select, and the text card fades in on arrival ("annotationFocus: fires when the camera reaches the selected annotation"). With CameraControls, the transition's `await` or the `rest` event marks arrival.
- Start a slow one-pass auto-tour after about 2 s of idle so judges who never click still get the reveal. Stop it on any pointer or key input.
- For `prefers-reduced-motion` and a `?step=N` deep link, jump without animation.
- If hand-tuned poses look off, frame each target node's bounding box automatically (CameraControls `fitToBox`).
- Reuse the same pose data for ManualScreen steps, which helps the "coherent product experience" judging criterion.
- Sources: https://help.sketchfab.com/en/articles/16152328, https://sketchfab.com/developers/viewer/functions

**5. Facing-away dim (about 10-15 min, optional polish)**
- Store a normal per anchor. When `dot(normal, toCamera) < 0`, dim the balloon to about 0.25 instead of hiding it, as model-viewer's `--min-hotspot-opacity` does, so numbers stay findable while the model rotates.
- If the first screen only auto-rotates about ±25°, this rarely triggers, so it ranks last.
- Source: https://modelviewer.dev/examples/annotations/

### Skip, and why
- **`occlude="blending"`**: it kills pointer events on balloons, which need to be clickable (https://raw.githubusercontent.com/pmndrs/drei/master/src/web/Html.tsx).
- **`transform`/`sprite` Html mode**: blurry text, plus a matrix3d recompute every frame. Blur on the first screen reads as cheap (https://drei.docs.pmnd.rs/misc/html).
- **react-postprocessing `Outline`**: the app has no EffectComposer. Adding one needs `autoClear={false}`, adds a full-screen pass and risks Safari problems. drei `Outlines` is already in use (https://react-postprocessing.docs.pmnd.rs/effects/outline).
- **drei `Select`**: built for click or box selection, not hover. Context state is simpler (https://drei.docs.pmnd.rs/misc/select).
- **SVG leader lines with balloons parked on a ring around the model**: 45-75 min, and no source shows a working layout recipe. Only do it if items 1-4 are finished early.
- **three-mesh-bvh**: an install, and premature. Measure first and use proxy meshes if needed.

## H. Detailed geometry and the finished build

Checked in the repo (read-only, branch feat/design-pass): `web/src/viewer/Viewer.tsx` already imports drei `ContactShadows`, `CameraControls`, `PerformanceMonitor` and `useGLTF`. It already runs `frameloop="demand"` with `dpr={quality.ratio}`, builds its environment locally through `PMREMGenerator` from a `DataTexture`, and sets tone-mapping exposure. `web/src/viewer/finish.ts` sets `envMapIntensity` for each part. So the hero should **reuse the viewer's own environment, finish and shadow code**. Do not pull in a new drei `Stage environment="city"`, because that path adds a remote HDR fetch and a second lighting setup. `work/look/realtime/PLAN.md` confirms 32,446 triangles and 0.86 MB, with the measured fps sitting at the 120 Hz cap.

Ranked by value per hour of work:

### 1. Show the finished clock live on StartScreen (about 45-60 min). This is the highest-value item.
- Replace the empty dashed outline with a transparent `<Canvas>` that shows `drive_detailed.glb` and `kit_detailed.glb` as the finished clock. The engineering-drawing sheet and balloons 1-5 stay as the page behind it, so the blueprint and the rendered object sit together. Live R3F is a normal pattern for award-style heroes, and it is fully interactive, unlike video.
- Light it with the viewer's existing PMREM environment and `finish.ts` materials. drei Stage (`preset="soft"`) is acceptable only if it runs with no remote environment.
- Grounding comes from `ContactShadows`, which the viewer already uses. If the object rotates, the shadow has to keep re-rendering. If the camera moves instead (CameraControls or OrbitControls auto-rotate around a static model), the cheap `frames={1}` baked shadow stays correct.
- Motion: a slow idle yaw of about 0.1-0.2 rad/s, or a gentle swing that keeps the platter face toward the camera, plus drag with a damping factor of about 0.94. Stop the idle motion under `prefers-reduced-motion`.
- Call `useGLTF.preload` for both files so they load while the headline paints.
- Sources: https://drei.docs.pmnd.rs/staging/stage , https://drei.docs.pmnd.rs/staging/contact-shadows , https://masterallarts.pages.dev/learn/threejs-from-zero/s11-04-watch-industry-stack/ , https://www.utsubo.com/blog/photorealistic-3d-web-product-visualization-guide , https://www.awwwards.com/inspiration/hero-section-kvs-studio (a weak signal: one example's tags only)

### 2. Material pass on the hero's mirror and metal parts (about 15-20 min)
- The platter is the clock face, and its premium look comes from the environment reflection, not from triangles. Set metalness 1, roughness about 0.1 and `envMapIntensity` about 1.2-1.5 on the platter and chrome parts, through `finish.ts`. Use moderate roughness variation on the cast parts.
- Never set `flatShading` on parts that carry exported normals. Normals are exported with the mesh, and the bevels read as crisp only through them.
- Sources: https://masterallarts.pages.dev/learn/threejs-from-zero/s11-04-watch-industry-stack/ , https://github.com/KhronosGroup/glTF-Blender-IO/blob/main/docs/blender_docs/scene_gltf2.rst

### 3. Ship the GLBs as they are, with no post-processing (0 min, and it prevents regressions)
- No Draco: at 0.86 MB it adds a decoder fetch for little gain. No `simplify`. No blind `gltf-transform optimize`. No gltfpack quantization. Simplify and quantization are the steps most likely to soften or erase the small bevels that read as "like in Blender". Rely on host gzip or brotli.
- Sources: https://discoverthreejs.com/tips-and-tricks/ , https://gltf-transform.dev/cli , https://github.com/zeux/meshoptimizer/blob/master/gltf/README.md

### 4. Poster frame under the canvas, then fade in (about 15 min)
- Put a still of the hero (WebP, about 100-200 KB, for example an existing `shot-detailed-ao.png` converted) under the canvas as the Suspense fallback, and fade the canvas in once the GLB is ready. That way a slow load, a WebGL failure on a judge's VM or a screenshot never shows an empty sheet.
- Do not stack an autoplaying video with the live canvas.
- Sources: https://web.dev/learn/performance/video-performance , https://www.utsubo.com/blog/photorealistic-3d-web-product-visualization-guide , https://discourse.threejs.org/t/three-js-gsap-scrolltrigger-video-performance-issue-on-low-end-devices/78051

### 5. Runtime geometry swap in the manual viewer, safe parts only (about 45-60 min)
- Load the detailed GLB next to `model.glb`. Build a name-to-geometry map by stripping `/^v[DA]_/`, then traverse the app model and set `mesh.geometry` while keeping the app node's transform and material. Highlight, ghost and step animation stay bound to the same Mesh objects.
- Swap only parts whose sizes match: `pcb`, `platter_1`, `platter_clamp`, and `spindle_motor` with a bbox re-centre, since the platter chain shows a 3 mm x offset. For `base`, use `vD_base` and set `base_wall_*` to `visible=false`, or the walls z-fight.
- Skip `head_arm`, `head_dock`, `head_flex_block` and `vcm_*` today, because their sizes and positions differ (for example the arm is 0.074 m deep in the detailed file and 0.036 m in the app model) and the exploded steps would overlap. Add a dev-only log for name misses and bbox ratios above 1.3. Do not dispose geometry shared between meshes.
- Do not attempt an offline `gltf-transform` merge today: `join` merges only within one Mesh, so a merge needs a custom script and a rebuild.
- Caveat: the size table comes from the lane's own GLB parse, not from a web source. Re-measure before you trust it.
- Sources: https://threejs.org/docs/pages/Object3D.html , https://gltf-transform.dev/modules/functions/functions/join , https://gltf-transform.dev/modules/functions/functions/mergeDocuments

### 6. Optional: a few decals on flat faces (about 15-30 min, only if time is left)
- One drive label and 4-6 screw heads on the flat top cover, using drei `<Decal>` nested in the parent mesh with `polygonOffset` (tune the factor). Flat faces only, because the projection distorts around corners and bevels. Keep it under about 10 decals.
- Sources: https://drei.docs.pmnd.rs/abstractions/decal , https://threejs.org/docs/pages/DecalGeometry.html , https://discourse.threejs.org/t/fighting-with-decal-z-fighting-i-have-found-a-solution-but-i-cannot-understand-how-to-implement-it/74691

### What to skip and why
- **Normal or AO baking from the detailed meshes onto the app model.** It needs coincident, aligned meshes and UVs. Alignment trouble can eat the whole hour, and the swap in item 5 gives the detail directly (https://www.katsbits.com/codex/bake-normal-maps).
- **A Blender video loop as a fallback.** Render time plus size tuning, and the poster in item 4 already covers WebGL failure.
- **The Lusion-style video plus WebGL relight hybrid.** The case study itself shows the sync was costly and fragile (https://www.awwwards.com/case-study-for-lusion-by-lusion-winner-of-site-of-the-month-may.html).
- **AccumulativeShadows.** It fights a transparent canvas and needs shadow setup. ContactShadows is already in the codebase.
- **Re-exporting from Blender, gltfpack, Draco, simplify and an offline merge.** None of them improves what a judge sees on screen within 2 hours.
- **Last step before the deadline:** check the hero at 1x and 2x DPR on the real first-screen camera, and keep a fallback commit.