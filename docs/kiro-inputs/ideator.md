# Spec input: ideator

Paste the section below into a new Kiro spec (requirements-first) named `ideator`. This is the product's main differentiator, so it gets the most PBT.

---

Build the conversational Ideator.

- **Inputs:** a `PartsList`, a `SafetyReport` and a `UserInventory`.
- **Output:** one `BuildIdeas` per chat round (`schemas/build_ideas.schema.json`).
- **End:** the chat finishes when the user commits to a `ChosenBuild` (`schemas/chosen_build.schema.json`).

**Requirements (EARS).**

1. ON the first round, THE Ideator SHALL propose at least one idea per tier:
   - tier 0: parts only;
   - tier 1: plus at most 3 cheap extras, each with an estimated cost;
   - tier 2: needs a tool the user does not have.
2. THE validator SHALL reject an idea when it:
   - uses a part id that is not in `PartsList.parts` or `UserInventory.extras`;
   - uses a part id listed in `SafetyReport.forbidden_parts`;
   - breaks a tier's extras limit;
   - is a weapon or a high-voltage build;
   - is powered by a salvaged cell.

   Each rejected idea moves to `rejected` with its reason.
3. THE UI SHALL show the rejected ideas with their reasons. The demo depends on it.
4. THE Ideator SHALL keep the full history of rounds, so that "like idea 2, but without drilling" works.
5. THE Ideator SHALL use one model and one effort level for the whole conversation, so the prompt cache survives. Three Opus rounds cost about $0.11.
6. WHEN the user chooses an idea, THE system SHALL freeze it as a ChosenBuild snapshot.

**Properties for PBT.** Generate random PartsLists, inventories and forbidden sets, plus random ideas, and check that:

- the validator accepts an idea exactly when its parts are a subset of (parts ∪ inventory) minus forbidden, and its tier rules hold;
- tier 0 ideas never have extras;
- no accepted idea names a forbidden part.

**Out of scope.** Writing the manual.
