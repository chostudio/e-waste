# Tasks: Teardown

The Teardown was written before this spec. Tasks 1 to 9 name what exists and the tests that hold it; task 10 is the one this spec added after tracing every requirement to code. Test names carry the requirement ids (`__teardown_5`, `__teardown_11_2`).

- [x] 1. iFixit client, replay side: `find_guides` and `guide`, records of references only, missing record names tool and key, a live job fails with `LiveIfixitNotBuilt`. _Requirements: 1.1, 1.5, 2.2_
- [x] 2. Refuse to store carried iFixit text (`llm/guard.py`, `tools/records.py`), and wire it to the Teardown's recorded answer: a copy of 8 words is refused, 7 pass. Property test over the run length. _Requirements: 2.1_
- [x] 3. Request (`request.py`): product, one block per guide with its tools list and caution lines, the template as `T1`, a `Guide` block keyed by `(guideid, revisionid)`; none of the template when the user picked "none of these". _Requirements: 3.2, 4.2, 4.3, 9.3, 10.1_
- [x] 4. Rules (`rules.py`, `problems`): pointers resolve, steps and lines exist, part references exist, no cycle, full chain, step order, one template source, basis. Property tests for cycles, pointers, steps and lines, and for the pointer text. _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 6.2, 6.3_
- [x] 5. Settling (`rules.py`, `settle`): `source_match` by priority, guide references from the record, tools list, salvage from the template or `low`, basis `inference` for an uncited part. Property tests for the source level, salvage, tools, template source and idempotence. _Requirements: 1.2, 1.3, 1.4, 3.1, 6.1, 7.1, 7.2_
- [x] 6. The stage (`run.py`): one `llm.run` call with the rules as the output model's validator, the request reaching the validator by context variable, the matcher's result when the job has no template. _Requirements: 4.1, 5.7, 9.4_
- [x] 7. Template matcher (`tools/template_match.py`): the longest alias wins, a tie or no match gives the options. Property test against an independent oracle. _Requirements: 9.1_
- [x] 8. Template source: exactly one `kind: "template"` entry with `ref`, none after "none of these"; end-to-end replay of a "none of these" job ends with only `low` parts. _Requirements: 9.2, 9.3, 10.1, 10.2_
- [x] 9. Demo job: seeded guide records and the seeded answer under the demo request key. _Requirements: 1.1, 4.1_
- [x] 10. Variant rules (`variants.py`): drop the template parts a device lacks, from the product's category, model and specs, and what names them; `settle` applies it first. The code was missing: a mouse that says "1 AA battery" kept `coin_cell` and `rechargeable_cell`. Property tests for the closure of a drop and for a rule staying inside its template; a drift test between the template notes and the table. _Requirements: 11.1, 11.2, 11.3, 11.4_
- [x] 10b. Variant rules made safe: the drive rule reads the category and model line before the specs and skips negated mentions; the mouse rule reads the specs only, so a model name such as "AA-100" cannot drop a cell; property 15. `test_variants.py` asserted the old behaviour (an "SSD cache" spec turning a hard drive into an SSD); it is corrected. _Requirements: 11.5, 11.6_
- [x] 14. Game controller template: the alias "gaming controller" settles the template. _Requirements: 9.5_
- [x] 15. Confirm screen template picker for live jobs (`liveConfirmBody`). _Requirements: 9.6_
- [x] 16. Nova-only output ceiling for the Teardown (`llm/nova.py`, `NOVA_MAX_TOKENS`), outside the keyed request; tests that the key is unchanged and other stages keep their ceiling. _Requirements: 12.1, 12.2, 12.3_
