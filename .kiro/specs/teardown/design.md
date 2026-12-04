# Design: Teardown

## Overview

The Teardown is a code-planned lookup followed by one model call. Code finds the guides and the template; the model extracts steps, parts and `access_path`; code rejects an extraction that does not hold together, then settles what it knows better than the model. The model never writes `source_match`, the iFixit references, `salvage_value`, `reusable_as`, `basis` of an uncited part, or which template parts a device lacks.

```
VerifiedProduct + Job.template_category
   │
   ▼  run.find        ifixit.find_guides / ifixit.guide (replay records) + templates/categories/<c>.json
   ▼  request.blocks  product, one block per guide (S1, S2, ...), the template (T1); Guide block keyed by ids
   ▼  llm.run         Teardown = generated PartsList + rules.problems (repair retry on failure)
   ▼  rules.settle    variants.apply, source_match, guide references, tools, salvage, basis
   ▼  jobs.validation.validate  (JSON Schema, with the if/then the generated model drops)
PartsList
```

## Components

| Module | Role | Requirements |
|---|---|---|
| `agents/tools/ifixit.py` | replay-only client: `find_guides`, `guide`, record checks (references only) | 1.1, 1.5, 2.2 |
| `agents/llm/guard.py`, `agents/tools/records.py` | refuse to store 8 or more words of carried iFixit text | 2.1 |
| `agents/tools/template_match.py` | pure matcher: longest alias wins; tie or none gives no template | 9.1 |
| `agents/teardown/run.py` | `find`, `template_category`, `Teardown` validator, `run` | 1.1, 4.1, 5.7, 9.4, 10.1, 10.2 |
| `agents/teardown/request.py` | the model request; guide text only by identity | 3.2, 4.2, 4.3, 9.3, 10.1 |
| `agents/teardown/rules.py` | `problems` (reject), `settle` (fill in), `pointers` | 1.2, 1.3, 1.4, 3.1, 5.1 to 5.6, 6.1 to 6.3, 7.1, 7.2, 9.2 |
| `agents/teardown/variants.py` | variant rules of three templates; `dropped`, `apply` | 11.1 to 11.6 |

## Data flow details

- **Pointers.** A source string is `S1#step4`, `S1#step4-6`, `S1#line123`, `T1` or a comma list of these; `rules.pointers` parses it. An anchor into a guide is checked against the guide's record; a record that leaves steps or lines out (a seeded one) can only have its form checked.
- **Validation context.** `rules.problems` runs as a Pydantic validator inside `Teardown`. The rules that compare with the request read `Found` from a context variable that `run` sets around `llm.run`; `seed_fixture` validates without it.
- **Settling order.** `variants.apply` runs first, so that the later steps see the list the user will get. It only removes: it never re-adds a part the model left out.
- **Variant evidence.** `variants.evidence` joins the product's category and model on one line and gives each spec its own line, lower-cased. A rule reads lines, not photos. The drive rule reads the category and model line first, and the mouse rule skips it (11.5, 11.6); a mention that a negator precedes in its clause does not count.
- **Demo job.** The demo's template (`hdd_35`) has no variant rule, and `settle` is unchanged for it, so the seeded fixture and its key do not move. Variant rules run after the model call, so no prompt, schema or fixture key changed with this spec.

## Correctness properties

Property-based tests live in `agents/teardown/tests/` (`test_rules.py`, `test_variants.py`, `test_properties.py`) and `agents/tools/tests/`.

1. **Answers that follow the rules pass and settle to a valid PartsList.** For every list built to follow the rules, `problems` is empty and `settle` output validates against the schema. _Validates: Requirements 5.7, 6.2_
2. **No cycle passes.** Adding a back edge to any `access_path` chain gives a problem naming the cycle, and every list that passes has a topological order. _Validates: Requirements 5.4_
3. **Every pointer resolves.** A list that passes names only sources it lists, each part has a resolving source or `basis` `inference` or `template`, and no part with no basis and a dangling source passes. _Validates: Requirements 5.1, 6.3_
4. **Cited steps and lines exist.** A step above the guide's step count, or a line the guide lacks, never passes. _Validates: Requirements 5.2, 5.3_
5. **The source level is code's.** For every combination of guides found, template settled and claimed `source_match`, `settle` writes the level, `template` or `none` by the priority, and `problems` flags a claim other than `template` exactly when there is no guide and a template. _Validates: Requirements 1.2, 1.3_
6. **The matcher.** For any category text and any set of templates, the chosen template's longest matching alias is longer than every other template's; a tie or no match gives no template and lists the options. _Validates: Requirements 9.1_
7. **One template source or none.** `sources` holds the settled template once with its `ref`, or none after "none of these"; a second template source never passes. _Validates: Requirements 9.2, 10.1_
8. **Salvage follows the template.** Each part the template lists takes its `salvage_value` and `reusable_as`; with no template every part is `low` with no reuse, and an end-to-end replay of a "none of these" job ends with only such parts and no template source. _Validates: Requirements 7.1, 7.2, 10.1, 10.2_
9. **Settling is idempotent.** `settle(settle(x)) == settle(x)`, the result still passes `problems`, and every part is cited or marked `inference` or `template`. _Validates: Requirements 1.4, 6.1_
10. **A pointer text reads back.** For every list of source ids with step, range or line anchors, `pointers` returns those ids and anchors, and no text makes it raise. _Validates: Requirements 5.1_
11. **No iFixit text is stored.** A recorded Teardown answer that repeats 8 or more consecutive words of the carried guide text is refused and writes no fixture; 7 words pass. For any two guide texts the fixture key is the same. _Validates: Requirements 2.1, 4.2_
12. **Tools reach `tools_required`.** Every name in a guide's tools list is in the settled list, and the model's entries stay first. _Validates: Requirements 3.1_
13. **Dropping parts closes.** For any set of parts to drop, `apply` leaves no `access_path` entry, fastener or hazard that names them, keeps the other parts field by field, leaves a list that still follows the rules, is idempotent and does not change its input. _Validates: Requirements 11.2_
14. **A variant rule stays inside its template.** For any evidence, a rule names only parts its template lists, never the whole list, and never both sides of the drive split; a template with no rule, or no product, drops nothing. _Validates: Requirements 11.1, 11.3_
15. **A name alone drops no battery part.** For any category and model text drawn from the rule words, and no specs, no part with a lithium or button-cell template hazard is dropped. _Validates: Requirements 11.6_

Example-based tests cover Requirements 1.1, 1.5, 2.2, 3.2, 4.1, 4.3, 5.5, 5.6, 9.3, 9.4, 10.2 and the rules of each variant template (11.1, 11.3, 11.5, 11.6). A drift test reads every template note that holds a `Variant rule` and fails when `variants.RULES` lacks the template, or its parts list names a part the rule cannot drop. _Validates: Requirements 11.4_

## Traceability: requirement to code to test

Test names end in the requirement ids (`__teardown_5`, `__teardown_11_2`); older tests use the whole requirement number.

| Requirement | Code | Tests |
|---|---|---|
| 1.1 | `run.find`, `ifixit.find_guides` | `test_the_demo_guides_come_from_seeded_reference_records__teardown_1`, `test_a_product_with_no_search_record_fails_naming_the_tool__teardown_1` |
| 1.2, 1.3 | `rules.settle`, `rules._match_problems` | property 5, `test_source_match_is_the_level_the_guides_were_found_at__teardown_priorities`, `test_a_match_to_a_guide_is_rejected_when_the_request_carried_none__teardown_priorities` |
| 1.4 | `rules.settle` | `test_an_ifixit_source_takes_its_references_from_the_guide_record__teardown_1`, `test_a_reference_the_guide_record_lacks_is_removed_from_its_source__teardown_1`, property 9 |
| 1.5 | `ifixit._replay_only`, `records.read_record` | `agents/tools/tests/test_ifixit.py` (`..._llm_replay_12`, `..._teardown_1`), `test_a_job_that_is_not_a_replay_job_cannot_read_a_guide_yet__teardown_1` |
| 2.1 | `llm.guard.refuse_ifixit_text` | property 11, `agents/tools/tests/test_ifixit.py` (`..._llm_replay_8`) |
| 2.2 | `ifixit.check_guide_record` | `test_a_guide_record_holds_references_only__llm_replay_12` |
| 3.1 | `rules.settle` | `test_every_tool_in_a_guides_tools_list_reaches_tools_required__teardown_3`, property 12 |
| 3.2 | `request._cautions`, `request._tools` | `test_the_tools_list_and_the_caution_lines_reach_the_request__teardown_3`, `test_the_demo_request_says_what_its_seeded_records_do_not_know__teardown_3` |
| 4.1 | `run.run` | `test_the_demo_job_replays_the_seeded_example__teardown_1` |
| 4.2, 4.3 | `request.blocks` | `test_a_guide_is_keyed_by_its_ids_and_its_text_goes_only_to_the_live_request__teardown_4`, property 11 |
| 5.1 to 5.3 | `rules._pointer_problems`, `_reference_problems` | `test_an_extraction_whose_references_do_not_hold_is_rejected__teardown_5`, `test_every_line_id_exists_in_the_guide__teardown_5`, properties 3, 4, 10 |
| 5.4, 5.5, 5.6 | `rules._cycle`, `_order_problems` | property 2, `test_a_line_counts_at_its_step_in_the_step_order__teardown_5` |
| 5.7 | `run.Teardown` | `test_an_answer_that_breaks_a_rule_against_the_request_fails_the_replay__teardown_4_5`, property 1 |
| 6.1 to 6.3 | `rules.settle`, `_template_problems`, `cited` | `test_a_part_without_a_citation_carries_basis_inference__teardown_6`, `test_a_template_part_carries_basis_template_and_only_it_does__teardown_6`, `test_an_ungrounded_part_is_rejected__invariant_3`, property 3 |
| 7.1, 7.2 | `rules.settle` | `test_salvage_value_and_reuse_come_from_the_template_even_with_a_guide__teardown_7`, `test_with_no_template_every_part_is_low_with_no_reuse__teardown_7`, property 8 |
| 9.1 | `template_match.match_template` | `agents/tools/tests/test_template_match.py`, property 6 |
| 9.2 | `rules._template_problems` | `test_the_template_source_names_the_settled_template__teardown_9`, property 7 |
| 9.3, 9.4 | `request._template`, `run.template_category` | `test_the_request_carries_the_jobs_settled_template__teardown_9`, `test_the_demo_request_seed_fixture_computes_is_the_one_the_demo_job_makes__teardown_9` |
| 10.1, 10.2 | `request._template`, `rules.settle` | `test_after_none_of_these_the_request_carries_no_template__teardown_9`, `test_after_none_of_these_no_template_source_is_listed__teardown_9`, property 8 |
| 11.1 to 11.6 | `variants.py`, `rules.settle` | `tests/test_variants.py`, properties 13 and 14 |

## Decisions and limits

- **Variant rules in code, not in the model.** The notes in the templates are prose, and the request already shows them to the model. A model that skips a note would leave a coin cell on a mouse that has none, so code decides from the product's evidence. The cost is one rule function per template; a structured field in `category_template.schema.json` would remove it (`variants.py` says so). Code only removes parts: a part that a rule keeps but the model left out stays out.
- **The router's power input.** The rule needs the specs to "give the power input as a DC adapter". Code reads a spec whose key contains `power` and whose value contains the word `dc`; a differently named key keeps the battery, which is the safe side.
- **Parts the template does not list** keep the model's `salvage_value` and `reusable_as` (`settle`). The input says to take them from the template; a part with no template entry has nothing to take.
- **Step order** is checked only between parts that cite the same guide; a pointer into a seeded record that holds no steps cannot be ordered.
