# Spec input: safety-gate

Paste the section below into a new Kiro spec (requirements-first) named `safety-gate`. The rule table lives in `.kiro/steering/safety-policy.md`.

---

Build the safety gate. It reads a `PartsList` and the `hazards` of the category template that the PartsList's `kind: "template"` source names (`templates/categories/<category>.json`, `schemas/category_template.schema.json`), or no template when the user picked "none of these". It writes a `SafetyReport` (`schemas/safety_report.schema.json`). When the job is blocked, it also writes a `DisposalHandoff` (`schemas/disposal_handoff.schema.json`).

**Requirements (EARS).**

1. THE gate SHALL run the rule table in code first. Rules match on the hazards the category template lists, on part names, and on the hazard kinds in `PartsList.hazards`. Each template hazard names a part or `device` and a `hazard_class`, so it matches that class's rule row directly. Each match sets a `hazard_class` and an outcome. THE gate SHALL keep one finding per target and `hazard_class`. WHEN one target matches both `damaged_lithium` and `lithium_cell`, THE gate SHALL keep only `damaged_lithium`, because the two required steps disagree: the `lithium_cell` step has the user work around the cell with plastic tools, and the `damaged_lithium` step says to stop and isolate it. WHEN the job has no template, the rules match on part names and hazard kinds alone.
2. THEN one short model pass SHALL look for hazards the rules missed, and add findings with `origin: "model"`.
3. A model finding SHALL NOT lower an outcome that a rule set for the same target.
4. WHEN any finding is `block_job`, THE job SHALL move to `blocked` and emit a DisposalHandoff containing:
   - the reason;
   - what to do now;
   - what not to do;
   - drop-off links for the user's ZIP code;
   - the manufacturer contact, for damaged batteries.
5. THE gate SHALL list every `block_part` and `warn_constrain` target in `forbidden_parts`.
6. THE gate SHALL mark a data-bearing device with `data_bearing_media` and the wipe-or-warn step.
7. THE disposal card SHALL link out to locators instead of caching their data.

**Properties for PBT.**

- Any part matching a lithium cell yields `warn_constrain` or a block.
- `job_outcome` is `blocked` if and only if some finding is `block_job`.
- `forbidden_parts` equals the set of `block_part` and `warn_constrain` targets.
- Adding a model finding never lowers a rule's outcome.
- Every hazard the category template lists yields a finding with `origin: "rule"` for its part or `device`, unless a `damaged_lithium` finding on the same target replaces a `lithium_cell` one.

**Test devices.** No category template covers the CRT or the laptop power brick, so their PartsLists come from the Teardown's "none of these" path (the `teardown` spec input, requirement 10), with no template source; the rules must still match them on part names and hazard kinds.

| Device | Expected outcome |
|---|---|
| HDD (demo) | proceed, matching `schemas/examples/hdd_demo/safety_report.json`, with one rule finding for each of the seven hazards that `templates/categories/hdd_35.json` lists: `loose_magnets` warn on both magnet parts; `magnets_sharp_glass` notes on both magnet parts and the head arm; `data_bearing_media` notes on the device and on the platter; `forbidden_parts` empty |
| Swollen power bank | block_job |
| CRT | block_job |
| Mouse with a coin cell | warn |
| Laptop power brick | block_part |
