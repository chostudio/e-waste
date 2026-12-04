# Kiro usage log

Newest notes first. The `usage-log` hook appends one row to the table at the bottom of this file after each agent turn that changed files; keep the table last.

## Notes

### 2026-12-04: the hooks and agents ran for the first time, by Kiro Crew

- `kiro-cli 3.7.1` loaded the three agents in `.kiro/agents/` and fired the hooks in `.kiro/hooks/` in headless runs. The rows at the bottom of this file from `2026-12-04T18:3xZ` on are those runs, written by the `usage-log` hook. Commands, results and transcripts: `docs/kiro/proof.md`.

### 2026-12-03: Researcher stage (spec `researcher`), built by Kiro Crew

- Spec: `.kiro/specs/researcher/` (requirements in EARS, 11 requirements and 42 criteria; design with 7 correctness properties; tasks). `scripts/kiro/traceability.py`: every criterion covered.
- Built: `backend/agents/researcher/`, `backend/agents/tools/{ssrf,htmltext,web}.py`. `researcher` left `DEFAULT_STANDINS`; the demo job still reaches `ready` (`jobs/tests/test_replay.py`).
- Property tests: confidence range and "the model cannot set it", the budget caps, every blocked address range, grounding (an invented source, URL or pointer is always a problem), no frame means only `unclear`.
- A catch worth telling: the first live answer (Nova, no frames in the demo) described "frames 3, 4 and 6" and scored all four visual features `match`. The model had never been shown a frame. That became requirement 8.1 and a rule in `rules.problems`; the next run scored all four `unclear` and the confidence came out 0.5.
- A second catch: DuckDuckGo's lite page answered 200 once and 202 (a challenge) for the next three searches from one address. The search tool now falls back to Bing's results page; the limit is documented in `backend/README.md`.
- Hypothesis found no counterexample in the new properties. Three early test failures came from my own expectations (a duplicate source id in a property, a mis-built feature list, a ranking tie). Two were fixed in the test. The ranking tie was a code change: a maker's own site now outranks a shop that names the model.
- Live model calls: 3 runs on Amazon Nova 2 Lite, about $0.21. Claude was refused by Bedrock for this account (use case form not sent).

### 2026-12-03: ideator stage (spec `ideator`), built by Kiro Crew

- Wrote the spec first, `.kiro/specs/ideator/` (requirements in EARS, design, tasks; the `spec-traceability` hook reports every criterion covered), then built `backend/agents/ideator/` from it: a pure validator for all six rejection reasons (invariants 1 and 2), the model request and prompt, the stage with output-model rules that trigger the repair retry, seeded demo fixture, 7 property and 11 stage tests. The `ideator` stand-in is gone; the demo job still reaches `ready` on replay. One live Nova 2 Lite call answered the demo request (`docs/research/ideator-run-2026-12-03/`); Anthropic models were not callable on the account. No property test has found a counterexample yet.

### 2026-12-03: manual order check (spec `manual-order-check`), built by Kiro Crew

- **Spec first.** `.kiro/specs/manual-order-check/` holds `requirements.md` (EARS, 4 requirements, 13 acceptance criteria), `design.md` (3 components, 10 correctness properties and tests) and `tasks.md` (4 tasks, each citing criteria). The `spec-traceability` hook's script reports every criterion covered.
- **Code.** `backend/agents/manual/checks.py` (pure, no Django) implements requirement 7 and invariants 4 and 5 of `.kiro/steering/contracts.md`. `run.py` calls it from the `Manual` validator, so a live answer with a bad order gets the one repair retry.
- **Tests.** `backend/agents/manual/tests/test_checks.py`: 16 test functions: 10 Hypothesis properties and 6 example tests (one runs on each of the three chains, so 18 cases). The three example chains (`hdd_demo`, `bluetooth_speaker`, `pc_fan`) pass with no problems.
- **Counterexample kept for the video.** `test_counterexample_demo_drive_with_two_steps_swapped__req_1_3` swaps the first two teardown steps of the demo drive. The check answers: `step 'teardown_02' (dependencies): it is listed before 'teardown_01', which it depends on`.
- **What the properties did not find.** No property found a bug in `checks.py` while it was written, so there is no real PBT catch to report for this spec. The counterexample above is a deliberate mutation of a valid graph.
- **Hooks checked against the current Kiro hook docs** (https://kiro.dev/docs/hooks/, read 2026-12-03): all six files in `.kiro/hooks/` use the documented v1 schema (`version`, `hooks[].name/trigger/matcher/action/timeout`) and documented triggers (`PreToolUse`, `PostFileSave`, `PostTaskExec`, `Stop`). No file needed a fix. `scripts/kiro/test_hooks.py` and `test_replay_on_prompt_change.py` pass (49 tests). The `usage-log` hook had never written a row before this file existed.
- **Tool split.** `scripts/kiro/usage-stats.sh` counts commits and lines per tool from the `Built-with: Kiro` or `Built-with: Kiro Crew` trailer. Before this branch no commit had the trailer. A squash merge whose last commit is not Kiro's loses the trailer, so `scripts/kiro/squash-split.tsv` lists those merges (PR #21 and #22 on 2026-12-04) with the lines of each tool's own commits.

## Table

| Time (UTC) | Branch | Files changed | Specs touched |
|---|---|---|---|
| 2026-12-04T18:37Z | kiro/kiro-depth | 3 | - |
| 2026-12-04T18:37Z | kiro/kiro-depth | 2 | - |
| 2026-12-04T18:38Z | kiro/kiro-depth | 1 | - |
| 2026-12-04T18:38Z | kiro/kiro-depth | 3 | _probe |
| 2026-12-04T18:39Z | kiro/kiro-depth | 4 | _probe |
| 2026-12-04T18:40Z | kiro/kiro-depth | 5 | - |
| 2026-12-04T18:40Z | kiro/kiro-depth | 1 | - |
| 2026-12-04T18:40Z | kiro/kiro-depth | 1 | - |
| 2026-12-04T18:41Z | kiro/kiro-depth | 5 | - |
| 2026-12-04T18:41Z | kiro/kiro-depth | 1 | - |
| 2026-12-04T18:42Z | kiro/kiro-depth | 2 | - |
| 2026-12-04T18:42Z | kiro/kiro-depth | 4 | - |
| 2026-12-04T19:36Z | kiro/contract-fixes | 1 | - |
| 2026-12-04T19:48Z | kiro/contract-fixes | 2 | - |
