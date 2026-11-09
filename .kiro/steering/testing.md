---
inclusion: fileMatch
fileMatchPattern: ["**/tests/**", "**/test_*.py", "**/*.test.ts", "**/*.test.tsx", "fixtures/**"]
---

# Testing

Tests prove that the requirements hold. Kiro's spec tasks are judged by the tests they pass, so a test that bends to fit the code turns a broken feature into a green check.

- **Tests come from the requirements.** Derive every assertion from an acceptance criterion in `.kiro/specs/<name>/requirements.md` or from an invariant in `contracts.md`, and cite its id in the test name or docstring, for example `test_ideator_rejects_forbidden_part__req_2_2`.
- **Fix the code, not the test.** When a test fails, change the implementation. Change a test only when its requirement changed, and say which one in the task notes.
- **Implementations stay general.** Production code never special-cases test inputs or fixture hashes.
- **Every invariant in `contracts.md` has a property test.** Use Hypothesis, and draw inputs from the generated Pydantic models with `from_type()` or polyfactory, as `contracts.md` says. Do not generate them straight from the JSON Schemas: hypothesis-jsonschema is not reliable on draft 2020-12. When a property finds a counterexample, keep it as an `@example` and add one line about it to `docs/kiro/usage-log.md`: the Kiroween write-up asks for real PBT catches.
- **No live model calls.** Tests run with `LLM_PROVIDER=replay`. A missing fixture is a test failure that names the request hash; recording one is a deliberate human step.
- **Fixtures hold our own words.** A fixture or tool record contains no iFixit text, no full-resolution user frames and no secrets.
