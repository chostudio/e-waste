# Design: Manual order check

## Overview

`backend/agents/manual/checks.py` is a pure module over plain dicts (no Django, no pydantic). `check_step_graph(step_graph, parts_list, safety_report) -> list[str]` runs three small functions and concatenates their problems. `run.py` calls it from the `Manual` validator, next to `rules.problems`, when the inputs are set. A non-empty list raises a `ValueError`, which `llm.run` turns into the one repair retry (live) or a failed job (replay).

```text
model answer -> Manual validator -> rules.problems (requirements 1-6, existing)
                                 -> checks.check_step_graph (requirement 7, invariants 4 and 5)
                                 -> ValueError("; ".join(problems))
```

## Components

- `_dependencies(steps)`: unknown ids, then a cycle (iterative three-colour search, no recursion limit), then the list order of each dependency. Covers requirement 1.
- `_access_order(steps, parts)`: finds the removing step of each part (the first teardown step with a `translate` or `fade_out` of that part), then compares list positions along each `access_path`. Covers requirement 2.
- `_required_steps(steps, findings)`: for each finding with a part target, finds the first step that lists the part and checks its warnings. Covers requirement 3.

A problem reads like `step 'teardown_03' (access order): 'pcb' comes out before 'shield', which is on its access_path`, so the repair retry and a person both see the step and the rule.

## Data

Inputs are the JSON payloads the stage already holds. Reads only: `steps[].id, phase, parts, depends_on, warnings, anim.target, anim.type`; `parts[].id, access_path`; `findings[].target, required_step`.

## Error handling

A malformed payload is not this module's job: the generated StepGraph model and the JSON Schema check the shape before and after. Cycle detection is iterative, so a 10,000-step chain cannot overflow the stack.

## Correctness properties

Each property is a Hypothesis test in `backend/agents/manual/tests/test_checks.py`.

- **Property 1: a valid order passes.** For a random DAG listed in an order that respects every dependency, the check reports no dependency problem. _Validates: Requirements 1.4_
- **Property 2: swapping a dependency is caught.** Swapping the list positions of a step and a step it depends on yields a problem that names one of the two. _Validates: Requirements 1.3_
- **Property 3: a cycle is caught.** Adding a `depends_on` edge from an early step to a later step that depends on it yields a problem that names a step on the cycle. _Validates: Requirements 1.2_
- **Property 4: unknown ids are caught.** A `depends_on` id that is not a step id yields a problem that names the id. _Validates: Requirements 1.1_
- **Property 5: access path order.** For a random access chain, the teardown listed from outermost to innermost passes, and swapping a part with one on its access path is caught. An empty access path and an inventory target are never flagged. _Validates: Requirements 2.1, 2.3, 2.4_
- **Property 6: a blocker that stays is caught.** Removing the step that takes out a part on an access path yields a problem that names that part. _Validates: Requirements 2.2_
- **Property 7: the safety sentence.** Deleting a required sentence from the first step that touches its part is caught, and moving it to a later step is caught. A part no step touches, and a `device` finding, are not flagged. _Validates: Requirements 3.1, 3.2, 3.3_
- **Example test:** the three example chains pass. _Validates: Requirements 4.4_
- **Counterexample test (for the demo video):** the demo drive's teardown with two dependent steps swapped is caught, and the message names the step. _Validates: Requirements 1.3, 4.2_
- **Integration test:** the `Manual` model raises on a bad order, and the demo fixture still passes. _Validates: Requirements 4.3, 4.4_

## Testing strategy

Pure tests need no database and no network. The integration test uses the replay provider like `test_manual.py`.
