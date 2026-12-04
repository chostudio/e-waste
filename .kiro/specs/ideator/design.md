# Design: ideator

Tenet 3 sets the shape: the model proposes and reports evidence, code decides. The model never writes the final
`BuildIdeas`; the validator does.

## Files

```
backend/agents/ideator/
  prompt.md      version, model sonnet-5.5, effort, system prompt (the three tiers, the closed world, the flags)
  validator.py   pure: proposals + PartsList + SafetyReport + UserInventory + round -> BuildIdeas payload
  request.py     pure: the user turn (the three artifacts as JSON and the lists code worked out)
  run.py         Ideator output model, prompt_inputs, run(job, inputs)
  tests/         validator properties (Hypothesis), request and stage tests in replay mode
fixtures/ideator/<sha256>.json   the demo request's seeded fixture (proposals of the demo file)
```

## Data flow

```
PartsList, SafetyReport, UserInventory
   -> request.blocks()                      the user turn, with the lists code derived
   -> llm.run("ideator", ..., Ideator)      Ideator = {proposals: [Proposal]} + validator rules
   -> validator.validate(proposals, ...)    split into ideas and rejected, round attached
   -> jobs.validation.validate("build_ideas", payload)    JSON Schema, second check (contracts.md)
```

`Ideator` is a Pydantic model whose `model_validator` runs the validator with the call's inputs (read from a
context variable `run` sets around `llm.run`, as the Manual does) and raises when:

- no proposal is accepted (the schema needs one idea);
- the proposals lack a tier, or two share an `idea_id`.

A live answer that breaks one gets the layer's one repair retry. A replayed one fails the stage with the problems.
Individual rejections are not errors: they are the product (tenet 4).

## Proposal

`Proposal` extends the generated `BuildIdea` and changes two things: `extras` has no `max_length` (the
validator, not the schema, refuses a fourth extra), and a `hazard_flags: list[Literal["weapon",
"high_voltage", "salvaged_cell_power"]]` field with default `[]` holds the model's evidence. `hazard_flags` is
dropped when an idea is accepted. The model's output schema is `Ideator.model_json_schema()`; it goes into the
fixture key, so a change to either class is a deliberate re-seed.

## Validator

All functions take plain dicts (the artifacts as stored) and return plain data.

```python
REASON_ORDER = ("unknown_part", "forbidden_part", "too_many_extras", "missing_tool",
                "weapon_or_high_voltage", "powered_by_salvaged_cell")

def check(proposal, world) -> Rejection | None   # the first reason that applies
def validate(proposals, parts_list, safety_report, user_inventory, *, round) -> dict
```

`World` (a frozen dataclass built once) holds `part_ids`, `inventory_ids`, `forbidden`, `owned_tools` (normalised:
`strip().casefold()`), `high_voltage_parts` and `salvaged_cell_parts` (part ids a SafetyReport finding classes
that way).

| Reason | Fires when |
|---|---|
| `unknown_part` | an id in `parts_used` is outside `part_ids ∪ inventory_ids`; or an extra's `inventory_id` is outside `parts_used` or `inventory_ids` |
| `forbidden_part` | an id in `parts_used` is in `forbidden` |
| `too_many_extras` | tier 0 with any extra; tier 1 or 2 with more than 3 |
| `missing_tool` | tier 2 and no tool of the idea is outside `owned_tools` |
| `weapon_or_high_voltage` | `weapon` or `high_voltage` in `hazard_flags`; or a used part is in `high_voltage_parts`; or the title or pitch matches the weapon words |
| `powered_by_salvaged_cell` | `salvaged_cell_power` in `hazard_flags`; or a used part is in `salvaged_cell_parts` |

The model can only make the last two reasons fire more often, never fewer: a flag raises a rejection, and code's
own reading of the SafetyReport does not depend on the flag. An idea passes exactly when no row fires, which is
the property the tests check against an oracle written independently of `check`.

`validate` builds a `BuildIdea` model only for accepted proposals, so a proposal with a fourth extra never meets
the schema's `maxItems`. Any other schema fault (a bad `idea_id`, a pitch over 140 characters) is caught earlier,
by the `Proposal` model, as a validation error of the model's answer.

## Round

`run` sets `round` to the round of `fixtures/demo/ideator_round1_proposals.json` for a replay job (2: the example
chain records the full demo's second round, so `ChosenBuild.chosen_in_round` stays equal to its example), and to
`latest build_ideas round + 1` or 1 otherwise. The demo file's proposals are the seeded fixture's answer.

## Model settings

`prompt.md`: `model: sonnet-5.5`, `thinking: adaptive`. A live call on an account without the 5.5 quota maps the
logical name to `global.anthropic.claude-sonnet-4-6` through `BEDROCK_MODEL_IDS` (README, "Model calls and
replay"). The fixture key holds the logical name, so a stand-in call records under the same key.

## Properties (Hypothesis, inputs drawn from the generated models)

- P1 (requirements 2.1 to 2.9): the validator accepts a proposal exactly when the oracle says so.
- P2 (2.1, 2.3, invariant 1): no accepted idea names an id outside `parts ∪ inventory`, nor a forbidden id.
- P3 (2.4, invariant 2): every accepted tier 0 idea has no extras, every accepted tier 1 or 2 idea has at most 3.
- P4 (2.5): every accepted tier 2 idea names a tool missing from `UserInventory.tools`.
- P5 (2.2, invariant 2): in an accepted idea each extra's `inventory_id` is in its `parts_used` and in the inventory.
- P6 (2.8): the reported reason is the first of the order that applies.
- P7 (3.1, 3.2): every proposal ends up exactly once, in `ideas` or in `rejected`, in order; the payload keeps the
  schema.
- P8 (2.6, 2.7): a hazard flag or a classed part always rejects; a clean idea never gets these two reasons.

Stage tests (replay mode, no network): the demo proposals give the example's three ideas and two rejections
(4.3); the demo job runs `ideator` for real and reaches `ready`; a stage that is a live job with no fixture
fails with the missing key; the output model rejects an answer with no accepted idea, a missing tier or a
repeated id (1.2, 3.4).
