# First impression and detailed look: research, plan, review

Date: 2026-12-04, 11:20-11:40 PT. Status: **go with changes**; the build follows the review's ordered list.

## Question

Judges open the site on a laptop first. What should the first screen show so it makes a strong, premium first
impression, and how do we make the 3D parts look detailed, as in the Blender film, with about two hours left
before the 14:00 PT submission?

## How this was produced

One workflow, 50 agents:

1. 40 research lanes (Sonnet), one reference site or technique each, in 8 themes. Every finding carries an opened
   source URL and a verbatim quote: `sources.json`.
2. 8 theme syntheses (Opus) that rank recommendations by value per hour and drop unsupported claims:
   `syntheses.md`.
3. One implementation plan (Opus) read against the real code: `plan.md`.
4. One final review (Fable) that spot-checked 12 cited claims, measured the explode vectors on the real meshes and
   cut the plan to fit the time: `review.md`.

The orchestrating session re-checked the review's key facts: `origin/main` is `6aa86a7` (PR #16 and #38 merged),
`vA_pcb` carries a 180-degree rotation about X, and the hero drive is 20,240 triangles.

## Decisions

- **Build now:** the detailed hard drive, live on the start screen's drawing sheet, lit like the manual, with a
  short explode and an Explode/Assemble button. The current dashed-outline sheet is the loading state and the
  fallback. Desktop with hover only; phones keep the sheet.
- **Explode:** an authored, vertical-only table. The manifest's diagonal vectors make the head arm and the flex
  block collide on the detailed meshes (review, section 2.2).
- **Honesty:** the caption says the hero is a hand-modelled illustration, because the manual shows the pipeline's
  own model.
- **Skip today:** scroll-driven disassembly, a finished-clock hero, detailed meshes inside the manual, AgX, part
  tags, new dependencies, a palette change (it breaks `theme.test.ts` and the blueprint look). All listed under
  "After submission" in `plan.md`.

## Open owner decisions

- Is the video already recorded? If not, it competes with this work for the same time.
- Who redeploys the judges' VM from main, and when?

## Files

- `review.md`: read first. The verdict and the final ordered build list.
- `plan.md`: the full plan, including "After submission" and "Skip, and why".
- `syntheses.md`: the eight theme write-ups with sources.
- `sources.json`: all 40 lanes, raw.
