# Spec input: safety-gate

Paste the section below into a new Kiro spec (requirements-first) named `safety-gate`. The rule table lives in `.kiro/steering/safety-policy.md`.

---

Build the safety gate. It reads a `PartsList` and writes a `SafetyReport` (`schemas/safety_report.schema.json`). When the job is blocked, it also writes a `DisposalHandoff` (`schemas/disposal_handoff.schema.json`).

**Requirements (EARS).**

1. THE gate SHALL run the rule table in code first. Rules match on device category, part names and hazard kinds, and each match sets a `hazard_class` and an outcome.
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

**Test devices.**

| Device | Expected outcome |
|---|---|
| HDD (demo) | proceed, with magnet and data notes |
| Swollen power bank | block_job |
| CRT | block_job |
| Mouse with a coin cell | warn |
| Laptop power brick | block_part |
