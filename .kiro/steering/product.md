---
inclusion: always
---

# Product

The user films a dead gadget for 10–30 seconds. A pipeline of agents identifies it, finds sourced teardown information, runs a safety gate, proposes builds made from the salvaged parts, and produces a step-by-step 3D manual: the teardown, then the new build.

**Pitch:** your own dead device, taken apart safely and rebuilt into something new, using only the parts that came out of it.

## What sets it apart

Spend design and demo time on these. Device identification and "LEGO-style 3D manuals" already exist elsewhere (iFixit FixBot, Google Lens, Physical Studio Code), so they support the story rather than lead it.

1. **Closed-world ideation.** Every build idea uses only parts from the device's PartsList or the user's declared inventory. The validator rejects the rest, and the UI shows the rejected ideas with the reason.
2. **Grounded facts.** Every part, fastener and hazard points at a source (an iFixit guide, a manufacturer page, or a team template) or is marked `inference`.
3. **Safety is a gate.** Hazardous devices end in a disposal hand-off card instead of a manual.
4. **Your own device, in 3D.** The viewer animates each step on a model of the user's device.

## Tenets (unless you know better ones)

Use these to settle a trade-off. When two of them pull apart, the earlier one wins. Reasons and dates: `docs/decisions.md`.

1. **Safety stops the job.** A device the rule table blocks gets a disposal card. Ruled out: a manual with warnings for that device.
2. **Nothing hand-written is shown as a model's answer.** Every screen and document says which model answered, or that nobody did. Ruled out: a recorded example presented as a live run.
3. **Code decides; models report evidence.** A failed check blocks the stage. Ruled out: a model's own confidence number, and a check that only logs a warning.
4. **Only the parts in front of you.** An idea uses the device's parts and what the user declared. Ruled out: hiding a rejected idea; the screen shows it with the reason.
5. **Every fact names its source, or says it is a guess.** Ruled out: a part, fastener or number with no source and no `inference` mark.
6. **People make the two judgment calls.** The user confirms the product and chooses the build. Ruled out: a third pause, and a pipeline that picks for the user.
7. **Replay where nobody pays.** Development, tests and the public demo run from recorded fixtures. Ruled out: a demo that stops when a model or the network does.

## Two human decisions

The pipeline pauses for the user twice: confirming the product, and choosing the build. Everything between those pauses runs on its own.

- When no single category template matches the product, the user picks the category, or "none of these", on the product-confirm screen. That is part of decision 1, not a third pause.
- A device whose PartsList uses template parts also asks for one confirmation photo, shown beside the first ideation round. The job never waits for it.

## Hackathon context

The project is built for Kiroween 2026, Resurrection category: dead technology brought back to life. Submissions close 2026-12-04, 2:00 PM PT. Judges score Potential Impact, Kiro use, Design, Innovation and Presentation equally, and must be able to use the app free until 2027-01-29. The demo is a dead 3.5-inch hard drive turned into a platter wall clock (`docs/demo-project.md`).

## Audience

The audience is curious makers and students with an old gadget and basic tools. They are not repair professionals. Write instructions for someone holding a screwdriver for the first time.
