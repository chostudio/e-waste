# Spec input: ideator

Paste the section below into a new Kiro spec (requirements-first) named `ideator`. This is the product's main differentiator, so it gets the most PBT.

---

Build the conversational Ideator.

- **Inputs:** a `PartsList`, a `SafetyReport` and the latest `UserInventory` version. A user who declared nothing has an empty inventory, which the orchestrator writes when segment 2 starts (the `orchestrator` spec input, requirement 13). With an empty inventory, tier 1 extras carry no `inventory_id`, and every tool counts as missing.
- **Output:** one `BuildIdeas` per chat round (`schemas/build_ideas.schema.json`).
- **End:** the chat finishes when the user commits to a `ChosenBuild` (`schemas/chosen_build.schema.json`).

**Requirements (EARS).**

1. ON the first round, THE Ideator SHALL propose at least one idea per tier:
   - tier 0: parts only;
   - tier 1: plus at most 3 cheap extras, each with an estimated cost;
   - tier 2: needs a tool the user does not have.
2. THE validator SHALL reject an idea, with the reason in brackets, when it:
   - uses a part id that is not in `PartsList.parts` or `UserInventory.extras` (`unknown_part`);
   - has an extra whose `inventory_id` is missing from its own `parts_used` or from `UserInventory.extras` (`unknown_part`). Every other `inv_` id in `parts_used` is a free item the user already owns;
   - uses a part id listed in `SafetyReport.forbidden_parts` (`forbidden_part`);
   - breaks a tier's extras limit: none for tier 0, at most 3 for tier 1 (`too_many_extras`);
   - is tier 2 but names no tool missing from `UserInventory.tools`, compared case-insensitively after trimming (`missing_tool`);
   - is a weapon or a high-voltage build (`weapon_or_high_voltage`);
   - is powered by a salvaged cell (`powered_by_salvaged_cell`).

   Each rejected idea moves to `rejected` with its reason. These are invariants 1 and 2 in `.kiro/steering/contracts.md`.
3. THE UI SHALL show the rejected ideas with their reasons. The demo depends on it.
4. THE Ideator SHALL keep the full history of rounds, so that "like idea 2, but without drilling" works.
5. THE Ideator SHALL use one model and one effort level for the whole conversation, so the prompt cache survives. Three Opus rounds cost about $0.11.
6. WHEN the user chooses an idea, THE system SHALL freeze it as a ChosenBuild snapshot.

**Properties for PBT.** Generate random PartsLists, inventories and forbidden sets, plus random ideas, and check that:

- the validator accepts an idea exactly when its parts are a subset of (parts ∪ inventory) minus forbidden, and its tier rules hold;
- tier 0 ideas never have extras;
- no accepted idea names a forbidden part;
- every accepted tier 2 idea names at least one tool missing from `UserInventory.tools`;
- in every accepted idea, each extra's `inventory_id` appears in its `parts_used` and in `UserInventory.extras`.

**Out of scope.** Writing the manual.

---

## Slice scope: the second message

For the one-device slice (`SLICE.md`), paste this as the next message, after the input above.

```text
Scope for this spec: the validator only.

Build requirement 2 for the four reasons that code can decide: unknown_part, forbidden_part,
too_many_extras and missing_tool. The other two reasons (weapon_or_high_voltage,
powered_by_salvaged_cell) need the model round, which comes later. Requirement 6 already exists:
POST /api/jobs/{id}/choose in backend/jobs/views.py.

Move requirements 1, 3, 4, 5 and the two later reasons to a final section of requirements.md headed
"## Deferred (after the slice)", as plain bullets that keep their original numbers in the text, with no
"### Requirement" heading, acceptance criteria, design detail or tasks. The spec-traceability hook
reports every numbered criterion that no task covers, so only what is built now gets a heading.

Where the code goes (.kiro/steering/structure.md, "A stage is run(job, inputs)"):

- backend/agents/ideator/validator.py: a pure module with no Django import. It takes the raw
  proposals, the PartsList, the SafetyReport and the UserInventory, and returns a BuildIdeas payload:
  accepted ideas in "ideas", each rejected one in "rejected" with its title, its reason and a "detail"
  sentence that names the part ids, the number of extras or the tools at fault.
- backend/agents/ideator/run.py: run(job, inputs). The model round does not exist yet. For a demo job
  (job.replay) it reads the round's raw proposals from fixtures/demo/ideator_round1_proposals.json and
  returns {"build_ideas": ...} from the validator. For any other job it raises with the message
  "the Ideator's model round is not built yet". "round" is the round of the proposals file (2 for the
  demo: it replays the full demo's second round), so the ChosenBuild stays equal to its example.
- Delete "ideator" from DEFAULT_STANDINS in backend/config/settings.py.

A raw proposal has the BuildIdea fields but may break the schema, for example with more than 3 extras:
catching that is the validator's job. So read proposals as plain dicts, and build BuildIdea models
(backend/contracts/build_ideas_schema.py) only for the accepted ideas.

When several reasons apply to one idea, report the first in this order: unknown_part, forbidden_part,
too_many_extras, missing_tool.

Done when:
- the five proposals of the fixture give the three ideas and the two rejections of
  schemas/examples/hdd_demo/build_ideas.json, with the same round and the same reason values (the
  detail wording is yours);
- every property in "Properties for PBT" that concerns the four reasons is a Hypothesis test drawing
  PartsList, UserInventory and SafetyReport from the generated models in backend/contracts/;
- "cd backend && uv run ruff check . && uv run pytest -q" passes, the demo-job tests in
  backend/jobs/tests/ included.
```
