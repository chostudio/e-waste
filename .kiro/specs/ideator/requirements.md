# Requirements: ideator

Source: `docs/kiro-inputs/ideator.md` (requirements 1 to 6 of the input, EARS), `.kiro/steering/contracts.md`
(invariants 1 and 2) and `docs/kiro-inputs/SLICE.md` (the four reasons code decided first). This spec turns the
`ideator` stand-in into a real stage: a model round that proposes ideas, and a pure validator that decides which
of them the user may see as buildable. The input's numbering is kept in the text where a requirement here
covers one of its.

## Glossary

- **Proposal**: one raw idea as the model wrote it. It has the fields of a `BuildIdea`, but it may break the
  schema's limits (more than 3 extras) and it carries `hazard_flags`, the model's evidence for the two reasons
  that only a reading of the idea can find.
- **Closed world**: an idea names only ids of `PartsList.parts` and `UserInventory.extras`, and none of
  `SafetyReport.forbidden_parts`.
- **Validator**: `agents/ideator/validator.py`, a pure module (no Django, no model layer) that turns the
  proposals into one `BuildIdeas` payload.

### Requirement 1: The model round

**User story:** As a maker with a dead device, I want ideas that are built from my own parts, so that I can
choose one to build.

#### Acceptance criteria

1. WHEN the Ideator stage runs for a job, THE Ideator SHALL send one model request that holds the `PartsList`,
   the `SafetyReport`, the latest `UserInventory` and the lists that code worked out from them (the part ids the
   idea may use, the forbidden ids, the inventory ids, the tools the user has), and SHALL read the answer as
   proposals through `llm.run` with `replay=job.replay`. (Input 1, 5)
2. WHEN the round is the first of a job, THE Ideator SHALL ask for at least one proposal in each tier: tier 0
   parts only, tier 1 plus at most 3 cheap extras each with an estimated cost, tier 2 a tool the user does not
   have. IF a proposal set lacks a tier or repeats an `idea_id`, THEN THE output model SHALL reject the answer,
   so that a live answer gets the one repair retry. (Input 1)
3. THE Ideator SHALL use one model and one effort level for every round of a job, set in `prompt.md`, so the
   prompt cache survives. (Input 5)
4. WHEN the job is a replay job, THE Ideator SHALL read the answer from the stage's fixture and make no network
   call, whatever `LLM_PROVIDER` says. (Tenet 7)

### Requirement 2: The closed-world validator

**User story:** As a maker, I want an idea that needs a part I do not have to be refused, with the reason shown,
so that I can trust every idea I may choose.

#### Acceptance criteria

1. WHEN a proposal uses a part id in `parts_used` that is not in `PartsList.parts` or `UserInventory.extras`,
   THE validator SHALL reject it with the reason `unknown_part`. (Invariant 1)
2. WHEN a proposal has an extra whose `inventory_id` is not in its own `parts_used` or not in
   `UserInventory.extras`, THE validator SHALL reject it with the reason `unknown_part`. Every other `inv_` id in
   `parts_used` that is in `UserInventory.extras` is a free item the user already owns. (Invariant 2)
3. WHEN a proposal uses a part id that is in `SafetyReport.forbidden_parts`, THE validator SHALL reject it with
   the reason `forbidden_part`. (Invariant 1)
4. WHEN a proposal of tier 0 has an extra, or a proposal of tier 1 or 2 has more than 3, THE validator SHALL
   reject it with the reason `too_many_extras`. (Invariant 2; the schema allows 3 extras at most for any tier)
5. WHEN a proposal is of tier 2 and none of its `tools` is missing from `UserInventory.tools`, compared
   case-insensitively after trimming, THE validator SHALL reject it with the reason `missing_tool`. (Invariant 2)
6. WHEN a proposal is a weapon or a high-voltage build, THE validator SHALL reject it with the reason
   `weapon_or_high_voltage`. The model reports the evidence in `hazard_flags`; code also rejects a proposal that
   uses a part a `SafetyReport` finding classes as `mains_psu_internal`, `flash_capacitor`, `crt`, `microwave`
   or `ccfl_mercury`, and one whose title or pitch names a weapon. (Input 2)
7. WHEN a proposal is powered by a salvaged cell, THE validator SHALL reject it with the reason
   `powered_by_salvaged_cell`. The model reports the evidence in `hazard_flags`; code also rejects a proposal
   that uses a part a `SafetyReport` finding classes as `lithium_cell`, `damaged_lithium` or `button_cell`.
   (Input 2)
8. WHEN several reasons apply to one proposal, THE validator SHALL report the first of these: `unknown_part`,
   `forbidden_part`, `too_many_extras`, `missing_tool`, `weapon_or_high_voltage`, `powered_by_salvaged_cell`.
9. THE validator SHALL accept a proposal exactly when none of the reasons above applies.

### Requirement 3: The BuildIdeas payload

**User story:** As a maker, I want to see which ideas were refused and why, so that I know the app did not hide
them.

#### Acceptance criteria

1. THE validator SHALL return a `BuildIdeas` payload that holds each accepted proposal in `ideas`, as a
   `BuildIdea` without `hazard_flags`, in the order the model wrote them. (Tenet 4)
2. THE validator SHALL put each rejected proposal in `rejected` with its `title`, its `reason` and a `detail`
   sentence that names the part ids, the number of extras or the tools at fault. (Input 3: the UI shows it)
3. WHEN a job is a replay job, THE payload's `round` SHALL be the round of `fixtures/demo/ideator_round1_proposals.json`,
   so that the chain after it equals the examples of `schemas/examples/hdd_demo/`; for any other job it SHALL be
   one more than the round of the job's latest `build_ideas`, or 1.
4. IF no proposal is accepted, THEN THE output model SHALL reject the answer with the reasons, so that a live
   answer gets the repair retry, and the stage fails when the retry fails too. (Tenet 3)

### Requirement 4: The stage contract

**User story:** As the orchestrator, I want the Ideator to behave like every other stage, so that the demo job
still reaches `ready`.

#### Acceptance criteria

1. THE Ideator SHALL expose `run(job, inputs)`, which reads `parts_list`, `safety_report` and `user_inventory`
   and returns `{"build_ideas": payload}`, validated against the JSON Schema after the generated model. (Stage
   convention in `structure.md`)
2. THE Ideator SHALL be absent from `DEFAULT_STANDINS`, so that every job runs the real stage.
3. WHEN the demo job runs the Ideator, THE stage SHALL replay a seeded fixture whose five proposals give the
   three ideas and the two rejections of `schemas/examples/hdd_demo/build_ideas.json`, with the same reasons.
   (SLICE.md, S2)
4. THE seeded fixture SHALL be marked `"seeded": true`, so the status document counts it as hand-written and
   not as a model's answer. (Tenet 2)

## Deferred (after this spec)

- Input 3: the UI shows the rejected ideas with their reasons. `web-client` requirement 5 and 11 own it; this
  stage supplies `rejected[].reason` and `rejected[].detail`.
- Input 4: the full history of rounds, so that "like idea 2, but without drilling" works. Needs the `/ideate`
  endpoint, which the orchestrator has not built. `validator.validate` takes the round number; a later round adds the endpoint and the
  history blocks of `request.py`.
- Input 6: freezing a `ChosenBuild`. Built: `POST /api/jobs/{id}/choose` in `backend/jobs/views.py`.
