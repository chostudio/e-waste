# Devpost form text: e-waste

Category: Resurrection. Bonus: Best Student Project (Resurrection). The judges' URL, the video link and the
student details go in the form itself, not in this file. Every number below has its command or PR in
`kiro-writeup.md` or beside it; they were read on `main` at 8cc898c, 2026-12-04 around 12:00 PST.

## Inspiration

In 2022 the world generated 62 billion kg of e-waste, and 22.3% of it was documented as collected and recycled
(Global E-waste Monitor 2024). Most old gadgets end up in a drawer. We wanted to see whether a phone video and
an AI pipeline could turn one of them into something useful, and show how to take it apart safely.

## What it does

You film a dead gadget for up to 30 seconds. The app:

1. reads the brand and model from the label (OCR on the frames that show the label), and lets you type the
   model if it got it wrong;
2. looks the product up on the web and lists the parts inside;
3. marks the risky parts (lithium cells, capacitors, mains parts, magnets) with a rule table in code, and stops
   the job when a part is too dangerous;
4. proposes a build that uses only the parts you have, for example a clock or a speaker;
5. shows a step-by-step 3D teardown and build manual in the browser, with AR files for iPhone and Android.

**Try it:** the judges' site runs the recorded demo from start to finish: a WD5000AAKX hard drive becomes a
wall clock in 16 steps, with the parts lifting out of the drive in 3D. The demo answers are recorded examples,
not live model answers, so the site needs no model access.

A second page, `/atlas`, maps 665 frames of a real hard-drive teardown video against 106 frames of our own 3D
teardown and 199 of our film, by how they look, so you can see where our model matches reality and where it
does not.

## How we built it

**The pipeline.** Django and Celery run nine stages: media, detector, researcher, teardown, safety gate,
ideator, manual, modeler and a headless Blender worker. Each stage writes a typed JSON contract checked
against a JSON Schema. Model stages call Amazon Nova 2 Lite on Bedrock (Claude is selectable by a setting).
The Blender worker builds the 3D model from a scene plan of millimetre-sized parts and exports GLB for the web
and Android and USDZ for iPhone Quick Look. The web app is React with three.js. Everything runs in Podman
containers on one AlmaLinux server behind Caddy.

**Kiro, spec first.** There are ten Kiro specs in `.kiro/specs/`: 84 requirements and 338 `SHALL`
criteria, mostly in EARS form. Each spec has a design that lists correctness properties, and a task list.

- Kiro Crew built five features from their specs, requirements first and code last: the Ideator, the Manual
  order check, the Researcher stage, identify-by-label and label-aware frame choice.
- For five stages that already existed (Detector, Media, Teardown, Safety gate, Modeler and Blender worker),
  Kiro wrote the spec afterwards and tested the code against it. **Writing those specs and tests found 6 real
  bugs, and a live run found a 7th, all fixed** (PRs #35, #36, #37, #39): a crop index that broke the 20-image
  limit (a Hypothesis property caught it), a raw ffmpeg command
  line leaking to the user, a wrong clip limit in an error message, a rounded upload limit, a blank safety step
  that a Hypothesis property caught, battery and drive variant rules that no code applied (found while tracing
  the spec), and a UL file number typed as an FCC ID (found by a live run, then written into the spec).
- 174 Hypothesis property tests in the repo, many of them written by Kiro Crew, guard rules that must hold for
  every input: teardown step order, the closed-world idea check, blocked network ranges, the confidence range.

**Steering, hooks, agents, power, MCP.** Nine steering files hold the rules (contracts, tests, safety,
deploy). Six hooks run the schema check, spec traceability, stage tests and a secrets guard; four of them,
plus three agent-scoped hooks, were run and recorded in real `kiro-cli` sessions (`docs/kiro/proof.md`), and
the first run found a hole in the secrets guard (a write through the shell tool), now closed. Three custom
agents: a read-only `contract-reviewer` that found 12 disagreements between specs, schemas and templates, a
`blender-dev` agent with the Blender MCP server, and `e-waste-dev`. A Kiro Power, `e-waste-contracts`, packs
the contract checks for reuse. On the last day a Kiro Crew conductor ran parallel subagents, each in its own
git worktree, and chose a model per task.

**Honest share.** Kiro Crew used 927.46 credits over 183 turns (`kirocrew usage --days 30`). By git trailers
Kiro wrote 23 of 140 commits and 13.9% of the added lines overall, 34.4% in the last week. Most other code was
written with Claude Code, and `kiro-writeup.md` lists which tool built what.

## Challenges

- The web search returns unrelated pages for exact part numbers: in three live runs on public videos it
  verified none of them. PR #20 filters unrelated and unsafe results; a search API key is still needed.
- The label is often visible in only one or two frames. Label-aware frame choice (PR #30) now keeps those
  frames, and a model read on two or more frames earns confidence (PR #23).
- Claude models were not available on our AWS account, so the live runs use Amazon Nova 2 Lite.
- AR has not been tried on a real phone; the iOS file passes Apple's `usdchecker --arkit`.

## Accomplishments

- The judges' site runs the whole recorded demo; replay jobs reach `ready` in 1.6 to 3.0 seconds.
- Three live Nova runs on public videos read the brand right on all three, for $0.094 in total.
- Kiro specs and tests written after the code found 6 real bugs in code that already had tests, and a live run
  found a 7th; all 7 are fixed.
- The 3D teardown keeps every part at its real size in millimetres, and a fit check (`blender/fit.py`) measures
  overhang and clash between the parts of a scene plan.

## What we learned

A demo that replays recorded answers shows the flow but proves nothing about the model. Live runs on real
videos showed where the pipeline fails: search, frame choice and invented identifiers. Writing a spec for code
that already worked was worth it: tracing each requirement to a test found bugs the existing tests missed.

## What's next

- A search API key for the Researcher, then live Nova stages on the server with an instance role.
- Detailed 3D parts per device category, with surfaces baked in Blender.
- Opening uploads to the public once the live stages are measured.

## Built with

Kiro, Kiro Crew, kiro-cli, Claude Code, Python, Django, Celery, PostgreSQL, Redis, React, TypeScript, three.js,
Blender, Amazon Bedrock, Amazon Nova 2 Lite, RapidOCR, FFmpeg, Hypothesis, Podman, Caddy, AlmaLinux, AWS EC2,
USDZ, glTF.

## Credits

The drive-lid label and the two tool models in the 3D scene are AI-generated pictures (Higgsfield). The frame
atlas uses frames of "Hard Disk Drive Teardown ASMR Part 2" by Tek4You, licensed CC BY; the frames are cut and
scaled, nothing else is changed.
