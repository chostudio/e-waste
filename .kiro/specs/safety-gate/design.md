# Design: Safety gate

## Overview

The gate is three pure modules and one stage. Rules decide; a model may only add. Nothing here calls the network or a model, so Hypothesis can test every property below over drawn PartsLists.

```
PartsList ──┐
            ├─▶ run.py: template_hazards(PartsList.sources) ─▶ rules.evaluate ─▶ SafetyReport
template ───┘                                                        │
 hazards                       rules.merge_model_findings ◀─ model findings (call deferred)
                                                                     │ blocked?
                                                     handoff.card(findings, PartsList, job.zip)
                                                                     ▼
                                    SafetyReport (+ disposal) and DisposalHandoff, each validated twice
```

## Components

| Module | Role | Requirements |
|---|---|---|
| `backend/agents/safety/rules.py` | `ROWS` (the policy table), `evaluate` (template hazards, then PartsList hazard kinds, then part names; one finding per target and class; `damaged_lithium` replaces `lithium_cell`), `merge_model_findings`, `SEVERITY` | 1.1 to 1.9, 2.1, 2.2, 3.1 to 3.3, 4.1, 5.1, 5.2, 6.1, 6.2 |
| `backend/agents/safety/handoff.py` | `card`: reason, do now, do not, drop-off links, manufacturer contact; one card per `block_job` class | 4.2 to 4.8, 4.10, 7.1 to 7.4 |
| `backend/agents/safety/run.py` | `run(job, inputs)`: reads the template the PartsList names, runs the rules, writes the card of a blocked report, validates | 8.1 to 8.4 |
| `backend/config/settings.py` | `DEFAULT_STANDINS` holds no `safety` | 8.5 |
| `.kiro/steering/safety-policy.md` | the table that `ROWS` must equal | 1.1 |

## Data flow details

- **Order of rules.** `evaluate` collects every rule that fired as `(target, class, own step)`: template hazards first, then PartsList hazard kinds, then part names. The first finding for a `(target, class)` is kept, so a template's own `required_step` beats the row's text (1.3, 1.5). A step that is empty or only blank counts as none.
- **Damaged lithium.** A damage word in a hazard kind or part name makes the target `damaged_lithium` when the target is already a lithium cell or the text names a battery. It replaces `lithium_cell` on the same target, step included, because the two steps disagree (1.6). The patterns err towards a finding: a negated "not swollen" still blocks.
- **Lithium.** `_names_lithium` matches chemistry (Li-ion, LiPo, 18650), "lithium" and "rechargeable battery"; a coin cell has its own row (`button_cell`, `warn`) and is not lithium unless the text names a lithium chemistry (1.7).
- **Model merge.** `merge_model_findings` takes valid findings, takes the outcome from the finding's class row, drops a finding that repeats a `(target, class)` or sits below the most severe rule outcome on its target, and lets a model `damaged_lithium` replace a `lithium_cell`. It recomputes `job_outcome` and `forbidden_parts` with the helper that `evaluate` uses. A report that becomes blocked needs a card from `handoff.card`, which has one for every `block_job` class; because the merge takes the outcome from the row, no other class can block (3.3, 4.10).
- **Card.** `handoff.card` picks the most urgent blocking class (`CARDS` order: damaged lithium, CRT, microwave, refrigerant, smoke detector). The only ZIP-dependent choice is whether Oregon E-Cycles is offered (ZIP starts with 97, or none). Every link is a source of `docs/research/10-safety-impact.md`; nothing from a locator is stored (7.1 to 7.4).
- **Stage.** The template ref must resolve to a file inside `templates/categories/`. A missing, outside or unreadable ref raises `TemplateError`, which fails the job, because going on without the hazards would pass a device the template calls dangerous (8.3). `run` validates with the JSON Schemas as well as the models, since the generated models drop the schemas' `if`/`then` (`contracts.md`).

## Correctness properties

Property tests are in `backend/agents/safety/tests/` and draw from the generated models (`helpers.cases`) as `testing.md` says. Test names end in `__safety_<requirement>_<criterion>`.

1. **Table order.** The outcomes of `ROWS`, in table order, never get less severe, and every outcome of `SEVERITY` has a row. _Validates: Requirements 1.1_
2. **Every template hazard counts.** For every PartsList and template hazard list, each hazard of `device` or of a present part yields a rule finding with the hazard's class, with its own step when it gave a non-blank one, unless `damaged_lithium` on the same target stands in for `lithium_cell`. _Validates: Requirements 1.3_
3. **A blank step is no step.** For every whitespace-only `required_step`, the finding carries the row's text. _Validates: Requirements 1.3_
4. **One finding each.** For every input, `(target, hazard_class)` is unique, every finding is a rule finding with `rule_id` equal to its class, and the report validates as a SafetyReport. _Validates: Requirements 1.5, 1.8_
5. **A damaged cell is never also intact.** For every lithium name beside any damage word, in the name or in a hazard kind, with or without a template that lists the cell, the target has exactly `damaged_lithium`. _Validates: Requirements 1.6_
6. **Lithium is never below `warn_constrain`.** For every part name or hazard text that names a lithium chemistry among arbitrary context words, the target has exactly one lithium finding, `warn_constrain` or `block_job`, and it is forbidden exactly when it is `warn_constrain`. _Validates: Requirements 1.7_
7. **Order and repetition do not matter.** For every input, permuting parts and PartsList hazards gives the same `(target, class, outcome)` set, the same `job_outcome` and the same forbidden set; evaluating twice gives equal reports. _Validates: Requirements 1.8_
8. **More evidence never lowers.** For every input, adding a part, a PartsList hazard or a template hazard leaves the most severe outcome of every target the same or more severe, and never unblocks a job or frees a part. _Validates: Requirements 1.9_
9. **Blocked if and only if.** `job_outcome` is `blocked` exactly when some finding is `block_job`. _Validates: Requirements 4.1_
10. **Forbidden equals constrained.** `forbidden_parts` is the set of `block_part` and `warn_constrain` targets, each once. _Validates: Requirements 5.1, 5.2_
11. **No template is an empty template.** For every PartsList, `evaluate(p, None)` equals `evaluate(p, [])`. _Validates: Requirements 8.2_
12. **A model never lowers a rule.** For every report and every list of model findings (any class, target and outcome), each kept model finding is at least as severe as the strongest rule finding on its target, and a target's most severe outcome never falls. _Validates: Requirements 3.1_
13. **A model changes no rule finding.** After a merge every rule finding is unchanged, or is a `lithium_cell` replaced by a model `damaged_lithium` on the same target. _Validates: Requirements 3.2_
14. **A model's outcome is its row's.** After a merge every finding's outcome equals its class's row outcome. _Validates: Requirements 3.3_
15. **Merge keeps the report's shape.** After a merge, `(target, class)` is unique, a target never holds a damaged and an intact lithium finding, model findings have no `rule_id`, and every model finding that is not a repeat, not below a rule and not an intact cell beside a damaged one is present. _Validates: Requirements 2.1_
16. **The merged report follows 4.1 and 5.1, and a card exists.** For every merge, the report validates, `job_outcome` and `forbidden_parts` hold as in 9 and 10, and a blocked report gets a valid card. _Validates: Requirements 2.2, 4.10_
17. **Every blocked report gets a valid card.** For every blocked report from `evaluate` and every ZIP of five digits or none, the card validates against the DisposalHandoff schema and model. _Validates: Requirements 4.2_
18. **The card holds nothing of the ZIP but the code.** For every ZIP and blocking class, the card carries no locator data derived from the ZIP. _Validates: Requirements 7.4_

Example-based tests cover Requirements 1.1, 1.2, 1.4, 1.6, 4.3 to 4.9, 6.1, 6.2, 7.1 to 7.3, 8.1 to 8.5 and 9.1 to 9.6; `tasks.md` lists the test of each.

## Decisions and limits

- **The model pass is not called.** It needs a prompt, a replay fixture keyed by the request, and a decision on what the model sees. The demo's fixture keys must not change, so the call waits. The merge is built and tested now because it holds the safety rule (3.1): whoever wires the call cannot get the rule wrong.
- **The model's outcome is ignored.** A model finding names a target, a class and a step; the outcome comes from the table. Otherwise a model could mark a lithium cell as a note (3.3) or block a job with a class that has no card (4.10).
- **Patterns err towards a finding.** A damage word beside a battery blocks even in "not swollen"; a missed block is the worse mistake. The model pass is meant to catch what the patterns miss. A part named only "Battery", with no chemistry and no template, gets no rule finding: an alkaline cell is not a hazard, and the gate cannot tell.
- **A hazard for an absent part adds nothing.** A template covers the variants of its category; a mouse with a coin cell has no rechargeable cell (1.3).
- **The gate does not look up drop-off sites.** The research names no locator the app may query, so the card links to program pages and says that they are not site finders (7.1).
