# Devpost form text: e-waste

Categories: Resurrection, Best Student Project. Judges' site: https://184-34-7-253.sslip.io. Numbers and their sources are in `kiro-writeup.md`.

## Inspiration

In 2022 the world generated 62 billion kg of e-waste, and 22.3% of it was documented as collected and recycled. That is from the Global E-waste Monitor 2024. Most old gadgets end up in a drawer. We wanted to see whether a phone camera and an AI agent could turn one of them into something useful, and show how to take it apart safely.

## What it does

You film an old device. In the full design, the app reads the brand and model from the label and checks them against the web, works out what parts are inside, and marks the risky ones (batteries, capacitors, mains parts). It then proposes a new build from those parts only, such as a speaker or a desk lamp. For the chosen build, it produces a 3D disassembly and assembly manual, which you can view on the web or in AR on a phone.

The judges' site runs the recorded demo, a hard drive, from start to finish. The demo answers are recorded examples. They are not live model answers. On real videos the pipeline is not there yet: in three live runs the brand was right every time, but the web check matched none of them (see Challenges).

A second page, `/atlas`, places 665 frames of a real hard-drive teardown video next to 106 frames of our own 3D scene, by how they look, so you can see where our model matches reality and where it does not.

## How we built it

The backend is Django with one job queue. Each step is a stage: media, detector, researcher, ideator, safety gate, teardown, manual and modeler. Every stage writes its output as a typed JSON contract, and each contract has a schema. Model stages can call Amazon Nova or Claude, selected by a setting. The demo replays recorded answers, so the site needs no model access. The safety gate is a rule table in code.

A headless Blender worker builds the 3D model from a scene plan. The web app is React with three.js for the 3D viewer. For AR the app serves a USDZ file for Apple Quick Look on iPhone and a GLB file for Scene Viewer on Android; neither has been tried on a real phone yet. The app runs in containers under Podman, on one AlmaLinux server with Caddy for TLS.

We used Kiro spec-first. Kiro Crew wrote three specs and built from them: the ideator, the manual order check and the researcher stage. A fourth spec, identify-by-label, is also on `main`. Each spec has requirements in EARS form (4, 4, 11 and 5 requirements), a design with correctness properties, and a task list. Tests are written from the requirements, and each test name cites a requirement id. Kiro-written code carries 26 property-based tests (Hypothesis), for example one that swaps two dependent teardown steps and must be caught. None of them found a bug in our code; they guard the rules against later edits.

Nine steering files hold the rules (contracts, tests, safety, deploy), and six hooks run schema checks, stage tests and a secrets guard. Whether the hooks fired inside the Kiro IDE is not logged, so we do not claim it.

On the last day a Kiro Crew conductor ran parallel subagents, each in its own git worktree, and chose a model for each task. Evaluation agents ran the pipeline on three public videos before we trusted the demo. That showed the web search failed, and it led to a fix and to the identify-by-label spec. Kiro Crew used 446.87 credits over 143 turns in 30 days (`kirocrew usage --days 30`, 10:15 PST on 2026-12-04). By git trailers, Kiro wrote 8.8% of added lines. Most other code was written with Claude Code and does not count as Kiro work. `kiro-writeup.md` has every number and its command.

## Challenges

- The Researcher's web search returns unrelated pages for exact part numbers. On three test videos, no search result matched a product. PR #20 filters out unrelated and unsafe results. A search API key is still needed for a proper search.
- The Detector sometimes invents identifiers. The fix is planned, not built: drop a model name that OCR did not read on the same frame.
- The label is often visible in only one or two frames. The frame sampler takes sharp frames, not the most useful ones.
- The Claude models are not available on the team's AWS account yet, so the live runs use Amazon Nova 2 Lite.
- We have not tested AR on a real phone.

## Accomplishments

- The judges' server runs the full recorded demo. Three replay runs reached `ready` in 1.6 to 3.0 seconds on 2026-12-04.
- Three live Nova runs on public videos read the brand correctly on all three, for $0.094 in total. The category was right on one of three, and the web check verified none.
- The iOS AR file passes Apple's `usdchecker --arkit` check.
- Kiro's four specs are on `main`, and the manual order check has a property test that catches a swapped step.

## What we learned

A demo that replays recorded answers is useful for showing the flow, but it proves nothing about the model. Live runs on real videos showed where the pipeline fails: search, frame choice and identifier checks. We now measure each stage on real videos before we trust the demo.

Keeping a record of which tool built which part mattered. Most of the code is not Kiro work, and the write-up lists each part.

## What's next

- Working web search with a search API key, and a label-aware frame choice.
- A TRELLIS-based outer shell for the 3D model, on one GPU.
- An instance role so the live Nova stages can run on the server.

## Built with

Kiro and Kiro Crew (specs, steering, hooks), Claude Code (most of the code), Django, Celery, React, three.js, Blender (headless), Amazon Nova 2 Lite on Amazon Bedrock, RapidOCR, FFmpeg, Podman, Caddy, AlmaLinux, Apple Quick Look (USDZ), Android Scene Viewer (GLB).

## Credits

The drive-lid label and the two tool models in the 3D scene are AI-generated pictures (Higgsfield). The frame atlas uses frames of "Hard Disk Drive Teardown ASMR Part 2" by Tek4You, licensed CC BY; the frames are cut and scaled, nothing else is changed.
