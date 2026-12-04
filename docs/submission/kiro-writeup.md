# How we used Kiro (Devpost "How we used Kiro")

Numbers were read on 2026-12-04 between 09:31 and 10:12 PST. Each number has the command or file that produced it beside it. Rerun the command before pasting a new number, because the counts move when the open PRs merge.

## Short and honest version

Most of this product was written with Claude Code, outside Kiro, and the hackathon rules say that does not count. What Kiro built, through Kiro Crew, is smaller: three specs, each with a stage or check built from it and tests written from its requirements (the Ideator stage, the Manual order check and the Researcher stage, all on `main`), a judges' server and a live-mode script for it (the site still serves recorded answers: no model is called live there), an AR fix, and a search filter. The repository shows the split commit by commit.

## 1. Kiro by the numbers

| What | Count | Where / how to check |
|---|---|---|
| Specs | 3: `ideator`, `manual-order-check`, `researcher`. All three are on `main` | `ls .kiro/specs` |
| Requirements in the specs | `ideator` 4 requirements, 24 `SHALL` lines; `manual-order-check` 4 requirements, 15 `SHALL` lines; `researcher` 11 requirements, 42 `SHALL` lines | `grep -cE '^#+ Requirement [0-9]' .kiro/specs/<name>/requirements.md` and `grep -c SHALL .kiro/specs/<name>/requirements.md` |
| Steering files | 9: `blender`, `contracts`, `demo-script`, `deploy`, `product`, `safety-policy`, `structure`, `tech`, `testing` | `ls .kiro/steering` |
| Agent hooks | 6: `guard-secrets`, `post-task-checks`, `replay-on-prompt-change`, `spec-traceability`, `usage-log`, `validate-contracts` | `ls .kiro/hooks` |
| Custom agents | 2: `blender-dev`, `contract-reviewer` | `ls .kiro/agents` |
| MCP servers | 3 in `.kiro/settings/mcp.json`. `context7` and `aws-docs` enabled; `blender` disabled by default | `cat .kiro/settings/mcp.json` |
| Property tests (Hypothesis `@given`) | 90 in `backend/` and `blender/`. 10 of them in `backend/agents/manual/tests/test_checks.py` | `grep -rE "^\s*@given\(" backend blender --include='*.py' \| wc -l` (run on the `kiro/submission` worktree at 09:45 PST) |
| Kiro PRs on `main` | 9, each with the trailer `Built-with: Kiro Crew` in its commits (PR #11, #12, #13, #14, #17, #19, #20, #21, #22), read at 10:12 PST on `main` fc4e614 | `git log origin/main --grep='Built-with: Kiro' --format='%h %s'` |
| Kiro commits on open PRs | PR #23 (`kiro/identify`) | `git log origin/<branch> --not origin/main --format='%h %s %(trailers:key=Built-with,valueonly)'` |
| Kiro Crew usage | 288.27 credits over 117 turns, last 30 days (Kiro Crew usage, not the Kiro account dashboard) | `kirocrew usage --days 30`, read at 09:31 PST on 2026-12-04 |

**Kiro versus other work, from git history.** A commit counts as Kiro when its message ends with the trailer `Built-with: Kiro` or `Built-with: Kiro Crew`. PR #21 and #22 were squashed with our own fix commits last, so their merges lost the trailer; `scripts/kiro/squash-split.tsv` gives each tool the lines of its own commits on those branches. Output of `bash scripts/kiro/usage-stats.sh origin/main` on commit fc4e614 (10:12 PST), merges excluded:

| Window | Kiro commits | Other commits | Kiro added / removed lines | Other added / removed lines | Kiro share (commits / added lines) |
|---|---|---|---|---|---|
| All history | 9 | 111 | 7,227 / 166 | 85,834 / 4,037 | 7.5% / 7.8% |
| Last 7 days | 9 | 37 | 7,227 / 166 | 24,179 / 1,589 | 19.6% / 23.0% |

Rerun the script after PR #23 merges.

## 2. Specs

- **`manual-order-check`** (`.kiro/specs/manual-order-check/`). The order of teardown steps must respect dependencies: a part comes out in the first step that translates it, and that step must come after the steps that remove every part of its access path. The check is one pure function (`backend/agents/manual/checks.py`), so its properties need no database. Merged in PR #11.
- **`ideator`** (`.kiro/specs/ideator/`). The model proposes build ideas; a closed-world validator accepts only ideas that use parts from the verified inventory. Merged in PR #12.
- **`researcher`** (`.kiro/specs/researcher/`). The stage that looks up the product on the web. The spec was written first, then the code and tests (real search tools, an SSRF guard). Merged in PR #14.

## 3. Steering

Nine files in `.kiro/steering/`. Three load in every session (`product`, `structure`, `tech`). The `testing.md` file sets the rule "fix the code, not the test" and asks that each test name cite a requirement id, for example `test_swapping_a_dependency_is_caught__req_1_3`.

## 4. Hooks

All six are command hooks. Their trigger names and file shape match the Kiro hook format. Check each hook's own script by running its tests. Whether the hooks fired inside a Kiro IDE session is not recorded: the usage-log hook has written no rows yet, so this write-up does not claim that any hook fired by itself.

| Hook | Trigger | What it does |
|---|---|---|
| `guard-secrets` | PreToolUse, `write` | Blocks writes to `.env`, kubeconfig, credentials and `.gitignore` |
| `post-task-checks` | PostTaskExec | Schema check, then backend and web checks in replay mode |
| `replay-on-prompt-change` | PostFileSave on a stage prompt | Reruns that stage's tests |
| `spec-traceability` | PostFileSave on `.kiro/specs/**.md` | Reports acceptance criteria that no task or property cites |
| `validate-contracts` | PostFileSave on `schemas/` and `templates/categories/` | Validates every schema, example and template |
| `usage-log` | Stop | Appends a row to `docs/kiro/usage-log.md` |

## 5. MCP and custom agents

- `context7` and `aws-docs` are enabled in `mcp.json`. No catch by either server is recorded in the repository.
- `blender` is disabled by default. It only loads in the `blender-dev` agent, on a laptop with Blender open. The Blender worker on the server does not run model-written code.
- `contract-reviewer` is read-only. Its use on the three specs is not recorded.

## 6. Property-based testing

Requirement, property, counterexample:

- Requirement 1.3 of `manual-order-check`: when a step is listed before a step it depends on, the check reports the problem and names the step.
- Property (`test_swapping_a_dependency_is_caught__req_1_3`): for any random dependency graph in valid order, swapping a step with one it depends on is reported.
- Counterexample (`test_counterexample_demo_drive_with_two_steps_swapped__req_1_3`): the demo drive with its first two teardown steps swapped gives `step 'teardown_02' (dependencies): it is listed before 'teardown_01', which it depends on`.

Caveat: no property found a bug in the code while it was written. The counterexample is a deliberate change to a valid graph. PR #11's body reports 16 tests, 10 of them properties, and a backend suite of 995 passed and 2 skipped.

## 7. What Kiro did not build

- Most of the code was written with Claude Code, outside Kiro. That covers the orchestrator, the detector, teardown, the modeler, the Blender worker, the web client, the frame atlas and most of the infrastructure. It does not count as Kiro work.
- The steering files, hooks, agents and `mcp.json` were committed before the first Kiro trailer (2026-12-03). They are hand-written configuration, not Kiro output.
- The live model runs in section 8 were made through the backend, not through Kiro.

## 8. Live runs and checks

All numbers below were read on 2026-12-04.

- **Judges' site.** `https://184-34-7-253.sslip.io` answered `200` on `/`, and `/api/health` returned `{"status":"ok"}` (`curl -s https://184-34-7-253.sslip.io/api/health`, 09:31 PST). The server is one `t3.xlarge` instance running AlmaLinux 9 with Podman and Caddy (PR #13 body).
- **Replay timing.** Three recorded demo jobs, from creation to `ready`: 3.0 s, 1.6 s and 2.3 s. Command: `python3 t5_demo_timing.py` (a script that posts the recorded inputs in order; kept in the Kiro Crew scratch folder, not in the repository). These are replay runs with no human pacing. Earlier notes gave 13 s (PR #13 body) and 17 s (PR #17 body) for the same flow.
- **Live model, Amazon Nova 2 Lite.** Three public CC videos, one run each, through the media, Detector and Researcher stages. Cost $0.094 in total, token counts from the Converse responses, dollar amounts at an assumed list price of $0.33 per million input tokens and $2.75 per million output tokens (time and cost table in `work/kiro/eval/stages-eval.md`, git-ignored working notes kept outside the repository).
  - Brand: right on all 3 videos.
  - Category: right on 1 of 3.
  - Web verification: 0 of 3 matches. The keyless search returned unrelated pages. PR #20 adds a relevance filter; a Brave key is not yet in place.
- **Live model in the judges' site.** Not yet. The server runs `LLM_PROVIDER=replay`; PR #17 body says it needs an instance role with `bedrock:InvokeModel` before it can switch to Nova.
- **Blender on the server.** The Blender image is built on the server (PR #17). On 2026-12-04 the worker was run there by hand with `podman run` on the demo ScenePlan, StepGraph and VerifiedProduct (`schemas/examples/hdd_demo/`): it built 29 parts and 16 steps in 8 s and wrote `model.glb`, `model_exploded.glb`, `model_exploded.usdz` and `thumbnail.png`. A job through the Podman Blender runner has not run yet.
- **AR.** The iOS USDZ file passes Apple `usdchecker --arkit` on the Mac ("Success!"). Android uses Scene Viewer with a GLB file. Neither has run on a real phone yet (`work/kiro/eval/ar-audit.md`, git-ignored working notes kept outside the repository).
- **Tests.** PR #20 body: full backend suite 1123 passed, 2 skipped, with ruff and pyright clean. The laptop was on battery when this write-up was made, so the suite was not rerun here.

## 9. Credits

`kirocrew usage --days 30` reported 288.27 credits over 117 turns (of which 222.21 on 2026-12-03 and 64.63 on 2026-12-04), read at 09:31 PST on 2026-12-04. The Kiro account dashboard was not read.
