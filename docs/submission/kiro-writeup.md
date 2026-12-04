# How we used Kiro (Devpost "How we used Kiro")

Numbers were read on 2026-12-04 between 09:31 and 10:35 PST, on `origin/main` at d7ecdc1 unless a line says otherwise. Each number has the command or file that produced it beside it. Rerun the command before pasting a new number, because the counts move when open PRs merge.

## Summary

Kiro Crew built the Ideator stage, the Manual order check, the Researcher stage and the identify-by-label feature, all on `main`. Each started as a spec with requirements in EARS form, a design with correctness properties, and a task list. The tests were written from the requirements, and the code came last. Steering files and hooks hold the rules each time: contracts, tests, safety, secrets. On the final day, a Kiro Crew conductor ran parallel subagents, each in its own git worktree, and measured the pipeline on real videos before the demo was trusted. Section 10 says what Kiro did not build.

## 1. The strategy

1. **Spec first.** For four features, requirements (`SHALL` lines) came before design, design before tasks, tasks before code (`.kiro/specs/`, section 3).
2. **Tests cite requirements.** `.kiro/steering/testing.md` says tests derive from acceptance criteria, names carry the requirement id, and a failing test means "fix the code, not the test". Example: `test_swapping_a_dependency_is_caught__req_1_3`.
3. **Properties for invariants.** A rule that must hold for every input gets a Hypothesis test, checked against an oracle written from the requirement (section 7).
4. **Rules loaded by file.** Steering files load when a matching file is open (section 4). Hooks run schema checks, replay tests and a secrets guard (section 5).
5. **Measure before trusting.** On 2026-12-04 independent agents ran the pipeline on three public videos. Each failure they found became a fix or a new spec (section 2).

## 2. Kiro Crew on the final day (2026-12-04)

- **Conductor and subagents.** The Kiro Crew agent acted as conductor and dispatched parallel subagents. Each worked in its own git worktree and branch. Branches on the remote: `git branch -r --list 'origin/kiro/*'` gives `kiro/ar`, `kiro/blender-look`, `kiro/identify`, `kiro/search-guard`, `kiro/submission`, `kiro/vm-live`. Start and finish lines of each agent are in the git-ignored `work/kiro/SHARED-LOG.md`.
- **Model routing by task.** The conductor chose the model for each task: Claude Opus 5.5 for orchestration and review, Claude Sonnet 5.5 for code (search guard, Blender materials, identify-by-label, AR audit), Claude Haiku 5.5 for text (Devpost draft, video script), and a research agent for data sources. This routing comes from the conductor's own dispatch record. It is not stored in the repository, so a judge cannot check it from git.
- **Independent evaluation before trust.** Evaluation agents ran the media, Detector and Researcher stages on 3 public CC videos with Amazon Nova 2 Lite (`work/kiro/eval/stages-eval.md`, git-ignored working notes). Results before the search guard: brand right on 3 of 3; exact model string right on 2 of 3 (SureStore `C3725S` is the HP part code on the label, not the marketing name); category right on 1 of 3; web verification 0 of 3 matches. Cost $0.094 in total (token counts from the Converse responses, an assumed list price of $0.33 per million input tokens and $2.75 per million output tokens). The same eval found that the Detector invents identifiers (finding 5 in that file). I did not rerun the eval after PR #20, so there are no after-numbers.
- **What the eval changed.** Finding 1 (search returns unrelated pages) became PR #20, merged: a relevance gate and an unsafe-page filter. Findings 2, 3 and 5 (confidence collapses without search, label seen in few frames, invented identifiers) became the spec `identify-by-label`, merged as PR #23.
- **A separate build box.** Heavy checks ran on an 8-vCPU EC2 build box instead of the laptop. The full backend suite takes about 2 minutes there (stated by the conductor; the log line is `1183 backend passed on dev box` in `SHARED-LOG.md`, 10:07 PST, the time is not recorded there).
- **Kiro Crew credits.** `kirocrew usage --days 30`, read at 10:15 PST on 2026-12-04: **446.87 credits over 143 turns**. By day: 2026-11-30 1.43 credits (6 turns), 2026-12-03 222.21 (86), 2026-12-04 223.22 (51, so far that day). This is Kiro Crew usage, not the Kiro account dashboard, which was not read.

## 3. Specs

Counts come from `.kiro/specs/<name>/` on `origin/main` at d7ecdc1.

| Spec | Requirements | `SHALL` lines | Correctness properties (design.md) | Tasks done / total (tasks.md) | Where |
|---|---|---|---|---|---|
| `manual-order-check` | 4 | 15 | 7 (10 Hypothesis tests) | 0 / 4 boxes ticked, see note | `main`, PR #11 |
| `ideator` | 4 | 24 | 8 | 8 / 8 | `main`, PR #12 |
| `researcher` | 11 | 42 | 7 | 11 / 11 | `main`, PR #14 |
| `identify-by-label` | 5 | 28 | 7 | 9 / 9 | `main`, PR #23 |

Commands, per spec:

- Requirements: `grep -cE '^#+ Requirement [0-9]' .kiro/specs/<name>/requirements.md`
- `SHALL` lines: `grep -c SHALL .kiro/specs/<name>/requirements.md`
- Properties: read the "Correctness properties" or "Properties" section of `design.md` (`grep -niE 'propert' .kiro/specs/<name>/design.md`).
- Tasks: `grep -cE '^\s*- \[x\]' .kiro/specs/<name>/tasks.md` and `grep -cE '^\s*- \[ \]' ...`.

Note on `manual-order-check`: none of its four task boxes is ticked, although the work exists: `backend/agents/manual/checks.py`, its 16 tests, and the call at `backend/agents/manual/run.py` line 41. The boxes were not updated. We did not change the file for this write-up.

What each spec is about:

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

**What is not proven.** Whether these hooks fired inside a Kiro IDE session is not logged. The `usage-log` hook has written no row to the table at the bottom of `docs/kiro/usage-log.md`, so this write-up does not claim that any hook fired by itself. The scripts were run by hand and by their tests.

## 6. MCP servers and custom agents

`.kiro/settings/mcp.json` lists three servers (`cat .kiro/settings/mcp.json`):

- `context7` (documentation lookup) and `aws-docs` are enabled. No catch by either server is recorded in the repository.
- `blender` (MCP for Blender) is disabled in `mcp.json`. It loads only in the `blender-dev` agent, on a laptop with Blender open. It is not in production because of decision D3 (`docs/architecture.md`, line 240): the add-on refuses commands under `blender -b`, its socket has no authentication, and its telemetry may train AI models. The server's Blender worker runs fixed code from a typed ScenePlan and runs no model-written code.

`.kiro/agents/` holds two custom agents (`ls .kiro/agents`): `blender-dev` (builds the bpy worker with the Blender MCP, local use only) and `contract-reviewer` (read-only, checks that specs, schemas and templates agree). The agent files say "no Kiro run has loaded this file", and no use of `contract-reviewer` on the specs is recorded.

## 7. Property-based testing

**How many.** 93 Hypothesis `@given` tests in `backend/` and `blender/` on `main` (`grep -rE "^\s*@given\(" backend blender --include='*.py' | wc -l`). Of the 93, 23 are in five files that only Kiro commits touched: 10 in `backend/agents/manual/tests/test_checks.py`, 5 in `backend/agents/ideator/tests/test_validator.py`, 3 in `backend/agents/researcher/tests/test_plan.py`, 4 in `test_rules.py` of the same folder, and 1 in `backend/agents/tools/tests/test_ssrf.py`. Three more come from PR #23: 2 in `backend/agents/researcher/tests/test_label.py` and 1 in `backend/jobs/tests/test_identify.py`. That makes 26 of 93 Kiro-written. Claude Code wrote the rest. (Kiro commits also touched `test_manual.py` and `test_pipeline.py`; their 8 tests are not counted as Kiro's.)

**Three concrete properties.**

- *Manual order, requirement 1.3.* `test_swapping_a_dependency_is_caught__req_1_3` takes a random dependency graph in valid order and swaps a step with one it depends on. The check must report the problem. Its fixed counterexample, `test_counterexample_demo_drive_with_two_steps_swapped__req_1_3`, swaps the first two teardown steps of the demo drive and gets `step 'teardown_02' (dependencies): it is listed before 'teardown_01', which it depends on`.
- *Closed-world validator, requirements 2.1 to 2.9.* `test_the_validator_accepts_exactly_what_the_oracle_accepts__ideator_2_9` draws random proposals and compares the validator with an oracle written from the requirements, not from the validator. A second property says no accepted idea names a part outside the inventory.
- *Researcher, requirement 5.2.* The SSRF property refuses every address in the private, loopback, link-local and carrier-grade ranges, and every IPv4-mapped IPv6 form of them. A host with one bad address among several is refused.

**"Did PBT help catch any issues you might have missed with unit tests?"** We cannot show that it did. `docs/kiro/usage-log.md` records that no property found a counterexample in `checks.py`, in the Ideator validator or in the Researcher's new properties. The counterexample test above is a deliberate change to a valid graph, not a bug found by search. Three early test failures in the Researcher work came from wrong expectations in the tests, and one of them (a ranking tie) led to a code change; the log does not say which kind of test showed it. The one real catch in that work came from a live model run, not from a property: the model described "frames 3, 4 and 6" when no frame had been sent. That became requirement 8.1 and property 7 of the `researcher` spec, so it cannot come back unseen.

**What the properties guard instead.** They fix invariants for all inputs, so later changes cannot break them without a red test. PR #20 and PR #23 changed the Researcher's rules, and the full backend suite, with the confidence-range and "code owns the confidence" properties, passed on both (PR #20 body; `SHARED-LOG.md` for PR #23). The `ideator` oracle test is written to fail on a validator edit that lets a part from outside the inventory through.

**"What kind of requirements did you enable PBT for?"** Rules that hold for every input: dependency order of teardown steps, the closed-world idea check, caps on searches and page fetches, the 0 to 1 range of the confidence value, the rule that the model cannot set its own confidence, blocked network ranges, and (in PR #23) the bounds on text a user types. Requirements about wording, screens and layout have example tests only.

## 8. Kiro share of the code

Output of `bash scripts/kiro/usage-stats.sh origin/main` on `origin/main` d7ecdc1, 10:40 PST, merge commits excluded. A commit counts as Kiro when its message ends with the trailer `Built-with: Kiro` or `Built-with: Kiro Crew`.

| Window | Kiro commits | Other commits | Kiro added / removed lines | Other added / removed lines | Kiro share (commits / added lines) |
|---|---|---|---|---|---|
| All history | 10 | 112 | 8,303 / 199 | 85,909 / 4,051 | 8.2% / 8.8% |
| Last 7 days | 10 | 38 | 8,303 / 199 | 24,254 / 1,603 | 20.8% / 25.5% |

**The script undercounts Kiro by a few commits.**

- PR #21 (007f10b) and PR #22 (fc4e614) are Kiro work. Their squash messages hold the `Built-with: Kiro Crew` line, but not as the final trailer: the last paragraph is a message from our own fix commit. Check: `git show -s --format=%B fc4e614` and `git log -1 --format='%(trailers:key=Built-with,valueonly)' fc4e614` (empty). Since PR #24, `scripts/kiro/squash-split.tsv` gives each of these two merges to both tools by the lines of their own commits, so the table above counts them. The 10 Kiro commits are PR #11, #12, #13, #14, #17, #19, #20, #21, #22 and #23.
- PR #24 (5baec8c) is also Kiro work, and it has no trailer and no row in the split file. The script counts it as other work (75 added lines: `git show --numstat 5baec8c`).
- PR #23 is merged with the trailer in place, so it is counted.

## 9. Live runs and checks

Read on 2026-12-04, 09:31 to 09:45 PST. The judges' server was redeployed at 10:11 PST after these were read (`work/kiro/SHARED-LOG.md`), so recheck before quoting a status.

- **Judges' site.** `https://184-34-7-253.sslip.io` answered `200` on `/`, and `/api/health` returned `{"status":"ok"}` (`curl -s https://184-34-7-253.sslip.io/api/health`, 09:31 PST). The server is one `t3.xlarge` instance running AlmaLinux 9 with Podman and Caddy (PR #13 body).
- **Replay timing.** Three recorded demo jobs, from creation to `ready`: 3.0 s, 1.6 s and 2.3 s. Command: `python3 t5_demo_timing.py` (a script that posts the recorded inputs in order; kept in the Kiro Crew scratch folder, not in the repository). These are replay runs with no human pacing.
- **Live model, Amazon Nova 2 Lite.** The eval of section 2: three public CC videos, one run each, $0.094 in total. Brand right on 3 of 3, exact model string on 2 of 3, category on 1 of 3, web verification 0 of 3 matches, before PR #20.
- **Live model in the judges' site.** Not yet. The server runs `LLM_PROVIDER=replay`; PR #17 body says it needs an instance role with `bedrock:InvokeModel` before it can switch to Nova.
- **Blender on the server.** The Blender image is built on the server (PR #17). The worker was run there by hand with `podman run` on the demo ScenePlan, StepGraph and VerifiedProduct (`schemas/examples/hdd_demo/`): it built 29 parts and 16 steps in 8 s and wrote `model.glb`, `model_exploded.glb`, `model_exploded.usdz` and `thumbnail.png`. A job through the Podman Blender runner has not run yet.
- **AR.** The iOS USDZ file passes Apple `usdchecker --arkit` on the Mac ("Success!"). Android uses Scene Viewer with a GLB file. Neither has run on a real phone yet (`work/kiro/eval/ar-audit.md`, git-ignored working notes).
- **Tests.** PR #20 body: full backend suite 1123 passed, 2 skipped, with ruff and pyright clean. PR #23 before merge: 1183 backend tests passed on the build box and 318 web tests passed (`SHARED-LOG.md`, 10:05 PST). Neither was rerun for this write-up.

## 10. What Kiro did not build

- Most of the code was written with Claude Code, outside Kiro. That covers the orchestrator, the detector, teardown, the modeler, the Blender worker, the web client, the frame atlas and most of the infrastructure. By the commit counts in section 8, Kiro wrote 8.2% of the commits and 8.8% of the added lines. The hackathon rules say work done in another tool does not count, and we do not count it.
- The steering files, hooks, agents and `mcp.json` were committed before the first Kiro trailer (2026-12-03). They are hand-written configuration, not Kiro output.
- The live model runs in section 9 went through the backend, not through Kiro.
- The recorded demo on the judges' site shows recorded answers. No model is called live there.

## 11. Credits

`kirocrew usage --days 30` reported 446.87 credits over 143 turns, read at 10:15 PST on 2026-12-04 (section 2 has the day-by-day split). The Kiro account dashboard was not read.
