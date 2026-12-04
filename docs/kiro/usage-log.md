# Kiro usage log

Newest notes first. The `usage-log` hook appends one row to the table at the bottom of this file after each agent turn that changed files; keep the table last.

## Notes

### 2026-12-03: manual order check (spec `manual-order-check`), built by Kiro Crew

- **Spec first.** `.kiro/specs/manual-order-check/` holds `requirements.md` (EARS, 4 requirements, 13 acceptance criteria), `design.md` (3 components, 10 correctness properties and tests) and `tasks.md` (4 tasks, each citing criteria). The `spec-traceability` hook's script reports every criterion covered.
- **Code.** `backend/agents/manual/checks.py` (pure, no Django) implements requirement 7 and invariants 4 and 5 of `.kiro/steering/contracts.md`. `run.py` calls it from the `Manual` validator, so a live answer with a bad order gets the one repair retry.
- **Tests.** `backend/agents/manual/tests/test_checks.py`: 16 test functions: 10 Hypothesis properties and 6 example tests (one runs on each of the three chains, so 18 cases). The three example chains (`hdd_demo`, `bluetooth_speaker`, `pc_fan`) pass with no problems.
- **Counterexample kept for the video.** `test_counterexample_demo_drive_with_two_steps_swapped__req_1_3` swaps the first two teardown steps of the demo drive. The check answers: `step 'teardown_02' (dependencies): it is listed before 'teardown_01', which it depends on`.
- **What the properties did not find.** No property found a bug in `checks.py` while it was written, so there is no real PBT catch to report for this spec. The counterexample above is a deliberate mutation of a valid graph.
- **Hooks checked against the current Kiro hook docs** (https://kiro.dev/docs/hooks/, read 2026-12-03): all six files in `.kiro/hooks/` use the documented v1 schema (`version`, `hooks[].name/trigger/matcher/action/timeout`) and documented triggers (`PreToolUse`, `PostFileSave`, `PostTaskExec`, `Stop`). No file needed a fix. `scripts/kiro/test_hooks.py` and `test_replay_on_prompt_change.py` pass (49 tests). The `usage-log` hook had never written a row before this file existed.
- **Tool split.** `scripts/kiro/usage-stats.sh` counts commits and lines per tool from the `Built-with: Kiro` or `Built-with: Kiro Crew` trailer. Before this branch no commit had the trailer.

## Table

| Time (UTC) | Branch | Files changed | Specs touched |
|---|---|---|---|
