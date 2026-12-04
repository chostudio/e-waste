# How we used Kiro (Devpost "How we used Kiro")

Draft of 2026-12-03. Counts come from the repository at the commit named in section 1; rerun `bash scripts/kiro/usage-stats.sh` and the `ls`/`grep` commands under each number before pasting. Anything marked `<!-- add -->` is waiting for a spec that another Kiro Crew worker is writing on a branch.

## Short and honest version

Most of this product was written with Claude Code, outside Kiro, and the hackathon rules say that does not count. What was built in Kiro (through Kiro Crew) is small and was added in the last two days: one finished spec with a property-tested module (the Manual's order check), two more specs in progress, the Kiro configuration in `.kiro/`, and the scripts the hooks run. The repository shows the split commit by commit, so a judge can check every claim below.

## 1. Kiro by the numbers

| What | Count | Where / how to check |
|---|---|---|
| Specs | 1 finished, plus 2 in progress <!-- add: ideator and researcher spec names, once merged --> | `ls .kiro/specs` |
| Steering files | 9: 3 `always` (`product`, `structure`, `tech`), 5 `fileMatch` (`blender`, `contracts`, `deploy`, `safety-policy`, `testing`), 1 `manual` (`demo-script`) | `head -4 .kiro/steering/*.md` |
| Agent hooks | 6, all command actions (no credits): `guard-secrets` (PreToolUse), `post-task-checks` (PostTaskExec), `replay-on-prompt-change`, `spec-traceability`, `validate-contracts` (PostFileSave), `usage-log` (Stop) | `ls .kiro/hooks` |
| Custom agents | 2: `blender-dev` (edits, local only), `contract-reviewer` (read-only) | `ls .kiro/agents` |
| MCP servers | 3 in `.kiro/settings/mcp.json`: `context7` and `aws-docs` enabled, `blender` disabled by default (the `blender-dev` agent loads it for local work) | `.kiro/settings/mcp.json` |
| Property tests (Hypothesis) | 77 `@given` tests in the repository, 10 of them written in Kiro Crew (`backend/agents/manual/tests/test_checks.py`) <!-- add: ideator and researcher property tests --> | `grep -rE "^\s*@given\(" backend blender --include='*.py' \| wc -l` |
| Real counterexamples found by a property | 0 so far in Kiro-built code. One deliberate counterexample test, kept for the video (section 6) | `docs/kiro/usage-log.md` |
| Credits used | not recorded: Kiro Crew does not report credits to the repository <!-- add: number from the Kiro usage dashboard --> | Kiro Settings, "Account & plan" |

**Kiro versus other tools, from git history.** A commit counts as Kiro when its message ends with the trailer `Built-with: Kiro` or `Built-with: Kiro Crew`; every other commit counts as other. Output of `bash scripts/kiro/usage-stats.sh` on branch `feat/manual-order-check` after its second commit, merges excluded:

| Window | Kiro commits | Other commits | Kiro added / removed lines | Other added / removed lines | Kiro share (commits / added lines) |
|---|---|---|---|---|---|
| All history | 2 | 107 | 493 / 12 | 82,364 / 3,876 | 1.8% / 0.6% |
| Last 7 days | 2 | 33 | 493 / 12 | 20,709 / 1,428 | 5.7% / 2.3% |

These numbers are small on purpose: the trailer exists only from 2026-12-03, and everything before it, including work that Claude Code did, counts as other. The numbers will rise when the other two specs merge; rerun the script then. <!-- add: final numbers after the ideator and researcher branches merge -->

## 2. Specs

- **`manual-order-check`** (`.kiro/specs/manual-order-check/`): requirements in EARS form (4 requirements, 13 acceptance criteria), a design with 10 correctness properties, and 4 tasks that cite the criteria. The requirement text started as hand-written input in `docs/kiro-inputs/manual.md`; Kiro Crew turned it into the spec, the code (`backend/agents/manual/checks.py`) and the tests. The rule that shaped the design most: *a part comes out in the first teardown step that translates it, and that step must be listed after the steps that take out every part of its `access_path`.* It is one pure function, so the properties need no database.
- **`ideator`** <!-- add: one paragraph, the closed-world validator spec, written on feat/ideator-stage -->
- **`researcher`** <!-- add: one paragraph, written on feat/researcher-stage -->

Where vibe mode was used: nowhere in the specs above; each started from a spec.

## 3. Steering

Nine files, written before any spec (hand-written, per `docs/kiro-inputs/README.md`). Three always load (`product`, `structure`, `tech`), so every session knows the stack and the tenets. Five load only when the agent touches matching files, for example `contracts.md` for `schemas/**` and `backend/agents/**`. `demo-script.md` is manual. The rule that changed the agent's behaviour most is in `testing.md`: *fix the code, not the test*, and cite a requirement id in each test name. The new tests follow it (for example `test_swapping_a_dependency_is_caught__req_1_3`).

## 4. Hooks

All six are command hooks, so they cost no credits. On 2026-12-03 each file was checked against the current Kiro hook documentation (https://kiro.dev/docs/hooks/): the file shape (`version: "v1"`, `hooks[]` with `name`, `trigger`, `matcher`, `action`, `timeout`) and the trigger names (`PreToolUse`, `PostFileSave`, `PostTaskExec`, `Stop`) match it, so no file needed a change. Their scripts have 49 passing tests.

| Hook | Trigger | What it does | What it has caught |
|---|---|---|---|
| `guard-secrets` | PreToolUse, `write` | Blocks writes to `.env`, kubeconfig, credentials, `.gitignore` (exit 2) | Tested: a write to `.env` is blocked. No real block recorded yet |
| `post-task-checks` | PostTaskExec | Schema check, then backend and web checks in replay mode | Nothing recorded yet |
| `replay-on-prompt-change` | PostFileSave on `backend/agents/<stage>/prompt.md` | Reruns that stage's tests, so a changed prompt that breaks a fixture names its hash | Nothing recorded yet |
| `spec-traceability` | PostFileSave on `.kiro/specs/**.md` | Reports acceptance criteria that no task or property cites | Ran by hand on `manual-order-check`: every criterion covered |
| `validate-contracts` | PostFileSave on `schemas/` and `templates/categories/` | Validates every schema, example and template | Ran by hand: 13 schemas, 46 data files, 0 errors |
| `usage-log` | Stop | Appends a row to `docs/kiro/usage-log.md` per turn that changed files | No row yet: the hook has not fired inside a Kiro session |

We did not see these hooks fire inside the Kiro IDE; the table says what each does and what was run by hand.

## 5. MCP and custom agents

- `context7` is meant to stop invented library calls, and `aws-docs` to ground Bedrock and STS questions. Neither has a recorded catch in the repository. <!-- add: a real catch, if one happens before submission -->
- `blender` (MCP for Blender) is disabled by default and only loads in the `blender-dev` agent, on a laptop with Blender open. It cannot run in the cloud, and the worker in `blender/` never runs model-written code.
- `contract-reviewer` is read-only and checks specs against the JSON Schemas. <!-- add: whether it was run on the ideator and researcher specs, and what it reported -->

## 6. Property-based testing

Requirement → property → counterexample.

- Requirement 1.3: *when a step is listed before a step it depends on, the check reports a problem that names the step.*
- Property (`test_swapping_a_dependency_is_caught__req_1_3`): for any random dependency graph listed in a valid order, swapping a step with one it depends on is reported, and the message names one of the two.
- Counterexample (`test_counterexample_demo_drive_with_two_steps_swapped__req_1_3`, for the video): the demo drive's first two teardown steps swapped gives `step 'teardown_02' (dependencies): it is listed before 'teardown_01', which it depends on`.

Honest caveat: no property found a bug in the code while it was written, so this counterexample is a deliberate mutation of a valid graph. The check is also wired into `backend/agents/manual/run.py`, so a model's answer with a bad order gets one repair retry. The three example chains (`hdd_demo`, `bluetooth_speaker`, `pc_fan`) pass with no problems, and the recorded demo job still reaches `ready` (the full backend suite passes: 995 passed, 2 skipped).

## 7. What failed, and what Kiro did not build

- The 9 steering files, 6 hooks, 2 agents and `mcp.json` were committed before 2026-12-03 and are not tagged as Kiro work; `docs/kiro-inputs/README.md` calls them hand-written, and no Kiro run is recorded for them. The first commit with the Kiro trailer is from 2026-12-03.
- Until that day `.kiro/specs/` did not exist. `docs/kiro-inputs/README.md` says so, and `docs/kiro-inputs/REBUILD.md` records the plan to rebuild modules in Kiro; only the Manual's order check was reached.
- The safety rule table, the orchestrator, `llm-replay`, the detector, teardown, manual, modeler, the bpy worker and the web client were built with Claude Code. None of that counts as Kiro work.
- The `agents/`, hooks and MCP files list fields that "no Kiro run has loaded" (comments in the agent files); we have not seen them load.

## 8. Credits

Not measured in the repository. <!-- add: credits used per spec from the Kiro dashboard -->
