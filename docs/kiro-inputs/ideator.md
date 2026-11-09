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
