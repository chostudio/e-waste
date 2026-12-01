# How this branch was made

This branch (`research/deep-dive`, PR #1) was produced in one Claude Code session on 2026-11-08 and 2026-11-09. Jakhangir drove it: he set the goals, picked the decisions and approved each step. Claude (Opus 5.5) did the work, mostly through parallel subagents. This page records what was done, which agents did it, how the output was checked, and what it cost in tokens. The Kiroween write-up has to say honestly how the project was built, and this page is the source for that.

The work of that first session (steps 1 to 14 below) is not product code. Kiroween disqualifies "insufficient use of Kiro", so the session only did what comes before or around Kiro: research, contracts, steering, example data, throwaway spikes and deployment starters. The plan then was to build the app in Kiro from the spec inputs in `docs/kiro-inputs/`. That changed on 2026-11-20 (D13 in [`docs/decisions.md`](../decisions.md)): later Claude Code sessions built the product code listed at the end of this page under "Product code built with Claude Code".

## What was done, in order

| # | Step | Output |
|---|---|---|
| 1 | Cloned `chostudio/e-waste`, created this branch | — |
| 2 | **Research round 1**: 10 parallel research agents, one topic each, every claim backed by a verbatim quote | `docs/research/01–10*.md`, `docs/research/evidence/` |
| 3 | Mechanical quote check of round 1 (script plus hand checks of PDFs and pages that block scripts) | numbers in `docs/research/README.md` |
| 4 | Synthesis: facts, decisions D1–D10, v2 architecture, 26-day plan; first push, PR #1 opened | `docs/research/README.md` |
| 5 | The team accepted D1–D10 as the base | — |
| 6 | **Research round 2**: 5 agents on "what can we reuse instead of building" | `docs/research/11–15*.md` |
| 7 | Kiro inputs written by hand (no Kiro credits): 13 contract schemas and validator, steering, command hooks, MCP config, 12 spec inputs, credit budget | `schemas/`, `.kiro/`, `docs/kiro-inputs/`, `scripts/kiro/` |
| 8 | **Spikes** that proved D2/D3 before spending credits: headless `bpy` builds and exports the HDD; a React + three.js viewer plays steps, ghosting, explode and AR from that output | `spikes/` |
| 9 | Deployment starters and the submission checklist | `deploy/`, `compose.yaml`, `.github/`, `docs/submission/` |
| 10 | `/code-review` of steps 7–9: 10 findings, all fixed, 16 tests added | commit `55ed406` |
| 11 | **Workflow 1** (51 agents): 4 example scenarios, 11 category templates, v2 rewrite of `README.md` and three `docs/` files, each checked by two reviewers and repaired, then a cross-artifact critic | `schemas/examples/`, `templates/`, docs |
| 12 | Contract fixes the critic asked for (exploded GLB, extras-to-inventory link, coordinate convention, alias matching) | `schemas/*.schema.json` |
| 13 | **Workflow 2** (50 agents): 91 open review issues routed to 8 file-owning groups, fixed, verified by two lenses each, docs aligned last, critic loop | everything above |
| 14 | Last critic findings fixed by hand; final checks; this page; code review; push | this commit |

## The agents

All agents ran on Claude Opus 5.5. Each got a written brief with a goal, context, a fixed file-write scope, done criteria and an output format.

### Research agents (Agent tool, 15 in total)

| Round | Lane | Question |
|---|---|---|
| 1 | 01 Hackathon | Kiroween 2026 rules, deadlines, prizes, judging, past winners |
| 1 | 02 Kiro | Kiro features, `.kiro` layout, hook format, credits |
| 1 | 03 Prior art | Similar products and hackathon projects, what to differentiate, naming |
| 1 | 04 Detection | Video to verified make and model: frames, OCR, lookups, search APIs |
| 1 | 05 Teardown data | iFixit API and terms, FCC, manuals, right to repair |
| 1 | 06 3D pipeline | Headless Blender, MCP, glTF and USDZ, part geometry |
| 1 | 07 Client | React Native vs web, 3D viewer, AR, upload, progress |
| 1 | 08 OpenShift | ROSA costs, credits, Developer Sandbox, Podman and UBI |
| 1 | 09 Agents and LLM | Claude on Bedrock: models, prices, SDK, orchestration, replay |
| 1 | 10 Safety and impact | Hazard table, disposal, privacy, e-waste numbers |
| 2 | 11 Viewer reuse | Libraries and code for the step viewer |
| 2 | 12 3D asset reuse | HDD dimensions, CC0 assets, Blender exporters, images |
| 2 | 13 Backend reuse | Django/Celery, OCR, SSRF guard, SDK, replay, storage |
| 2 | 14 Kiro winners | What 18 past winners' `.kiro` folders and write-ups contain |
| 2 | 15 Deploy reuse | UBI images, Quadlet on one VM, Kustomize, CI, secrets |

### Workflow 1: examples, templates and v2 docs (51 agents)

Eleven work items ran as a pipeline: build, then two independent reviewers, then a repair agent and a re-check when the reviewers found something. A final critic compared everything with everything.

| Item | Builds | Reviewer lenses |
|---|---|---|
| `hdd_demo` scenario (full chain) | detection to manifest for the dead-drive clock | contracts, domain and safety |
| `swollen_power_bank` scenario | the blocked job and its disposal card | contracts, domain and safety |
| `pc_fan` scenario | the USB desk fan backup demo | contracts, domain and safety |
| `bluetooth_speaker` scenario | a lithium cell that the Ideator must refuse | contracts, domain and safety |
| Templates A and B | 7 more category templates | contracts, domain and safety |
| `README.md`, `docs/architecture.md`, `docs/deployment.md`, `docs/demo-project.md` | v2 rewrite to D1–D10 | faithfulness, integrity |

### Workflow 2: repair round (50 agents)

The 91 open issues from workflow 1 went to the group that owns each file: hdd, power bank, PC fan, speaker, templates A, templates B, deploy, and `.kiro` with the spec inputs. Each group fixed its issues plus a list of consistency tasks, and two lenses verified it. The docs were aligned only after every other group finished. A critic then looped twice: 10 and then 7 serious issues, each routed back to its owner. The last 9 medium issues were fixed by hand in step 14.

Two earlier launches of workflow 2 failed before starting any agent: the issue list was not passed in, and a Bash patch to the script was blocked by Safety Net, which read the JavaScript text `g.key` as a key file. The working launch passed the script to the Workflow tool directly.

## How the output was checked

- **Research quotes:** a script fetched every cited page and searched it for the quote. Round 1: 627 claims, 583 confirmed, 34 partial matches split across HTML, 10 confirmed only by the agent because the site blocks scripts. Round 2: 461 claims, see `docs/research/README.md`.
- **Contracts and data:** `uv run --with jsonschema python schemas/check.py` reports 13 schemas, 46 data files, 0 errors. It also resolves every cross-schema `$ref`.
- **Hook scripts:** `uv run --with pytest pytest scripts/kiro -q` passes 49 tests.
- **Deploy files:** every YAML file parses, every shell script passes `bash -n`, and the Python scripts compile and pass ruff.
- **Spikes:** the bpy script ran on the VPS; the viewer was checked in Chrome. Not yet checked on a real iPhone or Android phone.
- **Code review:** `/code-review` ran twice. The first pass on the scripts and deploy files had 10 findings, all fixed. The second pass on everything after commit `55ed406` had 7 findings: 4 fixed (daily-check pause loop, alert ARN guard, a missing `fixtures/` folder, unmatched manual arguments in the replay hook), 1 judged not a bug (the Blender Job template's image tags are substituted by the runner contract), 1 skipped (the usage-log hook writes git blobs each turn; `git gc` prunes them), and 1 (mutation testing) answered by the next line.
- **Mutation testing:** `mutmut` on the hook scripts made 242 mutants. 155 were killed and 54 survived: 31 in `replay_on_prompt_change.py`, mostly in its messages and in the uv-missing and no-tests branches, and 23 in `traceability.py`. 33 in `guard_secrets.py` show "no tests", because its tests run it as a subprocess, which the mutator cannot see. Surviving mutants are reported here, not hidden. The two deploy scripts (`ewaste-daily-check`, `blender-job-s3`) have no tests yet.

## Tokens

Counted from the session's own transcripts on 2026-11-09 at 11:36 UTC, before the final review and commit. Each assistant message is counted once. "Cache read" is the conversation context re-read on every model call, billed at a fraction of the input price, so most of the total is re-reading, not new text.

| Who | Transcripts | Model calls | Input | Cache write | Cache read | Output | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Main thread | 1 | 236 | 904 | 1,831,229 | 86,406,278 | 334,197 | 88,572,608 |
| Research agents (15) | 15 | 1,625 | 3,256 | 5,149,578 | 344,174,926 | 1,868,853 | 351,196,613 |
| Workflow 1 | 51 | 1,196 | 2,394 | 7,299,782 | 161,060,594 | 1,923,953 | 170,286,723 |
| Workflow 2 | 50 | 1,680 | 3,364 | 8,231,064 | 279,777,582 | 2,361,620 | 290,373,630 |
| **All** | **117** | **4,737** | **9,918** | **22,511,653** | **871,419,380** | **6,488,623** | **900,429,574** |

In short:

- **About 900 million tokens processed** in total, 97% of them cache reads.
- **About 29 million new tokens:** input, cache writes and output together (9,918 + 22,511,653 + 6,488,623 = 29,010,194).
- **About 6.5 million tokens written** by the models (output).

The harness's own per-agent counters, which leave out cache reads, add up to 23.9 million subagent tokens: 3.48 M for research round 1, 1.83 M for round 2, 8.73 M for workflow 1 and 9.88 M for workflow 2.

The main thread ran on Opus 5.5 for 217 calls, Fable 5.1 for 15 and Opus 5 for 2, after model switches during the session.

## What this would cost on the pay-as-you-go API

The session ran on a subscription, so none of this was billed per token. This is an estimate of what the same usage would cost at the Anthropic API list prices, computed from the token table above on 2026-11-09.

Prices used for Claude Opus 5.5, per million tokens (from the `claude-api` skill's model table and its prompt-caching notes):

| Token type | Price per MTok |
|---|---:|
| Input | $4.00 |
| Cache write, 5-minute TTL (1.25× input) | $5.00 |
| Cache write, 1-hour TTL (2× input) | $8.00 |
| Cache read (0.05× input) | $0.20 |
| Output | $20.00 |

| Who | Input | Cache write | Cache read | Output | Total |
|---|---:|---:|---:|---:|---:|
| Main thread | $0.00 | $9.16 – $14.65 | $17.28 | $6.68 | $33 – $39 |
| Research agents (15) | $0.01 | $25.75 – $41.20 | $68.83 | $37.38 | $132 – $147 |
| Workflow 1 | $0.01 | $36.50 – $58.40 | $32.21 | $38.48 | $107 – $129 |
| Workflow 2 | $0.01 | $41.16 – $65.85 | $55.96 | $47.23 | $144 – $169 |
| **All** | **$0.04** | **$112.56 – $180.09** | **$174.28** | **$129.77** | **$417 – $484** |

In short:

- **About $417 to $484** at list prices, so roughly **$450**.
- The range exists because the transcripts record cache writes as one number. The low end prices every cache write at the 5-minute rate and the high end at the 1-hour rate. The real figure sits between them.
- **Output is 27–31% of the cost** (6.5 million tokens), **cache reads 36–42%** (871 million tokens at one twentieth of the input price), and **cache writes 27–37%**. Plain input is negligible.
- Without caching, the same 871 million cache-read tokens would have cost $3,485 at the $4.00 input price. Caching saved about $3,300.

What the estimate leaves out:

- The 15 main-thread calls that ran on Fable 5.1 are priced at the Opus 5.5 rates. Fable 5.1 lists at $10 / $50 per MTok, so the real total is slightly higher.
- Web search and web fetch calls made by the research agents may carry their own per-use fees. They are not included.
- Tokens spent after 11:36 UTC on 2026-11-09 (the final review, commit and this section) are not counted.
- Prices are the list prices in the skill's cached model table (dated 2026-10-06). Check the current price page before quoting this number outside the team.

## What this means for the Kiroween write-up

Say plainly that the research, contracts, steering, hooks, example data, spikes and deploy starters were prepared with Claude Code before the build, and that Claude Code also built part of the product (next section). The parts built in Kiro are specified in `docs/kiro-inputs/`; `docs/submission/README.md` ("Who builds with what") lists which is which. The Kiro usage log (`docs/kiro/usage-log.md`, written by the `usage-log` hook) records the Kiro part once that building starts. The hackathon's credits FAQ says work done through another harness does not count as using Kiro, so nothing in this file counts towards the Kiro criterion.

## Product code built with Claude Code

Not included in the token counts above.

- **2026-11-20, the backend skeleton (`backend/`).** The Django project, the `Job` and `Artifact` models, the django-fsm state machine, one Celery chain per segment, nine stand-in stages, the HTTP API, the demo-drive job and the category-template matcher: slice step 1 of `docs/kiro-inputs/SLICE.md`. One Claude Code session, no subagents. Checks: the pytest suite (three Hypothesis properties among its tests), ruff, pyright, mutation tests, and the VM's own `deploy/vm/ewaste-daily-check` driven against a local server until the demo job reached `ready`.
- **2026-11-20, the Blender worker (`blender/`).** `worker.py` and `scene_rules.py` from `docs/kiro-inputs/bpy-worker.md`, starting from the second spike. Same session, no subagents. Checks: 30 tests of the rules (Hypothesis properties for the envelope and the explode vectors) and 17 bake tests with Blender 5.2.3 on the VPS; the worker reproduces the steps, cameras, boxes and explode vectors of the hand-written example manifest. One bug the bake tests caught: an imported asset ignored the plan's rotation.
- **2026-11-20, the big build session.** One Claude Code session orchestrated subagents, each in its own git worktree, and merged their branches. Tests and builds ran on a homelab machine over ssh while the laptop was on battery.

  | Agent | Model | Built | Subagent tokens |
  |---|---|---|---|
  | Model layer and Detector | Opus | `backend/agents/llm/`, `agents/detector/`, `seed_fixture` | 470,987 |
  | Web client | Opus | `web/`: demo flow, progress, pauses, 3D manual, AR links | 354,210 |
  | Upload, storage, media | Opus | `jobs/storage.py`, `jobs/housekeeping.py`, `agents/media/`, upload API | 402,515 |
  | Teardown | Opus | `backend/agents/teardown/`, the iFixit record reader | 322,828 |
  | Manual and Modeler | Opus | `backend/agents/manual/`, `agents/modeler/` | 407,880 |
  | Client upload path | Opus | consent, capture, upload and delete screens | 235,369 |
  | Three reviewers | Opus | read-only reviews: model layer and stages; jobs, storage and media; web client. 36 findings | 731,220 |

  These numbers are the totals each subagent reported; the orchestrating session and the three fix agents that followed are not in them. The reviewers found two serious defects (guide text quoted in an error message; an uploaded video that could be swapped after its size check), which were fixed before the code was pushed. No model stage has made a live call: every model answer in the demo is a seeded fixture, a hand-written example.

- **2026-11-21 and 22, the night after the call with Chris.** One Claude Code session (Fable 5.2), with the owner asleep for most of it.

  | Who | Model | Did | Subagent tokens |
  |---|---|---|---|
  | The session itself | Fable 5.2 | The 3D manual after Chris's remarks (`web/src/viewer/`), the demo scene's walls, screws and label, the explode rule, `blender/prepare_asset.py`, the start screen's picture, the notes of the call and `docs/kiro-inputs/REBUILD.md` | not counted |
  | Builder, in its own git worktree | Fable 5.2 | The bpy worker stage: `backend/agents/bpy_worker/` with the `local` and `podman` runners, files in S3, `files` in the status document | 637,516 |
  | Reviewer of the builder's branch | Fable 5.2 | Read-only: 10 findings, none critical or high; the builder fixed 8, test first, and 2 are listed as known gaps | 280,407 |
  | Reviewer of the viewer and scene changes | Fable 5.2 | Read-only: 12 findings, 2 of them medium; 11 fixed by the session, 1 left and written down | 262,615 |
  | Higgsfield agent | Fable 5.2 | Through the Higgsfield connector: two tool models and three pictures for 4.5 credits, and notes on how to use the service | 281,033 |
  | Page reader | Fable 5.2 | Read Higgsfield's Terms of Use for what may be done with a generated asset; the session checked the quotes on the page itself | 100,088 |

  Checks: every suite after each merge, 57 bake tests with Blender 5.2.3 on the VPS, and screenshots of every step of the manual from a headless Chrome at a phone's size, looked at one by one. One thing went wrong on the way: the builder ran mutation tests on the laptop, where mutmut's forked children crash on macOS; the run was stopped and its numbers thrown away, and the one valid run (on Linux, before the review fixes) left 75 of 543 mutants alive, which nobody has looked at. Nothing here called a model of the product: the demo still replays seeded, hand-written answers. None of it counts as Kiro use.
