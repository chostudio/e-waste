# Requirements: Safety gate

The safety gate reads a `PartsList` and the `hazards` of the category template that the PartsList's `kind: "template"` source names (`templates/categories/<category>.json`), or no template when the user picked "none of these". It writes a `SafetyReport` (`schemas/safety_report.schema.json`), and, when the job is blocked, a `DisposalHandoff` (`schemas/disposal_handoff.schema.json`). Background: `docs/kiro-inputs/safety-gate.md` (the hand-written input of this spec; its requirement numbers 1 to 7 are kept here), `.kiro/steering/safety-policy.md` (the rule table), `docs/research/10-safety-impact.md`, `.kiro/steering/contracts.md` (invariant 6).

The gate was written before this spec, outside Kiro. This spec states what the code and its tests already do, and the properties it was missing. Requirement ids in test names read `__safety_<requirement>_<criterion>`, for example `__safety_3_1`.

Terms: a **target** is a PartsList part id or `device`. A **finding** is one entry of `SafetyReport.findings`. The **severity** of an outcome falls in this order: `block_job`, `block_part`, `warn_constrain`, `warn`, `note`; a *lower* outcome is a later one. A **rule finding** has `origin: "rule"`, a **model finding** has `origin: "model"`.

## Requirement 1: The rule table runs first

**User story:** As a maker, I want known dangers caught by fixed rules, so that the answer does not depend on a model's mood.

#### Acceptance criteria

1. THE gate SHALL hold one row for each hazard class of the policy table, with the outcome and the required step that `.kiro/steering/safety-policy.md` gives.
2. THE gate SHALL hold a row for every `hazard_class` that the SafetyReport contract lists, and no other.
3. FOR each hazard of the category template that names `device` or a part the PartsList has, THE gate SHALL add a finding of its `hazard_class` for that target, with `origin: "rule"`, `rule_id` equal to the class, and the hazard's own `required_step` when it gives one, else the row's text; a hazard that names a part the PartsList lacks SHALL add none.
4. THE gate SHALL also match each part name and each `PartsList.hazards[].kind` against the plain names of the hazard classes, and add the row's finding for the target; WHEN the job has no template, only these two sources SHALL match; a name that only looks like a hazard SHALL add none.
5. THE gate SHALL keep one finding for each target and hazard class: the first that fired, in the order template hazards, PartsList hazard kinds, part names.
6. WHEN a target is a lithium cell and its name or a hazard kind calls it swollen, punctured, leaking or hot, THE gate SHALL keep `damaged_lithium` for it and drop `lithium_cell`, together with that class's step; hot glue and hot air SHALL NOT count as heat.
7. ANY target classed `lithium_cell` or `damaged_lithium` SHALL have the outcome `warn_constrain` or `block_job`, never a lower one, and every part whose name says lithium SHALL be classed so.
8. THE gate SHALL return a valid SafetyReport for every PartsList and template hazard list, SHALL NOT change them, and SHALL return the same report for the same input.
9. Adding a part, a PartsList hazard or a template hazard SHALL NOT unblock a job, free a forbidden part or lower the most severe outcome of any target.
10. WHEN a `lithium_cell` finding is on a part whose `basis` is `template` or `inference`, and no name, note or hazard kind of that part names a lithium chemistry or cell size, THE gate SHALL keep the finding and its outcome (1.7) and SHALL mark it as a possible cell: its `required_step` starts with "Possible lithium cell, not confirmed for this device: check before you open it." and its `rule_id` is `lithium_cell_unconfirmed`. A `cited` part, a named chemistry and a damaged cell (`damaged_lithium`) SHALL keep the plain finding. The gate SHALL NOT drop a lithium finding for lack of evidence.

## Requirement 2: Model findings are merged by code

**User story:** As the operator, I want a model's extra findings to join the report under the same rules as the table's.

#### Acceptance criteria

1. WHEN a model pass reports findings, THE gate SHALL add each to the report with `origin: "model"` and no `rule_id`, one for each target and hazard class: a model finding that repeats a finding already in the report SHALL be dropped.
2. AFTER the merge, `job_outcome` and `forbidden_parts` SHALL follow criteria 4.1 and 5.1.

## Requirement 3: A model finding never lowers a rule

**User story:** As a maker, I want a model that is wrong to be unable to talk the gate out of a danger.

#### Acceptance criteria

1. A model finding SHALL NOT lower the most severe outcome of its target: the merge only adds findings, and the one change to a rule finding is the replacement in 3.2.
2. A model finding SHALL NOT remove or change a rule finding, except that a model `damaged_lithium` replaces a rule `lithium_cell` on the same target (1.6).
3. A model finding's outcome SHALL be the outcome of its hazard class's row, whatever outcome the model wrote, so that a model cannot clear a lithium cell (1.7) and cannot block a job with a class that has no disposal card (4.10).
4. A model finding SHALL be dropped only WHEN it repeats a hazard class already on its target (or is an intact `lithium_cell` beside a `damaged_lithium`); it SHALL NOT be dropped because its row is below the target's most severe outcome, so that a `lithium_cell` rule finding and a model `loose_magnets` finding on one part both stay.
5. A model finding's `required_step` SHALL be the `required_step` of its class's row, whatever text the model wrote, so that a blank or weaker step cannot reach the report.

## Requirement 4: A blocked job ends with a disposal card

**User story:** As a maker holding a device I should not open, I want to be told what to do with it now.

#### Acceptance criteria

1. THE report's `job_outcome` SHALL be `blocked` if and only if some finding is `block_job`.
2. WHEN the job is blocked, THE gate SHALL write a DisposalHandoff and put the same card in the report's `disposal`; both SHALL validate against their schemas.
3. THE card's `reason` SHALL name the blocking part, or the device, and say why the job stopped.
4. THE card's `do_now` SHALL say what the policy row for the blocking class says to do.
5. THE card's `do_not` SHALL rule out the trash, the curbside recycling bin and mail, except for an ionization smoke detector, which may go in the household garbage.
6. WHEN several findings block the job, THE most urgent class SHALL write the card, so that a card never mixes two sets of instructions.
7. THE card SHALL carry a `manufacturer_contact` for a damaged battery and for no other class; WHEN the brand is unknown, the contact SHALL send the user to the seller.
8. WHEN no finding is `block_job`, THE gate SHALL write no card.
9. WHEN the stage's output holds a DisposalHandoff, THE job SHALL end `blocked` and no later stage SHALL run.
10. EVERY `block_job` row of the table SHALL have a card.

## Requirement 5: Forbidden parts

**User story:** As the Ideator, I want the list of parts I must never use.

#### Acceptance criteria

1. THE report's `forbidden_parts` SHALL hold every `block_part` and every `warn_constrain` target, and no other.
2. A target SHALL appear in `forbidden_parts` once.

## Requirement 6: Data-bearing devices

**User story:** As a maker who sells or gives away a drive or a phone, I want to be told that my data is still on it.

#### Acceptance criteria

1. WHEN the template, a part name or a hazard kind names a data-bearing medium (hard drive, SSD, memory or SIM card, storage chip) for a part or for `device`, THE gate SHALL add `data_bearing_media`, outcome `note`, with the wipe-or-warn step.
2. A part that only belongs to a medium (a drive's cover, an SSD case, a SIM card tray) SHALL NOT be classed `data_bearing_media`.

## Requirement 7: Links, not cached data

**User story:** As the operator, I want the card never to go stale or to hold data that is not ours.

#### Acceptance criteria

1. EVERY drop-off option SHALL link to a page that `docs/research/10-safety-impact.md` lists as a source, and SHALL hold no locator data copied from a service.
2. THE Oregon E-Cycles option SHALL carry the program's page and phone number, and SHALL be offered only for a ZIP code that starts with 97, or when there is no ZIP code.
3. WHEN the job has no ZIP code, THE card SHALL have no `zip` and SHALL still have drop-off options.
4. THE card SHALL hold nothing about the ZIP code except the code itself.

## Requirement 8: The stage

**User story:** As the orchestrator, I want `run(job, inputs)` to give me the report, and the card when needed.

#### Acceptance criteria

1. THE stage SHALL read the hazards of the template that the PartsList's `kind: "template"` source names, a path from the repository root inside `templates/categories/`.
2. WHEN the PartsList has no template source, THE stage SHALL judge it by part names and hazard kinds alone.
3. WHEN the named template cannot be read or lies outside `templates/categories/`, THE stage SHALL stop with an error instead of passing the device without its hazards.
4. THE stage SHALL validate the report, and the card when there is one, against their JSON Schemas before it returns them.
5. THE demo job SHALL run this stage, not a stand-in, and the demo drive SHALL go on to the Ideator.

## Requirement 9: Test devices

**User story:** As a judge, I want the gate to give the answer a person would give for five known devices.

#### Acceptance criteria

1. THE HDD of the demo SHALL proceed with exactly one rule finding for each of the seven hazards that `templates/categories/hdd_35.json` lists, and empty `forbidden_parts`.
2. A swollen power bank SHALL be blocked with a card that names the battery and the manufacturer contact.
3. A CRT, which no template covers, SHALL be blocked, judged by part names and hazard kinds.
4. A mouse with a coin cell SHALL proceed with a `warn` for the cell.
5. A laptop power brick, which no template covers, SHALL proceed with its mains board as a `block_part` and forbidden.
6. FOR each example folder `hdd_demo`, `bluetooth_speaker`, `pc_fan` and `swollen_power_bank`, THE gate SHALL give the findings, `forbidden_parts` and `job_outcome` of that folder's `safety_report.json`, required steps included.

## Deferred (after the slice)

- Requirement 2 of the spec input, the model call itself: one short model pass over the parts the rules missed. It needs a prompt, a replay fixture for the demo and a tool-free request; none is built. Requirements 2 and 3 above state what the gate does with that pass's findings, and `rules.merge_model_findings` enforces them; no stage calls it yet.
