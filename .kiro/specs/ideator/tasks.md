# Tasks: ideator

- [x] 1. Write the pure validator (`backend/agents/ideator/validator.py`)
  - Six reasons in the fixed order, a `World` built from the three artifacts, `validate(...)` returning the
    `BuildIdeas` payload with a `detail` sentence per rejection.
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.1, 3.2_
- [x] 2. Property tests for the validator (`tests/test_validator.py`)
  - Hypothesis, inputs drawn from the generated `PartsList`, `SafetyReport`, `UserInventory` and `BuildIdea`
    models; properties P1 to P8 of the design.
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.1, 3.2_
- [x] 3. Write the model request (`prompt.md`, `request.py`)
  - System prompt with the three tiers, the closed world and the flags; user turn with the artifacts and the
    lists code worked out.
  - _Requirements: 1.1, 1.2, 1.3_
- [x] 4. Write the stage (`run.py`)
  - `Proposal`, `Ideator` with the rules as a model validator, `prompt_inputs`, `run`, the round rule.
  - _Requirements: 1.1, 1.2, 1.4, 3.3, 3.4, 4.1_
- [x] 5. Wire the stage and seed the demo fixture
  - Remove `ideator` from `DEFAULT_STANDINS`; `seed_fixture ideator`; update the tests that count stand-ins and
    seeded fixtures.
  - _Requirements: 4.2, 4.3, 4.4_
- [x] 6. Stage tests in replay mode
  - The demo proposals give the example; the demo job reaches `ready`; the output-model rules; a missing fixture
    fails naming the key.
  - _Requirements: 1.2, 1.4, 3.3, 3.4, 4.1, 4.3, 4.4_
- [x] 7. One live call, kept out of the committed fixtures
  - Done with Nova 2 Lite: the account could not call Claude on 2026-12-03 (Anthropic use-case form). Record the raw answer under `docs/research/`; the committed demo fixture stays the seeded one, because the
    Manual's fixture is keyed on the demo's `idea_2`.
  - _Requirements: 1.1, 1.3_
- [x] 8. Docs: `backend/README.md` ("The Ideator", "Not built yet"), `docs/kiro/usage-log.md`
  - _Requirements: 4.2_
