# Spec input: teardown

Paste the section below into a new Kiro spec (requirements-first) named `teardown`. Background: `docs/research/05-teardown-data.md` §7. Example output: `schemas/examples/hdd_demo/parts_list.json`.

---

Build the Teardown stage. It turns a confirmed `VerifiedProduct` into a `PartsList` (`schemas/parts_list.schema.json`).

**Source priority.**

1. An iFixit guide for the exact model.
2. An iFixit guide for the product family or category, found by walking `ancestors` and `children`.
3. A link to the manufacturer's manual.
4. For radio devices only, an FCC ID link that the user opens.
5. A team template in `templates/categories/<category>.json` (`schemas/category_template.schema.json`).

**Requirements (EARS).**

1. THE Teardown stage SHALL call the iFixit API 2.0 with our API key on every request. Anonymous access ends 2027-01-01.
2. THE system SHALL cache raw iFixit responses in Redis for at most 24 hours. It SHALL store only guide ids, revision ids, authors, license, links and our own wording.
3. THE Teardown stage SHALL first parse the guide JSON in code:
   - `tools[]` maps to `tools_required`;
   - `icon_caution` lines become hazard candidates.
4. THE Teardown stage SHALL then call Claude once with a strict schema. For each step it emits verb, object, fastener count, fastener type, step reference and line id. For each part it lists the parts removed before it (its `access_path`).
5. THE system SHALL reject an extraction unless:
   - every line id exists in the guide;
   - every referenced part id exists;
   - the `access_path` graph has no cycles and agrees with the step order.
6. ANY part without a citation SHALL carry `basis: "inference"`. Parts from a template SHALL carry `basis: "template"`, and the job SHALL then ask the user for one photo of the opened device.
7. THE system SHALL take `salvage_value` and `reusable_as` from the category template.
8. THE UI SHALL credit iFixit and the guide authors, link to the source steps, and keep iFixit's warnings visible (CC BY-NC-SA 3.0).

**Properties for PBT.**

- Output validates against the schema.
- No `access_path` is cyclic.
- Every `source` pointer resolves to an id in `sources[]`.
- A PartsList round-trips through the stored form without any iFixit text.

**Out of scope.** FCC internal photos. The demo drive has no FCC ID, and fcc.gov blocks scripts.
