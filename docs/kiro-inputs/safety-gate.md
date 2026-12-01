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

---

## Slice scope: the second message

For the one-device slice (`SLICE.md`), paste this as the next message, after the input above.

```text
Scope for this spec: the rule table and the disposal card.

Build requirements 1, 4, 5, 6 and 7. The model pass (requirements 2 and 3) comes later: move those two
to a final section of requirements.md headed "## Deferred (after the slice)", as plain bullets that keep
their original numbers in the text, with no "### Requirement" heading, acceptance criteria, design
detail or tasks. The spec-traceability hook reports every numbered criterion that no task covers.

Where the code goes (.kiro/steering/structure.md, "A stage is run(job, inputs)"):

- backend/agents/safety/rules.py: a pure module with no Django import. It takes the PartsList and the
  hazards of the category template (or none) and returns the findings, forbidden_parts and job_outcome.
  The rule rows are the table in .kiro/steering/safety-policy.md: one row per hazard_class, with its
  outcome and its required step. A template hazard gives one finding for its part, with origin "rule",
  rule_id equal to the hazard_class, and required_step equal to the hazard's own required_step when the
  template gives one, else the row's text. A PartsList hazard whose kind text says the cell is swollen,
  punctured, leaking or hot makes that part damaged_lithium, which replaces lithium_cell on the same
  part. Without a template, match on part names and on PartsList.hazards[].kind alone.
- backend/agents/safety/handoff.py: a pure module that builds the DisposalHandoff of a blocked job from
  the blocking finding and the job's ZIP code (which may be empty): the reason, what to do now, what
  not to do, links to drop-off locators (links only, no cached locator data) and, for a damaged
  battery, the manufacturer contact.
- backend/agents/safety/run.py: run(job, inputs). It loads the template that the PartsList names in
  its source of kind "template" (ref is a path from the repo root, settings.DATA_ROOT), and returns
  {"safety_report": ...}, plus "disposal_handoff" when the report is blocked. The orchestrator moves
  the job to blocked itself.
- Delete "safety" from DEFAULT_STANDINS in backend/config/settings.py.

Done when:
- for each of schemas/examples/hdd_demo, bluetooth_speaker, pc_fan and swollen_power_bank, the rules
  turn parts_list.json into exactly the findings (compared as a set), the forbidden_parts and the
  job_outcome of that folder's safety_report.json, required_step sentences included;
- the swollen power bank also gives a DisposalHandoff that matches its schema, names the blocking part
  and class, and has locator links and the manufacturer contact (compare the shape with
  schemas/examples/swollen_power_bank/disposal_handoff.json; the wording is yours);
- every property in "Properties for PBT" that does not need the model pass is a Hypothesis test drawing
  PartsLists from the generated models in backend/contracts/;
- "cd backend && uv run ruff check . && uv run pytest -q" passes, the demo-job tests in
  backend/jobs/tests/ included.
```
