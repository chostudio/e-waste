# Spec input: teardown

Paste the section below into a new Kiro spec (requirements-first) named `teardown`. Background: `docs/research/05-teardown-data.md` §7. Example output: `schemas/examples/hdd_demo/parts_list.json`.

---

Build the Teardown stage. It turns a confirmed `VerifiedProduct` into a `PartsList` (`schemas/parts_list.schema.json`).

**Source priority.**

1. An iFixit guide for the exact model.
2. An iFixit guide for the product family or category, found by walking `ancestors` and `children`.
3. A link to the manufacturer's manual.
4. For radio devices only, an FCC ID link that the user opens.
5. A team template in `templates/categories/<category>.json` (`schemas/category_template.schema.json`), settled at the product-confirm pause (requirement 9).

**Requirements (EARS).**

1. THE Teardown stage SHALL call the iFixit API 2.0 with our API key on every request. Anonymous access ends 2027-01-01. IN replay mode (`LLM_PROVIDER=replay`, or a job with its `replay` flag), THE iFixit client SHALL make no call and return its reference-only record instead (the `llm-replay` spec input, requirement 12).
2. THE system SHALL cache raw iFixit responses in Redis for at most 24 hours. It SHALL store only guide ids, revision ids, authors, license, links and our own wording.
3. THE Teardown stage SHALL first parse the guide JSON in code:
   - `tools[]` maps to `tools_required`;
   - `icon_caution` lines become hazard candidates.
4. THE Teardown stage SHALL then call Claude once with a strict schema. For each step it emits verb, object, fastener count, fastener type, step reference and line id. For each part it lists the parts removed before it (its `access_path`). The guide text goes to the model in the live request only; the fixture key names the guide by `(guideid, revisionid)` (the `llm-replay` spec input, requirement 4).
5. THE system SHALL reject an extraction unless:
   - every line id exists in the guide;
   - every referenced part id exists;
   - the `access_path` graph has no cycles and agrees with the step order.
6. ANY part without a citation SHALL carry `basis: "inference"`. Parts from a template SHALL carry `basis: "template"`, and the job SHALL then ask the user for the one photo that the template's `confirm_photo` describes, in its own words. The request appears beside the first ideation round, after the safety gate has passed, and the job never waits for the photo (the `orchestrator` spec input, requirement 12). That is the opened device for most templates, but the closed device when a `block_job` or `block_part` hazard means it must stay shut, as for `usb_charger`. THE job SHALL NOT tell the user to open a device to take this photo unless `confirm_photo` says so.
7. THE system SHALL take `salvage_value` and `reusable_as` from the chosen category template, even when an iFixit guide exists. WHEN the user picked "none of these" (requirement 10), every part SHALL get `salvage_value: "low"` and an empty `reusable_as`.
8. THE UI SHALL credit iFixit and the guide authors, link to the source steps, and keep iFixit's warnings visible (CC BY-NC-SA 3.0).
9. THE system SHALL settle one category template per job before the Teardown runs, at the product-confirm pause. A pure function in `backend/agents/tools/` matches each template's `aliases` as substrings of a Detector candidate's category (`DetectionResult.candidates[].category`, in lower case), and the template with the longest matching alias wins. The match reads the Detector's category, not `VerifiedProduct.product.category`, because the Detector always fills it, while a `VerifiedProduct` with an `ambiguous` or `mismatch` verdict may have no `product`, and the confirm screen offers up to 3 candidates. The orchestrator, not the Teardown, runs the matcher when the job enters `awaiting_product_confirm`, once for each candidate the screen offers, and the status endpoint shows each candidate's result. The match for the candidate the user confirms becomes the job's `template_category`. WHEN that candidate's match is a tie on length, or no alias matches, the product-confirm screen SHALL ask the user to pick one of the templates or "none of these" instead of guessing, and `/confirm` carries the answer (the `orchestrator` spec input, requirement 6). THE Teardown SHALL use the settled template and record it in `PartsList.sources` as a `kind: "template"` entry whose `ref` is `templates/categories/<category>.json`. The safety gate reads that template's `hazards` from there, and the Modeler reads its `dimensions_ref`.
10. WHEN the user picked "none of these", THE Teardown SHALL build the PartsList from source priorities 1 to 4 alone, or, when none of them has the device, from inference (`basis: "inference"`), add no template source, and SHALL NOT ask for a confirmation photo. The safety gate then runs as for any job. This is the path for devices no template covers, such as a CRT or a laptop power brick, which the gate blocks.
11. SOME template parts carry a "Variant rule" in `notes` (for example a mouse whose battery is soldered to the board). THE Teardown SHALL apply each variant rule that the device's evidence supports before it writes the PartsList, and drop every fastener, hazard and `access_path` entry that names a dropped part.

**Properties for PBT.**

- Output validates against the schema.
- No `access_path` is cyclic.
- Every `source` pointer resolves to an id in `sources[]`.
- A PartsList round-trips through the stored form without any iFixit text.
- For any Detector category string and any set of templates, the chosen template's matching alias is at least as long as every other template's matching alias, and a tie or no match always yields a question to the user, never a template.
- `PartsList.sources` holds exactly one `kind: "template"` entry, naming the chosen template, or none when the user picked "none of these"; in that case every part has `salvage_value: "low"` and an empty `reusable_as`.

**Out of scope.** FCC internal photos. The demo drive has no FCC ID, and fcc.gov blocks scripts.
