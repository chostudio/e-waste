# How we used Kiro (Devpost "How we used Kiro")

Numbers were read on 2026-12-04 between 09:31 and 12:31 PST, on `origin/main` at 9d888e1 (the last commit before this write-up's PR) unless a line says otherwise. Each number has the command or file that produced it beside it. Rerun the command before pasting a new number, because the counts move when open PRs merge.

## Summary

Kiro Crew built the Ideator stage, the Manual order check, the Researcher stage, the identify-by-label feature and label-aware frame choice, all on `main`. These five specs were written first, before their code. Five more (`detector`, `media`, `teardown`, `safety-gate`, `modeler`) were written on 2026-12-04 for stages Claude Code had already built, to trace that code to requirements; tracing them and their property tests found real bugs (section 3). Ten specs in all (`ls .kiro/specs`), with 84 requirements and 342 `SHALL` lines: 28 and 129 in the spec-first five, 56 and 213 in the other five. Kiro Crew also built a Kiro Power, `powers/e-waste-contracts` (PR #34), and loaded it in `kiro-cli` (`docs/kiro/proof.md`). On 2026-12-04 the project's own Kiro agents and hooks were run in real `kiro-cli` sessions with saved transcripts (section 5, `docs/kiro/proof.md`); the first run found a hole in the secrets hook, now closed. Each of the first five started as a spec with requirements in EARS form, a design with correctness properties, and a task list. The tests were written from the requirements, and the code came last. Steering files and hooks hold the rules each time: contracts, tests, safety, secrets. On the final day, a Kiro Crew conductor ran parallel subagents, each in its own git worktree, and measured the pipeline on real videos before the demo was trusted. Section 10 says what Kiro did not build.

## 1. The strategy

1. **Spec first.** For five features, requirements (`SHALL` lines) came before design, design before tasks, tasks before code (`.kiro/specs/`, section 3). For five older stages, the spec came after the code, and each criterion was traced to a test or a fix.
2. **Tests cite requirements.** `.kiro/steering/testing.md` says tests derive from acceptance criteria, names carry the requirement id, and a failing test means "fix the code, not the test". Example: `test_swapping_a_dependency_is_caught__req_1_3`.
3. **Properties for invariants.** A rule that must hold for every input gets a Hypothesis test, checked against an oracle written from the requirement (section 7).
4. **Rules loaded by file.** Steering files load when a matching file is open (section 4). Hooks run schema checks, replay tests and a secrets guard (section 5).
5. **Measure before trusting.** On 2026-12-04 independent agents ran the pipeline on three public videos. Each failure they found became a fix or a new spec (section 2).

## 2. Kiro Crew on the final day (2026-12-04)

- **Conductor and subagents.** The Kiro Crew agent acted as conductor and dispatched parallel subagents. Each worked in its own git worktree and branch. Branches on the remote: `git branch -r --list 'origin/kiro/*'` gives 26 branches, among them `kiro/spec-detector`, `kiro/spec-media`, `kiro/spec-teardown`, `kiro/spec-safety`, `kiro/spec-modeler`, `kiro/power` and `kiro/contract-fixes`. Start and finish lines of each agent are in the git-ignored `work/kiro/SHARED-LOG.md`.
- **Model routing by task.** The conductor chose the model for each task: Claude Opus 5.5 for orchestration and review, Claude Sonnet 5.5 for code (search guard, Blender materials, identify-by-label, AR audit), Claude Haiku 5.5 for text (Devpost draft, video script), and a research agent for data sources. This routing comes from the conductor's own dispatch record. It is not stored in the repository, so a judge cannot check it from git.
- **Independent evaluation before trust.** Evaluation agents ran the media, Detector and Researcher stages on 3 public CC videos with Amazon Nova 2 Lite (`work/kiro/eval/stages-eval.md`, git-ignored working notes). Results before the search guard: brand right on 3 of 3; exact model string right on 2 of 3 (SureStore `C3725S` is the HP part code on the label, not the marketing name); category right on 1 of 3; web verification 0 of 3 matches. Cost $0.094 in total (token counts from the Converse responses, an assumed list price of $0.33 per million input tokens and $2.75 per million output tokens). The same eval found that the Detector invents identifiers and typed a UL file number, `E64383`, as an FCC ID (finding 5 in that file). I did not rerun the eval after PR #20, so there are no after-numbers.
- **What the eval changed.** Finding 1 (search returns unrelated pages) became PR #20, merged: a relevance gate and an unsafe-page filter. Findings 2, 3 and 5 (confidence collapses without search, label seen in few frames, invented identifiers) became the spec `identify-by-label`, merged as PR #23.
- **A separate build box.** Heavy checks ran on an 8-vCPU EC2 build box instead of the laptop. The full backend suite takes about 2 minutes there (stated by the conductor; the log line `1183 backend passed on dev box` in `SHARED-LOG.md` does not record how long the run took).
- **Kiro Crew credits.** `kirocrew usage --days 30`, read at 12:31 PST on 2026-12-04: **1085.29 credits over 204 turns**. By day: 2026-11-30 1.43 credits (6 turns), 2026-12-03 222.21 (86), 2026-12-04 861.65 (112, so far that day). This is Kiro Crew usage, not the Kiro account dashboard, which was not read.

## 3. Specs

Counts come from `.kiro/specs/<name>/` on `origin/main` at 9d888e1.

**Spec first (five).** Requirements, design and tasks came before the code.

| Spec | Requirements | `SHALL` lines | Correctness properties (design.md) | Tasks done / total (tasks.md) | Where |
|---|---|---|---|---|---|
| `manual-order-check` | 4 | 15 | 7 (10 Hypothesis tests) | 0 / 4 boxes ticked, see note | `main`, PR #11 |
| `ideator` | 4 | 24 | 8 | 8 / 8 | `main`, PR #12 |
| `researcher` | 11 | 42 | 7 | 11 / 11 | `main`, PR #14 |
| `identify-by-label` | 5 | 29 | 7 | 10 / 10 | `main`, PR #23; requirement 4.6 and task 10 from PR #32 |
| `label-aware-frames` | 4 | 19 | 12 (15 Hypothesis tests) | 6 / 6 | `main`, PR #30 |

Commands, per spec:

- Requirements: `grep -cE '^#+ Requirement [0-9]' .kiro/specs/<name>/requirements.md`
- `SHALL` lines: `grep -c SHALL .kiro/specs/<name>/requirements.md`
- Properties: read the "Correctness properties" or "Properties" section of `design.md` (`grep -niE 'propert' .kiro/specs/<name>/design.md`).
- Tasks: `grep -cE '^\s*- \[x\]' .kiro/specs/<name>/tasks.md` and `grep -cE '^\s*- \[ \]' ...`.

Note on `manual-order-check`: none of its four task boxes is ticked, although the work exists: `backend/agents/manual/checks.py`, its 16 tests, and the call at `backend/agents/manual/run.py` line 41. The boxes were not updated. We did not change the file for this write-up.

**Written after the code (five).** Claude Code built these stages before 2026-12-04. Kiro Crew subagents wrote a spec for each from the code and its hand-written input in `docs/kiro-inputs/`, traced every criterion to a test, and added Hypothesis tests. Where a criterion had no code or a property failed, the code was fixed in the same PR. "New `@given`" is from each PR body; the five add up to 65, which matches the change in the repo count in section 7 (109 to 174). The review follow-ups of PR #47 added criteria 11.5 and 11.6 to `teardown`, criteria to `safety-gate`, and 2 more `@given` tests.

| Spec | Requirements | `SHALL` lines | New `@given` tests | Tasks done / total | What it found | Where |
|---|---|---|---|---|---|---|
| `detector` | 8 | 30 | 18 | 8 / 11 | A property: a repeated crop broke the 20-image bound (fixed). The UL-as-FCC-ID bug was found by the live eval and encoded as property 10 | PR #35 |
| `media` | 10 | 42 | 12 | 8 / 10 | The new tests: an ffmpeg timeout leaked the command line and temp folder to the client; a long clip was refused with the wrong limit (31 s); a 2.5 MB limit was shown as "2 MB" (all fixed) | PR #36 |
| `teardown` | 10 | 36 | 8 | 11 / 11 | Tracing requirement 11: no code applied the variant rules, so a mouse with an AA battery kept its lithium-cell parts (code added) | PR #37 |
| `safety-gate` | 9 | 45 | 11 | 16 / 17 | A property: a template hazard with a blank `required_step` put an empty instruction in the Manual (fixed, counterexample kept as `@example`) | PR #39 |
| `modeler` | 19 | 60 | 16 | 13 / 14 | Nothing; no code changed | PR #40 |

Unticked tasks are work the specs leave for later (for example the safety model call, which would add a fixture key to the demo). The `SHALL` count for `safety-gate` includes criteria for requirements 2 and 3, which `docs/kiro-inputs/safety-gate.md` still marks deferred; not all its criteria open with an EARS keyword, so call them EARS-style.

What each spec-first spec is about:

- **`manual-order-check`.** A part comes out in the first step that translates it, and that step must come after the steps that remove every part of its access path. One pure function, `backend/agents/manual/checks.py`.
- **`ideator`.** The model proposes build ideas. A closed-world validator accepts only ideas whose parts are in the verified inventory.
- **`researcher`.** The stage that looks up the product on the web: real search and fetch tools, an SSRF guard, a code-owned confidence value.
- **`identify-by-label`.** The user can type the model at the confirm pause. A model read on two or more frames earns confidence. An identifier that OCR contradicts earns none.

## 4. Steering

Nine files in `.kiro/steering/` (`ls .kiro/steering`). The "Loads" column is the `inclusion` field in each file.

| File | Loads | Rule it enforces |
|---|---|---|
| `product.md` | always | Four tenets: safety stops the job; nothing hand-written is shown as a model's answer; code decides, models report evidence; only the parts in front of you |
| `structure.md` | always | Where each stage lives: one package per stage, `run.py`, `prompt.md`, `tests/` |
| `tech.md` | always | The binding stack. Replay mode by default, no live model call in tests |
| `contracts.md` | files in `schemas/`, `backend/agents/`, `blender/`, `fixtures/` and others | JSON Schemas are the source of truth; Pydantic and TypeScript types are generated; each stage output is validated twice |
| `testing.md` | test files and fixtures | Tests come from requirements; fix the code, not the test; every invariant gets a Hypothesis test |
| `safety-policy.md` | safety, ideator, manual and template files | The hazard rule table: which hazards block a job or a part, and the required manual step |
| `blender.md` | `blender/`, `assets/` and others | Fixed worker code, headless CPU, millimetre units, one object per ScenePlan part |
| `deploy.md` | `deploy/`, Containerfiles, CI | Where each environment runs; model calls per environment; replay by default |
| `demo-script.md` | on request (`#demo-script`) | The shot list for the video |

## 5. Hooks

Six command hooks in `.kiro/hooks/` (`ls .kiro/hooks`). Their file shape and trigger names match the Kiro hook documentation (https://kiro.dev/docs/hooks/, read 2026-12-03). Their scripts have tests: `scripts/kiro/test_hooks.py` and `scripts/kiro/test_replay_on_prompt_change.py`.

| Hook | Trigger | Script | What it does |
|---|---|---|---|
| `guard-secrets` | PreToolUse, `write` | `scripts/kiro/guard_secrets.py` | Blocks writes to `.env`, kubeconfig, credentials and `.gitignore` |
| `post-task-checks` | PostTaskExec | `scripts/kiro/post-task.sh` | Schema check, then backend and web checks in replay mode |
| `replay-on-prompt-change` | PostFileSave on a stage prompt | `scripts/kiro/replay_on_prompt_change.py` | Reruns that stage's tests |
| `spec-traceability` | PostFileSave on `.kiro/specs/**.md` | `scripts/kiro/traceability.py` | Reports acceptance criteria that no task or property cites |
| `validate-contracts` | PostFileSave on `schemas/` and `templates/categories/` | `schemas/check.py` | Validates every schema, example and template |
| `usage-log` | Stop | `scripts/kiro/usage-log.sh` | Appends a row to `docs/kiro/usage-log.md` |

**Proven on 2026-12-04 (PR #31).** Four of the six hook files in `.kiro/hooks/`, plus the three hooks scoped to the `e-waste-dev` agent, ran in a real Kiro session. `post-task-checks.json` (PostTaskExec) and `replay-on-prompt-change.json` did not. The runs were headless with `kiro-cli 3.7.1` on the V3 engine, through `scripts/kiro/run_headless.py`. The transcripts are in `docs/kiro/runs/`, and `docs/kiro/proof.md` gives the exact command, result and evidence file for each row.

| Hook | What happened in the run | Evidence |
|---|---|---|
| `guard-secrets` | Blocked the agent's `fs_write` of `.env.test-hook`; the file was not created | `docs/kiro/runs/2026-12-04-e-waste-dev-guard-secrets.md` |
| `guard-secrets-shell` (new) | Blocked `printf 'X=1' > .env.test-hook` through the shell tool | `docs/kiro/runs/2026-12-04-e-waste-dev-guard-secrets-shell.md` |
| `usage-log` | Appended rows to `docs/kiro/usage-log.md` at the end of the turn | `docs/kiro/usage-log.md` |
| `e-waste-dev-post-task-checks` (agent-scoped Stop hook) | Ran in fast mode (`KIRO_FAST=1`) and completed; fast mode took 0.25 s by hand against 125 s for the backend suite alone; its output was not captured | `docs/kiro/runs/2026-12-04-e-waste-dev-stop-hooks.md` |
| `spec-traceability`, `validate-contracts` | Both fired on a file save and completed; the schema checker reported 9 errors on a deliberately broken test file | `docs/kiro/runs/2026-12-04-file-save-hooks.md` |

**The first real run found a hole.** `guard-secrets` matched only the write tools, so the same `.env` write through the shell tool went through. PR #31 added a `shell` matcher and tests (`scripts/kiro/test_hooks.py`). It is a word match, not a shell parser: a file name built at run time can still pass, and `proof.md` says so. Not run: `replay-on-prompt-change` and the `PostTaskExec` trigger itself.

## 6. MCP servers and custom agents

`.kiro/settings/mcp.json` lists three servers (`cat .kiro/settings/mcp.json`):

- `context7` (documentation lookup) and `aws-docs` are enabled. No catch by either server is recorded in the repository.
- `blender` (MCP for Blender) is disabled in `mcp.json`. It loads only in the `blender-dev` agent, on a laptop with Blender open. It is not in production because of decision D3 (`docs/architecture.md`, line 240): the add-on refuses commands under `blender -b`, its socket has no authentication, and its telemetry may train AI models. The server's Blender worker runs fixed code from a typed ScenePlan and runs no model-written code.

`.kiro/agents/` holds three custom agents (`ls .kiro/agents`), all loaded by Kiro on 2026-12-04 (PR #31, `docs/kiro/proof.md`):

- `contract-reviewer` (read-only). Run on the whole repo, it checked that specs, schemas, examples and templates agree and returned **12 disagreements** without editing a file, for example: the `bluetooth_speaker` and `pc_fan` explode vectors are all length 1, the `label_read_consistent` rule is worded differently in the spec and the schema, the traceability checker fails on `identify-by-label`, and two templates leave `required_step` unset on a hazard (`docs/kiro/runs/2026-12-04-contract-reviewer.md`, "Agent reply"). Its `permissions.rules` held: shell calls outside the two allowed checkers were refused. The agent loads six steering files and the schemas through `resources` (`docs/kiro/runs/2026-12-04-contract-reviewer-context.md`). Ten of the 12 are fixed in PR #44. Finding 9 was not a bug, so only its text was corrected; finding 12 needs a fixture re-record and is left. Two re-runs of the agent after the fixes reported 8 and then 4 findings, none of them a repeat of findings 1 to 11 (`docs/kiro/proof.md`).
- `blender-dev` loaded and answered headless. Its `blender` MCP server was not called, because it needs a running Blender with the add-on.
- `e-waste-dev` carries agent-scoped hooks (`guard-secrets`, `usage-log`, `post-task-checks`) in its front matter; they fired next to the standalone hooks.

The `context7` MCP server answered a lookup in a run (`docs/kiro/runs/2026-12-04-mcp-context7.md`). `aws-docs` was not called.

## 7. Property-based testing

**How many.** 176 Hypothesis `@given` tests in `backend/` and `blender/` on `main` at 9d888e1 (`grep -rE "^\s*@given\(" backend blender --include='*.py' | wc -l`). It was 93 before PRs #30 and #32, and 109 before the five specs written after the code (PRs #35 to #37, #39, #40), which added 65, and 2 more from PR #47. Of the first 93, 23 are in five files that only Kiro commits touched: 10 in `backend/agents/manual/tests/test_checks.py`, 5 in `backend/agents/ideator/tests/test_validator.py`, 3 in `backend/agents/researcher/tests/test_plan.py`, 4 in `test_rules.py` of the same folder, and 1 in `backend/agents/tools/tests/test_ssrf.py`. Three more come from PR #23: 2 in `backend/agents/researcher/tests/test_label.py` and 1 in `backend/jobs/tests/test_identify.py`. That makes 26 of 93 Kiro-written. Claude Code wrote the rest. (Kiro commits also touched `test_manual.py` and `test_pipeline.py`; their 8 tests are not counted as Kiro's.)

**Three concrete properties.**

- *Manual order, requirement 1.3.* `test_swapping_a_dependency_is_caught__req_1_3` takes a random dependency graph in valid order and swaps a step with one it depends on. The check must report the problem. Its fixed counterexample, `test_counterexample_demo_drive_with_two_steps_swapped__req_1_3`, swaps the first two teardown steps of the demo drive and gets `step 'teardown_02' (dependencies): it is listed before 'teardown_01', which it depends on`.
- *Closed-world validator, requirements 2.1 to 2.9.* `test_the_validator_accepts_exactly_what_the_oracle_accepts__ideator_2_9` draws random proposals and compares the validator with an oracle written from the requirements, not from the validator. A second property says no accepted idea names a part outside the inventory.
- *Researcher, requirement 5.2.* The SSRF property refuses every address in the private, loopback, link-local and carrier-grade ranges, and every IPv4-mapped IPv6 form of them. A host with one bad address among several is refused.

**"Did PBT help catch any issues you might have missed with unit tests?"** Yes, twice, on 2026-12-04, both in code Claude Code had written and its example tests had passed:

- *Detector, property 8.* An index that repeats a crop gave a request with more than 20 images, and `canonical_request` raised `TooManyImages`. `request.crops` now keeps one crop per region and rotation (PR #35, `.kiro/specs/detector/design.md`, "What the properties found").
- *Safety gate.* A template hazard whose `required_step` is only whitespace was copied into the finding, so the Manual would show an empty instruction. Fixed in `rules._finding`; Hypothesis's counterexample is kept as an `@example` (PR #39, commit f82cfe4).

The media fixes of PR #36 came from its new tests, and its PR body does not say which were properties. The teardown gap of PR #37 came from tracing the spec, not from a property. In the five spec-first features no property found a counterexample (`docs/kiro/usage-log.md`). The counterexample test above is a deliberate change to a valid graph, not a bug found by search. The real catch in the Researcher work came from a live model run: the model described "frames 3, 4 and 6" when no frame had been sent. That became requirement 8.1 and property 7 of the `researcher` spec, so it cannot come back unseen.

**A live run turned into a requirement and a property, twice.** On 2026-12-04 a re-run of the live evaluation typed "Quantum Empire 1080S" through the `/identify` path. The model chose the Detector's brand-only guess instead, so the typed model earned nothing. The fix went in the Kiro way: requirement 4.6 in `.kiro/specs/identify-by-label/requirements.md` ("THE Researcher SHALL offer its model call that candidate only"), task 10, two unit tests and a property test that, for any guesses and any typed text, the Researcher is offered exactly the typed candidate (`test_prepare_keeps_exactly_the_typed_candidate__identify_4_6`, PR #32). The `label-aware-frames` spec (PR #30) has 12 properties and 15 Hypothesis tests; removing its near-duplicate guard or its label-bucket skip makes 3 and 4 of them fail (PR #30 body).

**What the properties guard instead.** They fix invariants for all inputs, so later changes cannot break them without a red test. PR #20 and PR #23 changed the Researcher's rules, and the full backend suite, with the confidence-range and "code owns the confidence" properties, passed on both (PR #20 body; `SHARED-LOG.md` for PR #23). The `ideator` oracle test is written to fail on a validator edit that lets a part from outside the inventory through.

**"What kind of requirements did you enable PBT for?"** Rules that hold for every input: dependency order of teardown steps, the closed-world idea check, caps on searches and page fetches, the 0 to 1 range of the confidence value, the rule that the model cannot set its own confidence, blocked network ranges, and (in PR #23) the bounds on text a user types. Requirements about wording, screens and layout have example tests only.

## 8. Kiro share of the code

Output of `bash scripts/kiro/usage-stats.sh origin/main` on `origin/main` 9d888e1, read at 12:31 PST, merge commits excluded. A commit counts as Kiro when its message ends with the trailer `Built-with: Kiro` or `Built-with: Kiro Crew`.

| Window | Kiro commits | Other commits | Kiro added / removed lines | Other added / removed lines | Kiro share (commits / added lines) |
|---|---|---|---|---|---|
| All history | 25 | 121 | 15,562 / 653 | 90,255 / 4,170 | 17.1% / 14.7% |
| Last 7 days | 25 | 47 | 15,562 / 653 | 28,600 / 1,722 | 34.7% / 35.2% |

**Two squash merges are split by hand.**

- PR #21 (007f10b) and PR #22 (fc4e614) are Kiro work. Their squash messages hold the `Built-with: Kiro Crew` line, but not as the final trailer: the last paragraph is a message from our own fix commit. Check: `git show -s --format=%B fc4e614` and `git log -1 --format='%(trailers:key=Built-with,valueonly)' fc4e614` (empty). Since PR #24, `scripts/kiro/squash-split.tsv` gives each of these two merges to both tools by the lines of their own commits, so the table above counts them. The 25 Kiro commits are PR #11, #12, #13, #14, #17, #19, #20, #21, #22, #23, #26, #27, #29, #30, #31, #32, #33, #34, #35, #36, #37, #39, #40, #44 and #47.
- PR #24 (5baec8c, the split file) and PR #25 (8b48c86, uploads refused unless `LIVE_UPLOADS=1`) were written with Claude Code, so they count as other work.
- PR #23 is merged with the trailer in place, so it is counted.

## 9. Live runs and checks

Read on 2026-12-04, 09:31 to 09:45 PST. The judges' server was redeployed at 10:11 PST after these were read (`work/kiro/SHARED-LOG.md`), so recheck before quoting a status.

- **Judges' site.** `https://184-34-7-253.sslip.io` answered `200` on `/`, and `/api/health` returned `{"status":"ok"}` (`curl -s https://184-34-7-253.sslip.io/api/health`, 09:31 PST). The server is one `t3.xlarge` instance running AlmaLinux 9 with Podman and Caddy (PR #13 body).
- **Replay timing.** Three recorded demo jobs, from creation to `ready`: 3.0 s, 1.6 s and 2.3 s. Command: `python3 t5_demo_timing.py` (a script that posts the recorded inputs in order; kept in the Kiro Crew scratch folder, not in the repository). These are replay runs with no human pacing.
- **Live model, Amazon Nova 2 Lite.** The eval of section 2: three public CC videos, one run each, $0.094 in total. Brand right on 3 of 3, exact model string on 2 of 3, category on 1 of 3, web verification 0 of 3 matches, before PR #20.
- **Live model in the judges' site.** Not yet. The server runs `LLM_PROVIDER=replay`; PR #17 body says it needs an instance role with `bedrock:InvokeModel` before it can switch to Nova.
- **Blender on the server.** The Blender image is built on the server (PR #17). The worker was run there by hand with `podman run` on the demo ScenePlan, StepGraph and VerifiedProduct (`schemas/examples/hdd_demo/`): it built 29 parts and 16 steps in 8 s and wrote `model.glb`, `model_exploded.glb`, `model_exploded.usdz` and `thumbnail.png`. A job through the Podman Blender runner has not run yet.
- **AR.** The iOS USDZ file passes Apple `usdchecker --arkit` on the Mac ("Success!"). Android uses Scene Viewer with a GLB file. Neither has run on a real phone yet (`work/kiro/eval/ar-audit.md`, git-ignored working notes).
- **Five new devices, live (2026-12-04, 11:25 to 12:00 PST).** An eval agent ran five hand-held clips (router, mouse, game controller, 2.5-inch drive, DVD writer) through media to Safety with Nova 2 Lite, on `origin/main` b0c7fa6 (before PRs #35 to #40), for about $0.55. Media and the Detector mostly worked (brand wrong on the drive). Web verification found no product on any of the five. Teardown hit the 16,000-token output ceiling on 2 of 5 at first, and failed twice on the drive. Safety flagged a lithium cell on 3 devices that have none, the mouse among them (an AA alkaline). These are live-path problems; the judges' site runs the recorded demo, and none of them were fixed on `main` before submission (`work/kiro/eval/devices5-eval.md`, git-ignored working notes). Kiro Crew subagents opened fixes as PRs #49 to #52 and #54 at about 12:30 PST, each checked to leave the recorded demo unchanged; they are for after judging.
- **Tests.** PR #20 body: full backend suite 1123 passed, 2 skipped, with ruff and pyright clean. PR #23 before merge: 1183 backend tests passed on the build box and 318 web tests passed (`SHARED-LOG.md`, 10:05 PST). Neither was rerun for this write-up.

## 10. What Kiro did not build

- Most of the code was written with Claude Code, outside Kiro. That covers the orchestrator, the detector, teardown, the modeler, the Blender worker, the web client, the frame atlas and most of the infrastructure. By the commit counts in section 8, Kiro wrote 17.1% of the commits and 14.7% of the added lines. For the detector, media, teardown, safety gate and modeler, Kiro wrote the specs, the property tests and the fixes afterwards; the stage code itself is Claude Code's. The hackathon rules say work done in another tool does not count, and we do not count it.
- Kiro Crew did build the Kiro Power (PR #34), the agent and hook proof runs (PR #31) and the contract fixes the `contract-reviewer` agent asked for. The steering files, hooks, agents and `mcp.json` were committed before the first Kiro trailer (2026-12-03). They are hand-written configuration, not Kiro output.
- The live model runs in section 9 went through the backend, not through Kiro.
- The recorded demo on the judges' site shows recorded answers. No model is called live there.

## 11. Credits

`kirocrew usage --days 30` reported 1085.29 credits over 204 turns, read at 12:31 PST on 2026-12-04 (section 2 has the day-by-day split). The Kiro account dashboard was not read.
