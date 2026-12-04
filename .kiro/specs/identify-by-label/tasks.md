# Tasks: Identify by label

Branch `kiro/identify`, stacked on `kiro/search-guard` (PR #20). The test names carry the requirement ids (`__identify_1_1`).

- [x] 1. Schemas: `user_identification.schema.json`, basis enum and weights description in `verified_product.schema.json`; regenerate `backend/contracts/` and `web/src/api/types.ts`. _Requirements: 1.5, 3.5, 4.1_
- [x] 2. Pure label module (`agents/researcher/label.py`): consistent read over frames, contested identifiers, `prepare`, `with_typed_candidate`. Property tests. _Requirements: 1.1, 1.3, 1.4, 2.1 to 2.4, 3.7, 4.2_
- [x] 3. Rules: weights, `Offered.ocr`, `Offered.typed_index`, `basis_of`, the typed-model rule. _Requirements: 1.1, 1.2, 4.1, 4.3, 4.5_
- [x] 4. Researcher wiring (`run.py`, `gather.py`): OCR rows, `prepare`, offered. _Requirements: 2.2, 2.3, 4.2, 4.4_
- [x] 5. Orchestrator: `Kind.USER_IDENTIFICATION` (migration), `to_researching` from the pause, segment 4, `MAX_IDENTIFICATIONS`. _Requirements: 3.5, 3.6, 3.8_
- [x] 6. Endpoint `/identify` with validation, state guard, demo refusal, cap; tests for each. _Requirements: 3.1 to 3.7_
- [x] 7. Web client: form, hint, "None of these?" field, `identify` action, validation mirror and test. _Requirements: 5.1 to 5.6_
- [x] 8. Docs: `docs/architecture.md` (weights, endpoint, "Still open"), `docs/demo-project.md`, `backend/README.md`. _Requirements: 1.5_
- [x] 9. Checks: ruff, pyright, pytest (full suite on the dev box), migrations check, web test and build.
- [x] 10. Fix found by the live eval: offer only the typed candidate when there is one (`label.prepare`), with a property test. _Requirements: 4.6_
