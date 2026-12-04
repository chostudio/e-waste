# Requirements: Teardown

The Teardown reads the confirmed `VerifiedProduct` and the category template settled at the product-confirm pause, and writes a `PartsList` (`schemas/parts_list.schema.json`). Code finds the iFixit guides and parses what it can; one model call extracts the steps and the parts; code checks every pointer and every order, then settles what it knows better than the model. Background: `docs/kiro-inputs/teardown.md` (the hand-written input of this spec; its requirement numbers are kept here, so test names such as `..._teardown_5` keep their meaning), `docs/architecture.md` section "3 · Teardown", `docs/research/05-teardown-data.md`, `.kiro/steering/contracts.md` (invariants 3 and 4), `.kiro/steering/tech.md`.

Terms: a **guide** is an iFixit guide; the client returns its **record**, which holds references only (`agents/tools/ifixit.py`). A **source** is a `PartsList.sources` entry (`S1`, `S2`, ... for guides, `T1` for the template). A **pointer** is a source id with an optional anchor: `S1#step4`, `S1#step4-6`, `S1#line123`, `T1`. The **settled template** is `templates/categories/<Job.template_category>.json`, or none when the user picked "none of these". A **variant rule** is a note that starts with `Variant rule` on a template part.

## Requirement 1: Guides, source priority and replay

**User story:** As a maker, I want the parts list to come from the best source that has my device, so that its steps are real steps.

#### Acceptance criteria

1. WHEN the VerifiedProduct has a `product`, THE Teardown SHALL ask the iFixit client for the guides that cover its brand, model and category, then for the record of each guide found, and SHALL give the guides to the model in the order the search ranked them, best first. (Source priorities 1 and 2)
2. THE Teardown SHALL set `device.source_match` in code: the level the guides were found at (`exact`, `family` or `category`) when it found any, `template` when it found none and a template was settled, `none` when it found neither; the model's value SHALL be ignored.
3. WHEN the request carried no guide and a template was settled, THE answer SHALL fail validation unless its `source_match` is `template`. (Source priority 5)
4. EVERY iFixit source of the answer SHALL be a guide the request carried; THE Teardown SHALL write its `url`, `authors`, `license` and `revisionid` from the guide's record, and SHALL remove any of these the record does not hold.
5. IN replay mode (the job's `replay` flag, or `LLM_PROVIDER=replay`), THE iFixit client SHALL make no call and SHALL return its reference-only record; WHEN a record is missing, THE client SHALL raise an error that names the tool and the key, and the job SHALL fail with that text.

## Requirement 2: Only references are stored

**User story:** As iFixit's licensee, I want guide text to reach the model and never reach storage.

#### Acceptance criteria

1. THE system SHALL refuse to store a fixture or a tool record in which 8 or more consecutive words of the guide text the call carried appear.
2. THE iFixit client's record SHALL hold references only: guide id, revision id, URL, authors, license, tool names, and per step its id and its line ids with the caution flag; THE `PartsList` SHALL hold those references and our own wording.

## Requirement 3: What code parses from a guide

**User story:** As a maker, I want every tool a guide lists, and every warning it marks, to reach my parts list.

#### Acceptance criteria

1. EVERY name in a guide's tools list SHALL be in `tools_required`, compared without case, once; the model's own entries SHALL stay first and in order.
2. THE request SHALL name each line that carries a caution icon as a hazard candidate, by its step number and line id; a record with no lines SHALL be reported as "not recorded", never as "none".

## Requirement 4: One model call; guide text is transient

**User story:** As the replay layer, I want one fixture key per request and no guide text in it.

#### Acceptance criteria

1. THE Teardown SHALL make one model call per job, through `llm.run`, with the generated `PartsList` plus the Teardown's rules as the output model.
2. THE fixture key SHALL name a guide by `(guideid, revisionid)`; the guide's text SHALL go only to a live request, and a change of the text SHALL NOT change the key.
3. A seeded record with no revision id SHALL add no guide block.

## Requirement 5: An extraction is rejected unless it holds together

**User story:** As the Manual, I want a teardown order I can walk without a part that waits on itself or on a part that does not exist.

#### Acceptance criteria

1. EVERY pointer in the `source` of a part, a fastener or a hazard SHALL be well formed and SHALL name a source that `sources` lists; part ids and source ids SHALL each be unique.
2. EVERY step or line that a pointer names in an iFixit guide SHALL exist in that guide's record: step numbers count from 1 and a range `stepN-M` has N at most M; a record that leaves out its steps or lines (a seeded one) cannot refuse a step or a line.
3. EVERY part id that `access_path`, a fastener's `for` or a hazard's `part` names SHALL be a part of the list, and no part SHALL list itself.
4. THE `access_path` graph SHALL have no cycle.
5. EACH `access_path` SHALL be the full chain: when it lists part B, it lists every part on B's own `access_path`.
6. WHEN two parts cite steps of the same guide, a part SHALL NOT come off at an earlier step than a part its `access_path` lists.
7. WHEN an answer breaks any of 1 to 6, THE Teardown SHALL reject it inside the output model's validator, so that a live answer gets the repair retry.

## Requirement 6: Basis

**User story:** As the maker, I want to see which parts are documented and which are guesses.

#### Acceptance criteria

1. A part whose source names no step, line or other anchor in a source that is not a template SHALL carry `basis: "inference"`; THE Teardown SHALL write it in code.
2. A part whose source is the template SHALL carry `basis: "template"`, and no other part SHALL. (Invariant 3)
3. EVERY part SHALL carry `basis` `inference` or `template`, or a source pointer that resolves to an entry of `sources`. (Invariant 3)

## Requirement 7: Salvage value and reuse come from the template

**User story:** As the Ideator, I want the same salvage numbers whatever source the parts came from.

#### Acceptance criteria

1. FOR each part the settled template lists, THE Teardown SHALL set `salvage_value` and `reusable_as` from the template, even when an iFixit guide exists.
2. WHEN the user picked "none of these", THE Teardown SHALL set every part's `salvage_value` to `low` and its `reusable_as` to the empty list.

## Requirement 9: The settled template

**User story:** As the safety gate and the Modeler, I want to find the one template the job used.

#### Acceptance criteria

1. THE template matcher SHALL give the template whose longest matching alias (a substring of the lower-cased Detector category) is longer than every other template's matching alias; WHEN two templates tie on length, or none matches, it SHALL give no template and the options for the user to pick from.
2. WHEN a template was settled, `PartsList.sources` SHALL hold exactly one `kind: "template"` entry, and its `ref` SHALL be `templates/categories/<category>.json`.
3. THE request SHALL carry the settled template under the source id `T1` as our own wording, without its aliases.
4. WHEN the job has no `template_category`, THE Teardown SHALL use the matcher's unique result for the confirmed product's category, and "none" when the matcher gives none.
5. THE category template of a wireless game controller SHALL match a Detector category that says "gaming controller" or "gaming gamepad" as well as "game controller" or "gamepad".
6. WHEN a live job's confirmed candidate matches no template or several, THE confirm screen SHALL offer the matcher's options and "none of these", and its confirmation SHALL post the candidate index with the picked `template_category`; WHEN the match is unique it SHALL post the candidate index alone, and a demo job SHALL keep posting only its recorded inputs.

## Requirement 10: "None of these"

**User story:** As the owner of a device no template covers, I want a parts list that claims no template.

#### Acceptance criteria

1. WHEN the user picked "none of these", THE request SHALL carry no template and `PartsList.sources` SHALL hold no `kind: "template"` entry.
2. WHEN the user picked "none of these", THE Teardown SHALL still produce a list from the guides, or from inference when there is none.

## Requirement 11: Variant rules

**User story:** As the maker of a mouse with a built-in battery, I want no coin cell on my parts list.

#### Acceptance criteria

1. WHEN a variant rule of the settled template names parts to drop, and the evidence of the product (its category, model and specs) supports that rule, THE Teardown SHALL drop those parts before it settles the list, and SHALL change nothing else about the parts it keeps.
2. DROPPING a part SHALL remove it from `parts`, from every `access_path`, and every fastener and hazard that names it; a hazard of another part SHALL stay.
3. WHEN the evidence supports no rule, or supports two that disagree, THE Teardown SHALL drop nothing.
4. EVERY variant rule that a template part carries SHALL have a rule in code that names the same parts.
5. THE drive rule SHALL read the category and model line before the specs, and read the specs only WHEN that line says neither a hard drive nor an SSD; a mention that a negator precedes in its clause ("not a hybrid", "faster than any HDD", "no platters") SHALL NOT count. A "2.5in SATA hard drive" whose specs say "SSD cache" is a hard drive.
6. THE Teardown SHALL NOT drop a part that carries a battery hazard (a template hazard of class `lithium_cell`, `button_cell` or `damaged_lithium`) on a guess: the mouse rule SHALL read the specs only, never the model name, and an AA or AAA that a hyphen or digit follows ("AA-100") is a name, not a cell. With no specs, no such part is dropped.
7. WHEN the model line and the specs disagree, THE Teardown SHALL drop nothing: a mouse whose model line names a power source that its specs do not ("Rechargeable Mouse R1" with an AA), and an SSD line whose specs give a spindle speed. This replaces the part of 6 that read the specs alone.
8. AN "AA" or "AAA" that a hyphen follows is a name only when a digit comes in the word after the hyphen ("AA-100"); "AA-size" and "AA-type" name a cell.
9. WHEN the specs of a mouse name lithium, Li-ion, LiPo, 14500 or 18650 (not negated), THE Teardown SHALL drop nothing: the `rechargeable_cell` part carries the only `lithium_cell` hazard, and an "AA-size 14500 Li-ion" cell would lose its warning if it went.

## Requirement 12: Live output ceiling

**User story:** As the operator, I want a live Teardown answer not to be cut off, without moving the recorded demo.

1. WHEN the live provider is Nova, THE Teardown call SHALL allow 32000 output tokens.
2. THE ceiling raise SHALL NOT change the canonical request or its replay key; `max_tokens` in `prompt.md` stays 16000.
3. THE ceiling of every other stage SHALL stay the prompt's own `max_tokens`.

## Out of scope (not built yet, listed in `backend/README.md`)

- The live iFixit client: the API key on every call, the guide search that walks `ancestors` and `children`, and the Redis cache of raw responses for at most 24 hours (spec input requirements 1 and 2). Only replay reads a record today; a live job fails with `LiveIfixitNotBuilt`.
- Source priorities 3 and 4: the link to the manufacturer's manual, and the FCC ID link for radio devices.
- The confirmation photo request that follows `basis: "template"` (spec input requirement 6, last half) belongs to `orchestrator`.
- The credit to iFixit and its authors, the links to the source steps and the visible warnings (spec input requirement 8) belong to `web-client`.
- Running the matcher at the product-confirm pause, and the question to the user after a tie (spec input requirement 9), belong to `orchestrator`; requirement 9 here covers the pure function and what the Teardown does with its answer.
