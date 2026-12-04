# Tasks: Safety gate

The gate was written first and specified second. Each task names the code that builds its requirements and the tests that prove them: a test name ends in `__safety_<requirement>_<criterion>`, so `grep -r "__safety_4_5" backend/agents/safety/tests` finds the tests of criterion 4.5. Branch `kiro/spec-safety`.

- [x] 1. The rule table (`rules.py`: `ROWS`, `SEVERITY`) equals `.kiro/steering/safety-policy.md` and the contract's hazard classes, and falls in severity order. Property 1. _Requirements: 1.1, 1.2_
- [x] 2. Template hazards (`rules.evaluate`): a finding for `device` or a present part, the hazard's own step else the row's, none for an absent part. A blank `required_step` gave a blank instruction; fixed here, with the counterexample kept as an `@example`. Properties 2 and 3. _Requirements: 1.3_
- [x] 3. Part names and hazard kinds matched against the plain names; no template means only these; look-alike names give nothing. _Requirements: 1.4_
- [x] 4. One finding for each target and class, in the order template, kinds, names. Property 4. _Requirements: 1.5_
- [x] 5. Damaged lithium replaces lithium cell, step included; hot glue and hot air are not heat. Property 5. _Requirements: 1.6_
- [x] 6. A lithium cell is never below `warn_constrain`. Property 6. _Requirements: 1.7_
- [x] 7. A valid, pure, deterministic report; order of parts and hazards does not matter; more evidence never lowers a target. Properties 4, 7 and 8. _Requirements: 1.8, 1.9_
- [x] 8. Merge of model findings (`rules.merge_model_findings`, tests in `test_merge.py`): only repeats dropped, outcome and step from the row, a weaker class beside a stronger rule kept, a damaged cell replaces an intact one, outcome and forbidden parts recomputed. Properties 12 to 16. _Requirements: 2.1, 2.2, 3.1, 3.2, 3.3, 3.4, 3.5_
- [x] 9. Blocked job and card (`handoff.card`, tests in `test_handoff.py`): reason, do now, do not, one card for each `block_job` class, most urgent first, manufacturer contact for damaged lithium only, no card without a block. Properties 9 and 17. _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.10_
- [x] 10. A blocked job ends `blocked` and never reaches the Ideator (`test_stage.py`, with the pipeline). _Requirements: 4.9_
- [x] 11. Forbidden parts equal the `block_part` and `warn_constrain` targets, once each. Property 10. _Requirements: 5.1, 5.2_
- [x] 12. Data-bearing devices: a medium, device-wide or by name, gets the wipe step; a drive's cover or a card tray does not. _Requirements: 6.1, 6.2_
- [x] 13. Links, not cached data: researched links only, Oregon E-Cycles by ZIP, a card with no ZIP, nothing of the ZIP but the code. Property 18. _Requirements: 7.1, 7.2, 7.3, 7.4_
- [x] 14. The stage (`run.py`): template read from the PartsList's source, no source means names and kinds, an unreadable template stops the stage, outputs validated against the schemas, `safety` not a stand-in. Property 11. _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_
- [x] 15. Test devices and examples: HDD, swollen power bank, CRT, mouse with a coin cell, power brick, and the four example folders. _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_
- [x] 16b. A battery that a template or a guess supplies, with no evidence in the PartsList, is marked "Possible lithium cell ... check" and kept (`rules._unconfirmed_lithium`, tests `__safety_1_10`). Property: a guess never removes a lithium finding. Test helper parts are now `cited`. _Requirements: 1.10_
- [ ] 16. The model call (spec input requirement 2): prompt, request, replay fixture, and a call to `merge_model_findings` with a card for a job that the merge blocks. Deferred: it adds a fixture key to the demo chain. Not covered by a numbered criterion (see "Deferred" in `requirements.md`).
- [x] 17. Checks: `ruff check`, `ruff format --check`, `pyright`, the full pytest on the build box, `python3 scripts/kiro/traceability.py`. Test files keep every test of the old names under the new ids; no test was weakened.
