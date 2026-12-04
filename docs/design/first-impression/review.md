# Review

Reviewed 11:33–11:40 PT against `~/Developer/e-waste-design` (HEAD `1556b7d`), `origin/main` (`9e242b6`), both detailed GLBs, the installed `node_modules`, and 11 source URLs. Nothing was written.

## 1. Spot-checks of cited claims

| # | Claim | Source | Result |
|---|---|---|---|
| 1 | Judges "may choose to judge based solely on the text description, images, and video" | kiroween.devpost.com/rules (curl) | Pass, verbatim |
| 2 | Video "less than three (3) minutes"; "No extensions will be granted"; deadline Dec 4, 2:00 pm PT | same | Pass, verbatim |
| 3 | Design criterion "a complete, coherent product experience, not just a technical proof of concept" | same | Pass, verbatim |
| 4 | "Never lazy-load your LCP image"; `fetchpriority="high"` | web.dev/articles/optimize-lcp | Pass |
| 5 | "starts automatically, (2) lasts more than five seconds" | WCAG 2.2.2 | Quote passes; the plan's own design does not meet it (see 2.9) |
| 6 | "Frame rate, this device"; `nofilm`; `q.count=Math.round(q.count*.5)` | temrysh.com and its JS (curl) | Pass, all three |
| 7 | "Preparing the yacht", "View 360° — drag the yacht, or", "IV · Aboard", poster webp | venusaurelia.com/en | Pass; the tagline has no trailing period |
| 8 | Html transform mode "may appear blurry" | drei docs | Pass |
| 9 | `occlude="blending"` kills pointer events; default `zIndexRange` | installed `drei/web/Html.js` lines 99, 131–134 | Pass in source; the docs page does not say it |
| 10 | three.js and Blender AgX "implementations are very close" | three.js forum 60609 | Pass (donmccurdy) |
| 11 | "keep the animation short (1–2 seconds) and use Stagger" | superhivemarket ExplodeView docs | Pass, verbatim |
| 12 | R3F defaults to ACES; Stage defaults to `environment='city'`; presets fetch from a CDN; ContactShadows `frames=Infinity`; ScrollControls uses `createRoot` | installed fiber 9.8.2 and drei 10.7.9 | Pass, all five |

The research quotes are reliable. The problems are in the plan's own facts and its time budget.

## 2. Claims that fail

1. **The plan's base is stale.** It is written against `1556b7d`, but `origin/feat/design-pass` is `db8206f` and was squash-merged as #16. `origin/main` is `9e242b6`, 21 commits ahead.
   - Work must start on a new branch from `origin/main`, or the PR conflicts with or repeats #16.
   - "`web/public/` does not exist" is false on main (976 atlas files plus `favicon.svg`).
   - `App.tsx` on main already prefetches the manual chunk (`loadManual`).
   - `StartScreen.tsx`, `web/src/viewer/*`, `theme.ts` and `package*.json` are identical on main, so the code reading still holds and `node_modules` can be reused.

2. **Reusing the manifest's explode vectors on the detailed meshes produces a collision at the hold pose.** I applied the 10 vectors to the real vertices at slider 0.6. `head_arm` vertices inside `head_flex_block`'s box go from 12 (assembled) to 1,126 of 2,294.
   - Cause: the arm moves +9.1 mm in x and the flex block −9.1 mm, into each other. Those diagonal vectors were written for the small primitive stand-ins.
   - A vertical-only table has no pair worse than assembled at t ≥ 0.5 (box-level check). Lifts in mm: pcb −6, magnet_bottom +7, arm, flex and dock +18 together, platter +30, top plate +38, clamp +40. Total height is 67.5 mm.
   - So B2's "table equals the manifest, locked by a test" is the wrong design. It would freeze in the collision.

3. **"Each node has an identity transform" is false.** `vA_pcb` carries a 180° rotation about X. Position-only writes are safe; anything that resets the quaternion flips the board.

4. **"32,446 triangles" is the drive plus the kit.** The hero loads the drive only: 20,240 triangles.

5. **The 12:20 fallback is circular.** It says "ship B4 with the poster only", but the poster (B5) is captured from the live hero (B3), and finding 8 rules out the old one. If B3 fails, there is no poster.

6. **B3's `Viewer.tsx` refactor collides with open PR #38.** `feat/detail-kits` adds 106 lines of ambient occlusion to `Viewer.tsx`. Moving the lamps into `<StudioLights/>` and splitting `BenchShadow` is not "export-only".

7. **O1's exposure range (1.1–1.3 for AgX) is not in the cited thread.** The thread says the opposite of a quick win: "For a scene already composed and lit for ACES Filmic, don't expect immediate improvement swapping them out." The studio here was tuned for ACES at 0.92.

8. **`gl={{ alpha: true }}` is a no-op.** R3F already defaults to `alpha: true`. Harmless.

9. **The idle spin contradicts the plan's own WCAG source.** It turns without limit until the first drag, with no visible pause control. Synthesis E2 said "No endless auto-rotate".

10. **Unverified:** "Safari ships `requestIdleCallback` only recently". The `setTimeout` fallback makes it moot.

## 3. What is missing

1. **The video and gallery stills are not in "Build now".** Rule check 1 says they are the only things judges must look at. If the video is already recorded, this hero reaches only judges who click through. If it is not, the hero work competes with it for the same 2 hours. The plan never asks which is true.

2. **The deploy path is not budgeted.** Judges see the hero only after: PR into main (owner's word, a teammate's repo), `/code-review`, an image rebuild on the VM, and a check of the live site. The handoff says the VM was still on an old main at 10:48 and Kiro does the deploy. B6 gives all of this 10 minutes.

3. **Nobody has seen this model under the app's studio on the blue paper.** All research was text-only. The one existing render (`shot-detailed-ao.png`, grey background, another light rig) shows a matte white platter and a near-black base. That is good, but it is not premium yet. Two look risks have no tuning budget:
   - The mirror platter (roughness 0.04) will reflect the code-built studio.
   - The base albedo is 0.02 against `#0d3276`, so the silhouette may vanish. A CSS radial glow behind the canvas is a 2-minute fix with no alpha problem.

4. **Coherence drop from hero to manual.** The hero shows a hand-modelled open drive. The manual then shows the pipeline's box-and-cylinder drive with a lid. The caption "(the demo's)" implies the hero is pipeline output. This team has been strict about honesty elsewhere, so the caption should say it is a hand-modelled illustration.

5. **Power.** The battery is at 48% and discharging. Under the owner's rules, the build and the test suite cannot run locally, and mini-a adds a few minutes per check cycle. Plugging in removes this.

6. **The PCB is not worth a tag.** It is a 108-triangle slab with a white, fully rough metal material and no texture, hidden under the base. Drop it from O2.

## 4. Does it fit, and will it impress?

**It does not fit as written.**
- **Time left:** the build can start at about 11:50. The tail after the freeze is mini-a checks, review, merge, VM rebuild, live check, stills, upload and the form. That is 55–70 minutes, so the freeze at about 12:45 is right. That leaves about 55 minutes, not 75–90.
- **Real cost:** my estimate for B1–B6 is 100–115 minutes.
  - B3 is closer to 45 than 30. It is a new scene with stagger, clamps, toggle, reduced motion, context loss and the ready signal, and it has to be tuned by eye.
  - B4 is closer to 30 than 20: a grid restructure at two breakpoints.
  - B6 is closer to 25 than 10.
- **Order:** the plan is also sliced horizontally (table and tests, then scene, then screen, then poster). Nothing is visible or shippable until about minute 60.

**Will it impress?** A lit, turning, exploding open drive on the blueprint sheet is a large step up from an empty dashed box. It is the right idea for the Design criterion. It is a strong hackathon first screen, not an Awwwards-level one. Whether it reads as premium depends on item 3.3, which only a first render can answer.

## 5. Changes that make it fit

- **Use the existing dashed-outline sheet as the loading state and the fallback.** It is built and tested. The outline then resolves into the real drive, which is synthesis B5's draw-on idea for free. This removes the poster from the critical path and fixes the circular fallback.
- **Use an authored, vertical-only hero table.** Do not test it against the manifest.
- **Touch `Viewer.tsx` with one word only:** `export` on `addStudio`. Copy the four light lines into `HeroScene`.
- **Slice vertically,** with a hard gate after the first slice.
- **Stop the spin** on first interaction and after one slow sweep of about 20 s.
- **Drop from today:** the `?poster` flag, AgX, part tags, the craft line, `PerformanceMonitor` on the hero (a fixed `dpr={[1, 2]}` is enough for 20k triangles), the context-restore logic (on loss, just show the sheet), and the preload link.

## Verdict

**Go with changes.** The direction is sound and the sources hold. The plan as written overruns the freeze by 45–60 minutes, bakes in a part collision, starts from a stale branch, and leaves out the video and the deploy.

Owner decisions first (2 minutes):
- Is the video already recorded?
- Who redeploys the judges' VM, and when?
- Plug in the charger.

Final ordered build list:

1. **Branch (11:50, 3 min).** In `e-waste-design`: fetch, then a new branch `feat/hero-drive` from `origin/main`. Copy `drive_detailed.glb` to `web/public/hero/drive.glb`.
2. **Live drive on the sheet (20 min).** New `web/src/start/HeroScene.tsx`:
   - Default transparent Canvas, `onCreated={addStudio}`, the four lights inline, `ContactShadows`, `useGLTF("/hero/drive.glb", false, true)`.
   - Blender materials untouched, fixed three-quarter camera, slow spin.
   - Lazy-mounted over the SVG in `EmptyView`, only on `(min-width: 900px) and (hover: hover)` with webgl2.
   - The canvas fades in after its first frame and the dashed outline fades out. On an error or context loss, the sheet stays.
3. **Gate at about 12:15.** The drive must be visible, lit and turning in Chrome on the blue paper. If not, revert to the current sheet and put the remaining time into the video and the Devpost text.
4. **Explode (10 min).** `web/src/start/hero.ts` with `partIdOf`, the vertical table from 2.2, and `introAt` (0.4 s hold, 1.6 s ease, 70 ms stagger).
   - Three tests: all 11 node names map; nothing ends below the bench after the group lift; the intro never decreases.
   - A real Explode/Assemble button. Under reduced motion, show the exploded pose still, with no spin.
5. **Layout and truth (10 min).**
   - Wide grid 5fr/7fr with a 1280px page.
   - Caption "Illustration: 3.5-inch hard drive, modelled by hand".
   - Title block with real data.
   - The key list keeps its pipeline balloons.
   - Headline and CTA text stay as they are unless the owner picks new ones.
6. **Look pass (5–8 min).** Add a CSS radial glow behind the drive and tune the camera once. Take one look in Chrome and one in Safari at 1440x900, checking the first frame and the exploded frame.
7. **Freeze at 12:45–12:50.**
   - Run tsc, build and tests on mini-a or on AC power.
   - Check the entry chunk has no `WebGLRenderer`.
   - Open the demo manual at step 1 and at the finish.
   - Commit, `/code-review`, `review-done`, push, then PR into main on the owner's word.
8. **Deliverables (owner and Kiro, from 12:50).** Redeploy the VM from main and check the live start screen. Capture three stills (hero assembled, hero exploded, finished clock) for the Devpost gallery and the video's opening. Upload and submit by 13:45.
9. **Only if step 3 passed before 12:10:** capture `poster.webp` from the live canvas for phones and the link preview.

Everything else in the plan's "Optional" and "After submission" lists stays after submission.