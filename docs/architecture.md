# Architecture

Version 2, 2026-11-09. This version applies decisions D1–D10 from [`docs/research/README.md`](research/README.md). The stage contracts live in [`schemas/`](../schemas/), and the rules every agent and generated file follow live in [`.kiro/steering/`](../.kiro/steering/). Where this page and a schema disagree, the schema wins, except for the schema descriptions listed under "Still open" ("Schema descriptions that lag the steering"), where the steering files hold until the schema owners update them.

## Design principles

The short, ordered form of these principles is the "Tenets" section of [`.kiro/steering/product.md`](../.kiro/steering/product.md). Decisions made after this version, such as the model that ran (D15) and what the public host serves (D19), are in [`docs/decisions.md`](decisions.md); where this page and that log disagree, the log is newer.

- **Every agent hands off typed JSON.** Agents never pass free text to each other. Each handoff is one artifact that validates against a JSON Schema in `schemas/` and is stored on the job, so any stage can be re-run, inspected, or replayed on its own.
- **Models report evidence; code decides.** The Detector copies what it reads and never scores itself: code computes the product confidence. Code also picks the category template, checks the closed world in the Ideator, the teardown order in the Manual, and every invariant in [`.kiro/steering/contracts.md`](../.kiro/steering/contracts.md). A failed check blocks the stage instead of only logging a warning.
- **Agents propose, code disposes.** A proposed agentic layer (a bounded Supervisor, tool loops, critic verifiers, `needs_input`, memory, evals, observability) adds choices without removing any rule above. See [`agentic-design.md`](agentic-design.md).
- **People make the two judgment calls.** The pipeline asks the user to confirm the product and to choose the build. The agents do the rest. When no single category template matches the product, the user picks the category on the same confirm screen; that is part of the first decision, not a third pause.
- **Ground claims in sources.** Every part points at an entry in the artifact's `sources[]` (an iFixit guide, a manufacturer page, a team template), or it is marked `basis: "inference"` or `"template"` and shown as unconfirmed. Every fastener also names its source, and a hazard may. The Ideator may only use parts that appear in the parts list or in the user's declared inventory. Stored artifacts hold iFixit references and our own wording, never iFixit text.
- **Safety is a gate, not a footnote.** A rule table in [`.kiro/steering/safety-policy.md`](../.kiro/steering/safety-policy.md) runs before ideation. It covers lithium cells, flash capacitors, CRTs, microwaves and mains supplies, and also mercury backlights, beryllium oxide, refrigerants, ionization smoke detectors, toner and button cells. Some hazards end the job with a disposal card.
- **Replay where nobody pays, live where a judge films.** Development, tests and CI run from replay fixtures. The judges' VM runs live on the D6 provider (`bedrock` unless the week-1 credit check moves it), so a judge's own device gets a real run, and the recorded demo-drive job is always available there in replay: it spends no model tokens and makes no outside calls. The demo device's 3D model is pre-baked.
- **Privacy by default.** The user sees a consent screen before recording, because frames go to a third-party AI. The raw video is deleted within 24 hours, once its keyframes are extracted (see "Still open" for the cleanup schedule), and any job can be deleted with one tap.

## Components

| Component | Choice | Notes |
|---|---|---|
| Client | Mobile web app: React, TypeScript, Vite (D1) | Consent screen first. `<input type="file" accept="video/*" capture="environment">` records or picks a clip of 30 seconds at most, and one presigned S3 PUT uploads it with a progress bar. A "Try the recorded demo" button starts the recorded demo job with no recording. Judges open a link; nothing to install. An Expo app is a stretch goal. |
| 3D viewer | `@react-three/fiber` + drei on the web | Loads a static GLB plus `manifest.json` and builds every step animation at runtime (D2). Bottom sheet from react-modal-sheet (vaul is unmaintained). See "Viewer behaviour". |
| AR | AR Quick Look (iOS) and Scene Viewer (Android), without `<model-viewer>` in v1 | Shows the **static exploded model**, because platform AR viewers play only one timeline (D4). iOS uses a plain `<a rel="ar">` link to the exploded USDZ (`usdz_key`); Android uses a Scene Viewer intent that opens the exploded GLB (`exploded_glb_key`). The button is hidden when the key it needs is null. |
| API | Django + Django REST Framework on WSGI (gunicorn) | Presigned uploads, job create/read/delete, the endpoints that leave a human pause, `POST /api/jobs/demo`, `GET /api/health`, and Django admin for inspecting jobs and artifacts. |
| Progress | Polling `GET /api/jobs/{id}` every 2 seconds (D7) | Works on plain WSGI and survives cellular networks. No WebSockets in v1. |
| Orchestrator | `Job` and append-only `Artifact` models, a django-fsm-2 state machine, and Celery with a Redis broker | Each stage task validates its input artifact against its schema, runs the stage, validates and stores the output as a new Artifact version, then moves the state. One Celery chain per automatic segment, stopping at each human pause. Separate `default`, `research` and `modeling` queues, so a slow fetch never blocks the API or Blender. A job's `replay` flag, which only `POST /api/jobs/demo` sets, makes every stage, tool and lookup of that job replay. |
| Media worker | ffmpeg CLI plus OpenCV | Decodes at about 4 fps and scores sharpness by Laplacian variance. It reads the text of the 24 sharpest frames (`MEDIA_LABEL_CANDIDATES`, 0 turns this off), keeps up to 3 of them with the most readable label tokens (different views only), and fills the other slots with the sharpest frame of each remaining time bucket, 8 frames at most (spec `.kiro/specs/label-aware-frames/`). No spec input covers the rest yet (see "Still open"). |
| OCR pass | A dedicated OCR step in the media worker | Produces an OCR table (frame, box, text, confidence) and up to 4 label crops cut from the text boxes, plus rotated copies. The best label region is cut, enlarged 2x and read once more, and the new text is added to its frame's rows. Report 13 proposes RapidOCR. |
| Code lookups | The FCCID.io API (`/validate`, `/lookup`) for FCC IDs, UPCitemdb for UPC/EAN codes | Run in code before the Researcher, and their results are attached to its input. FCCID.io is used only to check that an FCC ID is valid, or to look one up by brand, model, MPN or EAN; FCC exhibits and internal photos stay a link the user opens (D10). |
| Category templates | [`templates/categories/`](../templates/categories/), contract [`schemas/category_template.schema.json`](../schemas/category_template.schema.json) | A pure function matches each template's `aliases` as substrings of the product's lower-cased category, and the longest matching alias wins. A tie or no match asks the user at the product-confirm pause. The template supplies fallback parts, `salvage_value` and `reusable_as`, the confirmation-photo text, and the dimension table the Modeler sizes parts from. |
| Agents | Claude through the Anthropic Python SDK, on Amazon Bedrock or the first-party API (`LLM_PROVIDER`) | Sonnet for Detector, Researcher and Teardown; Opus for Ideator and Manual; Haiku only for small triage calls. `LLM_PROVIDER=replay` for development, tests and CI; the judges' VM sets the D6 provider, `bedrock` unless the week-1 credit check moves it. |
| Structured output | `client.messages.parse()` with one Pydantic model per contract, generated from `schemas/` | One repair retry on a validation error, then the stage fails. `tool_choice` stays on auto: Opus 5.5 rejects a forced tool choice. Stage code also validates the output against the JSON Schema, because the generated models drop the schemas' `if`/`then` rules. |
| Researcher tools | Client-side `search` (Brave or Tavily), `fetch_page`, `fetch_image` | Claude on Bedrock has no server-side web search, web fetch or image URLs. The fetch tools sit behind an SSRF guard, and images go to the model as base64. |
| 3D | A fixed bpy worker: Blender 5.2 LTS, headless (`blender -b`), CPU only (D3) | Executes a typed ScenePlan with fixed code and exports a static GLB for the viewer, an exploded GLB and an exploded USDZ for AR, a thumbnail and `manifest.json`. Check frames render with **Cycles on CPU**, because EEVEE needs a GPU. On OpenShift it runs as an isolated Job with CPU, memory and time limits; on the judges' VM, as a one-shot container that the modeling worker starts. |
| Storage | Postgres, S3, Redis | Postgres for jobs and artifacts; S3 for video, frames and models through presigned URLs (SeaweedFS as the local dev object store); Redis as the Celery broker and the 24-hour iFixit cache. |
| Hosting | OpenShift Developer Sandbox, then one EC2 VM (D5) | The Sandbox is for building and the video. One x86 VM runs the same UBI images under Podman for judges until 2027-01-29, for about $127 from 2026-12-04 plus about $2.22 for each day before that. It calls Claude live on the D6 provider (`bedrock` unless the week-1 credit check moves it), and its recorded demo-drive job replays at no model cost. Details: [`.kiro/steering/deploy.md`](../.kiro/steering/deploy.md) and [`docs/deployment.md`](deployment.md). |

## Job state machine

```mermaid
stateDiagram-v2
    [*] --> uploaded
    uploaded --> extracting_frames
    extracting_frames --> detecting
    detecting --> researching
    researching --> detecting: mismatch (retry ≤ 2, hint plus new frames and crops)
    researching --> awaiting_product_confirm
    awaiting_product_confirm --> tearing_down: confirmed, template category settled
    awaiting_product_confirm --> researching: typed model (POST /identify), the Researcher reruns
    tearing_down --> safety_review
    safety_review --> blocked: block_job finding
    safety_review --> ideating
    ideating --> awaiting_build_choice
    awaiting_build_choice --> ideating: user refines
    awaiting_build_choice --> safety_review: /photo reports a problem
    awaiting_build_choice --> tearing_down: /photo names another category
    awaiting_build_choice --> writing_manual: build chosen
    writing_manual --> modeling: access_path order check passes
    modeling --> ready
    ready --> [*]
    blocked --> [*]
    note right of blocked: stores a DisposalHandoff
```

What research changed:

- **The Detector retry uses new inputs.** On a mismatch the Detector runs again with the Researcher's hint, the next-sharpest unused frame in each time bucket, and rotated crops. Rerunning on identical inputs would only return the same replay fixture.
- **At most 2 retries.** The Detector runs at most three times. If the second retry also ends in a mismatch (three mismatches in all), the job moves to `awaiting_product_confirm` and shows its best candidates, and the user confirms one through `/confirm`. What happens when the user rejects every candidate, or sends a label photo or a typed model number at this pause, is not specified yet (see "Still open").
- **The category template settles at the confirm pause.** When the job enters `awaiting_product_confirm`, code matches the templates against each product it offers. A tie or no match makes the confirm screen ask for the category, or "none of these", and the job never enters `tearing_down` without that answer.
- **`blocked` emits a `DisposalHandoff`.** A `block_job` finding moves the job to `blocked` and stores the disposal card (see "Safety gate").
- **The confirmation photo never blocks.** A job whose PartsList has template parts shows the template's `confirm_photo` text beside the first ideation round. A plain photo adds a source and leaves the state alone; a reported problem reruns segment 2 from the safety gate, which can end the job in `blocked`; a different category reruns it from the Teardown.
- **Failures are explicit.** A stage whose output still fails validation after the one repair retry moves the job to `failed`, with the error stored. Any stage can fail this way, so `failed` is left out of the diagram.

Three Celery chains run the automatic segments, so no worker waits on the user:

1. frames, OCR and lookups → detect → research; stops at `awaiting_product_confirm`;
2. teardown → safety → first ideation round; stops at `awaiting_build_choice`;
3. manual → scene plan → bpy worker; ends at `ready`.

`POST /api/jobs/{id}/confirm`, `/inventory`, `/ideate`, `/choose` and `/photo` are the only ways to leave a pause state; `/confirm` also carries the category the user picked when the template match was a tie or none. `DELETE /api/jobs/{id}` removes the job, its artifacts and its S3 objects.

`POST /api/jobs/demo` creates a job from the recorded demo-drive video with its `replay` flag set; no other request sets the flag. Every stage of that job reads its fixtures, and every tool and lookup its recorded result, whatever `LLM_PROVIDER` says. Its status returns the recorded pause inputs as `recorded_inputs`, the client pre-fills each pause from them, and the pause endpoints of a demo job accept nothing else. `GET /api/health` answers 200 while Django is up, writes nothing, and waits on neither Celery nor Bedrock; readiness probes and the VM's health check call it. The full orchestrator requirements are in [`docs/kiro-inputs/orchestrator.md`](kiro-inputs/orchestrator.md).

## Agents and their contracts

The JSON Schemas in `schemas/` are the single source of truth for every artifact. Earlier versions of this page carried inline JSON examples that drifted from the contracts; they are gone. Each stage below links its schema, and [`.kiro/steering/contracts.md`](../.kiro/steering/contracts.md) lists the pipeline order, what each stage reads, and the eight invariants that code checks. Worked examples cover four scenarios in [`schemas/examples/`](../schemas/examples/): the demo drive (`hdd_demo`), a swollen power bank that the gate blocks (`swollen_power_bank`), a Bluetooth speaker (`bluetooth_speaker`) and a PC fan (`pc_fan`). `uv run -q --with jsonschema python schemas/check.py` validates them and every category template. The two snippets on this page are copied from the `hdd_demo` examples and validate against their schemas too.

### 1 · Detector

**In:** up to 8 overview frames at 1280 px on the long edge, up to 4 label crops at full resolution (up to 2,576 px) plus a copy rotated 180° for crops with little text, and the OCR table. Each image is labelled in the prompt, for example "frame 3, t=4.2s".
**Tools:** none; it reads the images directly. Images arrive as base64, at most 5 MB each and 20 image blocks per request.
**Out:** `DetectionResult`, [`schemas/detection_result.schema.json`](../schemas/detection_result.schema.json).

Rules: copy every identifier exactly as printed, with `?` for an unreadable character; never infer a model number from appearance alone; always give a category, even when the brand is unknown. "No label" is a normal path: `label_found: false` plus a `refilm_hint`. The Detector reports evidence and no confidence number.

The demo drive's result, copied from [`schemas/examples/hdd_demo/detection_result.json`](../schemas/examples/hdd_demo/detection_result.json):

```json
{
  "candidates": [
    {
      "brand": "Western Digital",
      "model": "WD5000AAKX",
      "category": "3.5in SATA hard drive",
      "evidence": [
        "label text 'WD5000AAKX' in frames 3 and 4, and in label crop 1",
        "label text 'Western Digital' in frame 3",
        "SATA data and power connectors on the short edge in frame 6",
        "3.5-inch drive shape with Torx screws around the lid in frame 1"
      ]
    }
  ],
  "identifiers": [
    {
      "type": "model_number",
      "value": "WD5000AAKX",
      "frames": [3, 4],
      "ocr_agrees": true
    }
  ],
  "label_found": true,
  "refilm_hint": null,
  "visible_condition": "Casing intact and label readable; no dents, burn marks or missing screws visible.",
  "frames_used": [1, 3, 4, 6]
}
```

### 2 · Researcher

**In:** `DetectionResult`, the frames, and the results of the code lookups.
**Tools:** `search` (Brave or Tavily), `fetch_page` and `fetch_image`, all running in our code because Bedrock has no server-side web tools. `reverse_image` runs only when the Detector found no identifier. The fetch tools refuse private, loopback, link-local and cloud-metadata addresses, and check again after DNS resolution. In replay mode every tool and lookup returns its recorded result with no network call, and the model request names each result by its tool call, not its content.
**Job:** for each candidate, find the official product page and at least 2 reference images, within 6 searches and 4 page fetches. Then score four features against the user's frames: label layout, connectors or ports, logo position, and shape.
**Out:** `VerifiedProduct`, [`schemas/verified_product.schema.json`](../schemas/verified_product.schema.json), with `verdict: match | mismatch | ambiguous`, specs, dimensions, reference images, and a `hint` for the Detector when the verdict is not a match ("the label says Seagate, not WD").

**Confidence is computed in code** from `confidence_basis`, never taken from the model:

| Evidence | Weight |
|---|---|
| OCR and the model agree on the model string | +0.5 |
| A lookup validates an identifier | +0.3 |
| The model is read by OCR on at least 2 distinct frames, and the brand, when the candidate has one, on at least one of them (`label_read_consistent`) | +0.3 |
| The user typed the model from the label (`user_typed`) | +0.3 |
| At least 3 of the 4 visual features match | +0.2 |
| An identifier conflicts | −0.4 |

At 0.8 or above the UI shows one candidate to confirm; from 0.5 to 0.8 it shows the top 3; below 0.5 it asks for a typed model number, which `POST /api/jobs/{id}/identify` takes (see [`.kiro/specs/identify-by-label/`](../.kiro/specs/identify-by-label/design.md)). A clear label alone reaches 0.8 (0.5 + 0.3), and so does a typed model that OCR also read. An identifier that the Detector gave but OCR contradicts on a frame with text earns nothing and cannot be the only basis for a candidate's model. A still photo of the label is still open.

### 3 · Teardown

**In:** the confirmed `VerifiedProduct` and the category template settled at the product-confirm pause, or none when the user picked "none of these".
**Tools:** the iFixit API 2.0 (search, `/wikis/CATEGORY`, `/guides/{id}`), called with our API key on every request because anonymous access ends on 2027-01-01. The API has no parts or tools endpoint, so fasteners and access paths come from the guide steps.
**Out:** `PartsList`, [`schemas/parts_list.schema.json`](../schemas/parts_list.schema.json). The demo drive's list is [`schemas/examples/hdd_demo/parts_list.json`](../schemas/examples/hdd_demo/parts_list.json).

Source priority:

1. An iFixit guide for the exact model.
2. An iFixit guide for the product family or category, found by walking `ancestors` and `children`.
3. A link to the manufacturer's manual.
4. For radio devices only (`radio_device: true`), an FCC ID link that the user opens. There is no automated FCC exhibit or internal-photo lookup (D10).
5. The team-written category template settled at the confirm pause. Its parts carry `basis: "template"`, and the PartsList records the template as its one `kind: "template"` source, which is where the Modeler later finds the dimension table. The job then asks for the one photo that the template's `confirm_photo` describes: the opened device for most templates, the closed one when a hazard means it must stay shut, as for `usb_charger`. The request appears beside the first ideation round, and the job never waits for it.

When the user picked "none of these", the PartsList comes from priorities 1 to 4 alone, or from inference when none of them has the device. It gets no template source and no photo request, and every part gets `salvage_value: "low"` and an empty `reusable_as`. That is the path for devices no template covers, such as a CRT or a laptop power brick, which the gate then blocks.

How it works: code parses the guide JSON first (`tools[]` becomes `tools_required`; caution lines become hazard candidates). Then one Claude call extracts, per step, the verb, object, fastener count and type, and step reference, and, per part, the parts that must come off before it (`access_path`). Code rejects the extraction unless every referenced line and part exists and the `access_path` graph is acyclic and agrees with the step order. Any part without a citation gets `basis: "inference"`. `salvage_value` and `reusable_as` come from the category template, even when an iFixit guide exists.

**iFixit content is transient.** Raw responses live in Redis for at most 24 hours. Artifacts and replay fixtures store only guide ids, revision ids, authors, license, links and our own wording; guide content is re-fetched when the viewer displays it. The fixture key names a guide by its `(guideid, revisionid)`, and in replay the iFixit client returns a record that holds references only, never step text. The viewer credits iFixit and the guide authors, links to the source steps, keeps the guide's parts and tools links (with the parts purchase links next to any guide it shows), and keeps iFixit's warnings visible.

`access_path` sets the teardown order: the Manual walks it, and the order check tests the StepGraph against it. It does not reach the bpy worker, which reads no PartsList: the worker takes each part's explode direction from the first teardown step that translates the part ([`.kiro/steering/blender.md`](../.kiro/steering/blender.md), "Export").

### Safety gate (rules plus one model pass)

The hazard rule table, the required manual step for each hazard class, and the disposal card are defined in [`.kiro/steering/safety-policy.md`](../.kiro/steering/safety-policy.md); this section only summarises them. The gate reads the `PartsList` and writes a `SafetyReport` ([`schemas/safety_report.schema.json`](../schemas/safety_report.schema.json)).

The rule table runs first, in code. Then one short model pass may add findings for parts the rules missed (`origin: "model"`), but a model finding never lowers an outcome that a rule set.

| Outcome | Examples | Effect |
|---|---|---|
| `block_job` | CRT, microwave, refrigerant appliance, ionization smoke detector, swollen or damaged lithium pack | The job moves to `blocked` and ends with a `DisposalHandoff` card ([`schemas/disposal_handoff.schema.json`](../schemas/disposal_handoff.schema.json)): why the job stopped, what to do now, what not to do (trash, curbside bin, mail), drop-off links for the user's ZIP code, and the manufacturer contact for damaged batteries. The card links out to locators and caches no Earth911 data. |
| `block_part` | Beryllium oxide ceramic; opening a mains power supply or inverter | The part stays where it is. The Manual routes around it and the Ideator treats it as forbidden. A mains supply is reused only as a sealed unit, instead of getting a discharge step. |
| `warn_constrain` | Intact lithium cell, camera flash capacitor, CCFL backlight, toner | The part is forbidden in builds, and the Manual adds the required step. |
| `warn` | Button cell; loose magnets as a build output | The Manual shows the text on every step that touches the part. |
| `note` | Lead solder; data-bearing media; magnets in place, sharp edges, glass | Shown the same way as `warn`. |

`SafetyReport.forbidden_parts` lists every `block_part` and `warn_constrain` target. Any lithium cell yields `warn_constrain` or a block, never less. The demo hard drive proceeds with data and magnet notes, plus loose-magnet warnings for the salvaged magnets: its platter still holds the old drive's data, and the magnets become an ingestion risk once they are loose.

### 4 · Ideator (conversational)

**In:** `PartsList`, `SafetyReport`, and a `UserInventory` ([`schemas/user_inventory.schema.json`](../schemas/user_inventory.schema.json)): extra parts and tools the user has or will buy, with ids prefixed `inv_`.
**Out:** one `BuildIdeas` per chat round ([`schemas/build_ideas.schema.json`](../schemas/build_ideas.schema.json)), sorted into three tiers.

- **Tier 0 · parts only:** everything comes from the device.
- **Tier 1 · + extras:** at most 3 cheap, common extras, each with an estimated cost and, when the user declared it, the `inventory_id` of the matching inventory item.
- **Tier 2 · + tools:** needs a tool the user doesn't have yet, such as a soldering iron, drill, or 3D printer.

Each idea lists the parts it uses, the extras, the tools, a difficulty from 1 to 5, a time estimate, and a one-line pitch.

**The closed-world validator** runs in code. It rejects an idea that uses a part id missing from the parts list and the inventory, or lists an extra whose `inventory_id` is missing from its own `parts_used` or from the inventory (`unknown_part`); uses a forbidden part (`forbidden_part`); breaks its tier's extras limit (`too_many_extras`); is a tier 2 idea that needs no missing tool (`missing_tool`); is a weapon or a high-voltage build (`weapon_or_high_voltage`); or is powered by a salvaged cell (`powered_by_salvaged_cell`). Each rejected idea moves to `BuildIdeas.rejected` with its reason, and **the UI shows the rejected ideas with their reasons**. [`docs/demo-project.md`](demo-project.md) describes the rejection the demo shows.

The chat keeps every round so the user can say "like idea 2, but without drilling", and it uses one model and one effort level for the whole conversation so the prompt cache survives. It ends when the user commits to a `ChosenBuild` ([`schemas/chosen_build.schema.json`](../schemas/chosen_build.schema.json)), a frozen snapshot of the idea.

### 5 · Manual

**In:** `PartsList`, `ChosenBuild`, `SafetyReport` and `UserInventory`.
**Out:** `StepGraph` ([`schemas/step_graph.schema.json`](../schemas/step_graph.schema.json)): teardown steps first, then build steps, linked by `depends_on`.

- **Full salvage, ordered by walking `access_path`** ([`docs/kiro-inputs/manual.md`](kiro-inputs/manual.md), requirement 1). The teardown frees every part the build uses, and also takes out every other part whose `source` is a cited source (a `PartsList.sources` entry whose `kind` is not `template`), so the user keeps every documented part. A part that only the category template lists stays in the device unless the build uses it or it lies on the `access_path` of a part that the build uses or that comes out, because no cited step shows how to remove it. Salvage skips every part in `SafetyReport.forbidden_parts` and every part whose `access_path` includes a `block_part` target. The teardown ends when the last of these parts is out: 10 steps for the demo drive, 5 of them on the platter's path.
- The Manual routes around every `block_part` target and never instructs opening it.
- Each `SafetyReport` required step appears in the warnings of the first step that touches its part.
- Sizes such as a clock shaft's diameter and thread come from `UserInventory.extras[].spec`, not from assumptions. When a build step needs a size that no `spec` gives, the step tells the user to measure it.
- **Order check before the Modeler.** Code verifies that `depends_on` forms a DAG and that every teardown step comes after the steps that remove its part's `access_path`. On a failure the Manual reruns once with the error.

Each step's `anim` block says what moves, not how it is keyframed; the viewer turns it into a clip at runtime. A teardown `translate` moves the part along its removal direction. One teardown step for the demo drive, copied from [`schemas/examples/hdd_demo/step_graph.json`](../schemas/examples/hdd_demo/step_graph.json) (step 1, which it depends on, finds the screw hidden under the label):

```json
{
  "steps": [
    {
      "id": "teardown_02",
      "n": 2,
      "phase": "teardown",
      "title": "Undo the seven lid screws and lift off the lid",
      "action": "unscrew",
      "parts": ["lid"],
      "tool": "Torx T8",
      "fasteners": 7,
      "instruction": "Undo all seven Torx T8 screws: six around the edge and the one you found under the label. Keep them in a small cup. Lift the lid straight up; if it sticks to its gasket, slide the spudger under one edge and lift gently. Do not touch the shiny platter inside, because fingerprints will show on the clock face.",
      "warnings": [],
      "depends_on": ["teardown_01"],
      "anim": { "target": "lid", "type": "translate", "vector_mm": [0, 0, 100], "duration_s": 2, "tool_anim": "screwdriver_spin" },
      "camera": { "focus": "lid", "angle": "iso_front" },
      "source": "S1#step4,S2#step1-2"
    }
  ]
}
```

### 6 · Modeler (typed ScenePlan + fixed bpy worker)

**In:** `VerifiedProduct` (dimensions), `PartsList`, `StepGraph`, and the dimension table named by the `dimensions_ref` of the template that `PartsList.sources` records.
**Out:** a `ScenePlan` ([`schemas/scene_plan.schema.json`](../schemas/scene_plan.schema.json)). The bpy worker turns it into a static GLB for the web viewer (`glb_key`), an exploded GLB for Scene Viewer on Android (`exploded_glb_key`), an exploded USDZ for AR Quick Look on iOS (`usdz_key`), a thumbnail, and `manifest.json` ([`schemas/model_manifest.schema.json`](../schemas/model_manifest.schema.json)). The demo drive's plan and manifest are [`schemas/examples/hdd_demo/scene_plan.json`](../schemas/examples/hdd_demo/scene_plan.json) and [`schemas/examples/hdd_demo/model_manifest.json`](../schemas/examples/hdd_demo/model_manifest.json).

The Modeler writes no Blender code. There is no `execute_blender_code` in production and no MCP server for Blender in the cloud: the MCP for Blender add-on refuses commands under `blender -b`, its socket has no authentication, and its telemetry may train AI models (D3). It stays a local tool inside Kiro, committed as disabled in `.kiro/settings/mcp.json`.

Part geometry, following [`.kiro/steering/blender.md`](../.kiro/steering/blender.md) ("Parametric first") and [`docs/kiro-inputs/modeler.md`](kiro-inputs/modeler.md):

1. **Parametric primitives** (`box`, `cylinder`, `disc`, `ring`, `plate`) for every device part, sized from spec-sheet dimensions and the dimension table that the category template's `dimensions_ref` names, such as [`templates/dimensions/hdd_35.json`](../templates/dimensions/hdd_35.json). The file name is never guessed from the category. Materials come from a fixed enum. Since 2026-12-01 a box or plate may round its upright corners (`corner_radius`), and one part may be drawn as several primitives (`pieces`) that stay inside the part's own box.
2. **Asset cache** (`shape: "cached_asset"`) for tools and build extras listed in [`assets/ASSETS.md`](../assets/ASSETS.md), such as `torx_screwdriver` and `spudger`. Each asset is downloaded once, by hand; the worker never fetches from an asset library at run time, and Poly Pizza is not used. Poly Haven (CC0) comes first. It has a flathead screwdriver but no Torx driver or spudger, so the cached screwdriver gets a parametric Torx T8 tip, and the spudger is a Sketchfab CC BY model, credited in `assets/ASSETS.md` and in the manifest's `attribution`.
3. **Nothing else in v1.** Generated meshes arrive as one fused object (an inference in report 06), so they suit only decorative hero objects; they are a stretch goal, made offline and cached.

The pre-baked demo scene is not a cached asset: its static GLB, exploded GLB and exploded USDZ are kept with the demo fixtures (`docs/kiro-inputs/modeler.md`, requirement 5), so the demo never waits on the worker.

**Tool parts.** A step names its tool only as free text, so the Modeler maps each step whose `anim.tool_anim` is not `none` through a fixed table (`screwdriver_spin` with a Torx tool → `torx_screwdriver`; `spudger_pry` → `spudger`) and adds each mapped tool once, as a `cached_asset` part. The viewer uses the same table to find the node that plays the tool animation.

**Placement.** The ScenePlan is in millimetres, Z-up, with the device's bottom face on z = 0 and the device centred on X and Y. Every device part stays inside the envelope: `VerifiedProduct.product.dimensions_mm`, or the dimension table's `envelope` when that is missing. Tools and build extras (`inv_` ids) rest on a bench beside the device and are exempt. `position` and `rotation_deg` are world coordinates even when `parent` is set; `parent` only groups nodes. Static context parts that no step moves, such as the base casting, are allowed and appear in the manifest like any other part.

The bpy worker:

- runs with fixed code, headless, on CPU, as an arbitrary non-root UID: `blender -b --factory-startup --python-exit-code 1 --python blender/worker.py -- <in_dir> <out_dir>`; it never runs model-written Python;
- reads `scene_plan.json`, `step_graph.json`, `verified_product.json` and, when the template names one, the dimension table as `dimensions.json` from `<in_dir>`;
- creates one object per ScenePlan part, named with the part id, and stores part metadata as custom properties so it exports to glTF `extras`;
- converts the plan's millimetres (Z-up) to glTF metres (Y-up) and exports a **static** GLB with no animations;
- writes each part's bounding box and explode vector, each step's `anim`, and the camera presets to `manifest.json`. Tools, build extras and static context parts get a zero explode vector; every other part gets the direction of its first teardown `translate`, with a length that falls evenly from 1 for the first part out to 1/n for the last of n, or zero when no step translates it;
- exports one static exploded pose twice, as a GLB for Scene Viewer and as a USDZ with Blender's own USD exporter for AR Quick Look, when `export.usdz_exploded` is true (the default);
- renders a small thumbnail with **Cycles on CPU** as its check frame (EEVEE needs a GPU, and the MCP `look` tool needs a UI session);
- exits non-zero with a JSON error naming the part when an id is duplicated or a device part falls more than 10% outside the envelope ([`docs/kiro-inputs/bpy-worker.md`](kiro-inputs/bpy-worker.md), requirement 8). Tools and build extras are exempt (`docs/kiro-inputs/modeler.md`, requirement 2), and with no envelope at all the worker skips the check and logs a warning. The Modeler then revises the plan once.

After export, glTF-Validator checks both GLBs, and glTF Transform compresses them with node names kept: `join` and `flatten` would merge part nodes and break the step player.

Where it runs: on OpenShift, one Job per model ([`deploy/openshift/templates/blender-job.yaml`](../deploy/openshift/templates/blender-job.yaml)), in which a fetch step copies `<in_dir>` from S3, Blender runs with no Secret and no S3 client, and an upload step copies `<out_dir>` back. On the judges' VM, the modeling worker starts one Blender container per job through the Podman socket. Under `compose.yaml` no Blender runs, so only the pre-baked demo model is available locally.

**Spike result** ([`spikes/README.md`](../spikes/README.md), `spikes/bpy-hdd/`): on a 4-core CPU-only VPS, the HDD built as 9 objects named by part id, with names and custom properties reaching the GLB. The static GLB was 118 KB uncompressed, the exploded USDZ 74 KB, and a 320×240 Cycles thumbnail at 16 samples took about 6 seconds. The manifest validated against its schema. Caveats: the `bpy` wheel lacks MeshOptimizer, so meshopt compression happens in glTF Transform; the real worker needs better lighting than the spike's single sun lamp; and some HDD part sizes are still placeholders marked `measure`.

### Viewer behaviour

The viewer spike ([`spikes/README.md`](../spikes/README.md), `spikes/viewer/`) proved the step player, ghosting, outline, explode slider, camera presets, lighting and AR link markup in desktop Chrome, using the bpy spike's files. The rest of this list comes from the web-client spec input, [`docs/kiro-inputs/web-client.md`](kiro-inputs/web-client.md).

- The 3D canvas fills the screen. The steps sit in a react-modal-sheet bottom sheet with snap points and no backdrop, so the canvas stays orbitable.
- The viewer loads the static GLB and `manifest.json` and maps each manifest part id to its scene node.
- **Tapping step k** snaps every part to its pose after step k−1, then plays step k's clip once and holds its last frame. The clip is built at runtime from the step's `anim` block: a position track for `translate`, a quaternion track for `rotate`, an opacity track for `fade_in` and `fade_out`, and none for `none`. When `anim.tool_anim` is set, the mapped tool node spins (`screwdriver_spin`) or rocks (`spudger_pry`) for the same time. Going back works: in the viewer spike, stepping back from the head-arm step put the arm back in place.
- **Ghosting, LEGO style:** parts removed in earlier steps fade to 30% opacity (`depthWrite` off, `renderOrder` 1), and the moving part gets a drei `<Outlines>` outline with no postprocessing pass.
- **Exploded view:** a slider offsets each part by its manifest `explode_vector` times the slider value.
- **Camera:** each step moves the camera to its preset with drei `CameraControls.setLookAt(..., true)`.
- **Lighting:** metallic parts render black without an environment map, so the viewer uses `RoomEnvironment` through `PMREMGenerator`, with no network fetch.
- Each step's card shows the tool, fastener count and warnings. An attribution card credits iFixit and the guide authors, links the source steps, keeps the guide's parts and tools links (with the parts purchase links next to the guide), and lists asset credits from the manifest.
- **View in AR** opens the static exploded model: a plain `<a rel="ar">` link to the USDZ with a thumbnail child on iOS, and a Scene Viewer intent that opens the exploded GLB on Android. The button is hidden when the key it needs is null. In-app browsers run on WKWebView, where Quick Look fails, so judges should open the link in Safari.
- **Try the recorded demo** on the start screen calls `POST /api/jobs/demo` and needs no recording; each pause of that job is pre-filled from the status endpoint's `recorded_inputs`.
- When the status carries a `confirm_photo` text, the chat shows it beside the first round with three optional answers: a photo, a reported problem naming a part, or "wrong category".
- A blocked job shows the DisposalHandoff card instead of a viewer.
- Performance target: 30 fps on a mid-range phone, with `frameloop="demand"` and drei `PerformanceMonitor`.

Not yet checked: a real iPhone (Safari transparency sorting, AR Quick Look), a mid-range Android phone (Scene Viewer), frame rate, and build-step and tool-animation playback.

## Stretch: native iOS scanning module

This depends on the Expo app, which is itself a stretch goal since D1. Once the core pipeline works, add a small Swift module through the Expo Modules API, called from TypeScript. It needs a development build, not Expo Go.

- **ARKit measuring:** the user taps two points on the real device to measure it, as a check against the Researcher's spec-sheet dimensions.
- **Object Capture** (iOS 17+, LiDAR devices): scan the user's actual device into a textured mesh. The step player animates one named node per part, which a single scanned exterior would not give (inference: no research report covers Object Capture), so a scan could serve only as a reference model or a dimension check, and the per-part primitives stay the geometry the step player animates.

This is optional. The Researcher already gets official dimensions from spec sheets, and the Modeler scales parts from those.

## Making it a Kiro project

The `.kiro/` folder is committed at the repository root, as the hackathon rules require.

- **Steering** ([`.kiro/steering/`](../.kiro/steering/)):
  - Always included: `product.md`, `tech.md`, `structure.md`.
  - Included when matching files are open: `contracts.md` (pulls each schema in with `#[[file:...]]`), `safety-policy.md`, `blender.md`, `deploy.md`, `testing.md`.
  - Manual: `demo-script.md`.
- **Hooks** ([`.kiro/hooks/`](../.kiro/hooks/)): six hooks as `<id>.json` files in the v1 format. All use command actions, which cost no Kiro credits.

  | Hook | Trigger | Runs |
  |---|---|---|
  | `validate-contracts` | a JSON file under `schemas/` or `templates/categories/` is saved | `schemas/check.py` |
  | `post-task-checks` | a spec task finishes | `scripts/kiro/post-task.sh`: schema check, then backend and web checks in replay mode |
  | `spec-traceability` | a spec Markdown file is saved | `scripts/kiro/traceability.py`: lists requirement criteria no task or property covers |
  | `replay-on-prompt-change` | a stage's `backend/agents/<stage>/prompt.md` is saved | `scripts/kiro/replay_on_prompt_change.py`: that stage's tests in replay mode, so a missing fixture names the hash to re-record |
  | `guard-secrets` | before an agent write | `scripts/kiro/guard_secrets.py`: blocks writes to secret-bearing and ignore files |
  | `usage-log` | the agent finishes a turn that changed files | `scripts/kiro/usage-log.sh`: appends to the usage log that feeds the write-up |

- **Custom agents** ([`.kiro/agents/`](../.kiro/agents/)): `contract-reviewer`, a read-only reviewer that checks a new spec against the schemas, examples and templates; and `blender-dev`, which brings MCP for Blender for work on `blender/` against a Blender on the same machine only.
- **MCP** ([`.kiro/settings/mcp.json`](../.kiro/settings/mcp.json)): Context7 and the AWS Documentation MCP server are enabled; MCP for Blender is committed with `"disabled": true` and telemetry off, for local work only.
- **Specs:** one per agent stage plus the orchestrator, LLM replay, bpy worker, web client and infra, twelve in all, to be created in `.kiro/specs/` from the requirements the team wrote by hand in [`docs/kiro-inputs/`](kiro-inputs/); Kiro generates the design and tasks from them. The detector, researcher, teardown, safety-gate, ideator, manual, llm-replay and web-client specs are requirements-first; the orchestrator, modeler, bpy-worker and infra specs are design-first. Each spec input that lists properties gets property-based tests, which cover the contract invariants. The web-client and infra inputs list none: the web client uses unit tests for the clip builder and explode math, plus one Playwright smoke test. Build order and the credit budget are in [`docs/kiro-inputs/README.md`](kiro-inputs/README.md).

## Open questions

Answered by research or by the round-2 kickoff files:

- **3D on React Native.** Moved to the web (D1). The React Native 3D stack was the riskiest part of the client; an Expo build is now an optional stretch test.
- **Do animations survive the USDZ export?** No: one USDZ plays one timeline, and Scene Viewer plays only the first clip. AR shows the static exploded model (D4); the steps animate only in the web viewer.
- **AR launcher.** No `<model-viewer>` in v1 (`.kiro/steering/tech.md`): a plain `rel="ar"` link to the exploded USDZ on iOS and a Scene Viewer intent for the exploded GLB on Android, as the viewer spike and the web-client spec input do.
- **Where Blender runs.** No GPU box is needed: check frames render with Cycles on CPU, and the spike's thumbnail took about 6 seconds on a 4-core VPS.
- **Detector retries.** At most 2, in this page and in the orchestrator, detector and researcher spec inputs. The "Retry rule" in `docs/research/04-detection.md` still describes one retry; the spec inputs supersede it.
- **Geometry order.** Parametric parts first, the asset cache only for tools and build extras, in `.kiro/steering/blender.md` and `docs/kiro-inputs/modeler.md` alike.
- **Video length and size.** At most 30 seconds, uploaded with one presigned PUT; a 30-second clip is roughly 33 MB (an estimate in report 07).
- **Cost of the ideation loop.** Three Opus rounds cost about $0.11. Keep one model and one effort level per conversation, because changing effort clears the cache.
- **Legal and safety wording.** The "Wording" section of `.kiro/steering/safety-policy.md` settles it, building on the patterns in `docs/research/10-safety-impact.md` §4: one imperative warning on the step where it applies, the disclaimer pattern on every manual, and no weapon or high-voltage builds. These are patterns, not legal advice.

Still open:

- **Real phones.** Does ghosting sort transparency correctly in iOS Safari, does the exploded USDZ open in AR Quick Look and the exploded GLB in Scene Viewer, and is the frame rate acceptable on mid-range Android? These are the week-1 phone tests.
- **Media worker spec.** The frame picker and the OCR pass are a pipeline stage in `.kiro/steering/contracts.md`, but no spec input in `docs/kiro-inputs/` builds them; `detector.md` only consumes their output. Give them a spec, or a requirement in an existing one.
- **Schema descriptions that lag the steering.** In each case below the steering files and spec inputs hold, and the schema owners need to update the description. No field, type or constraint changes.
  - `schemas/model_manifest.schema.json`: `explode_vector` says it is derived from `access_path`, and the top-level description names only the static GLB and the exploded USDZ, leaving out `exploded_glb_key`. `contracts.md`, `blender.md` ("Export") and `docs/kiro-inputs/bpy-worker.md` (requirement 4) derive explode vectors from the StepGraph, and the worker writes an exploded GLB as well.
  - `schemas/scene_plan.schema.json`: it calls the ScenePlan the bpy worker's only input, and names the envelope `VerifiedProduct.dimensions_mm`. The worker also reads the StepGraph, the envelope and the dimension table, and the envelope field is `VerifiedProduct.product.dimensions_mm` (`blender.md`, `bpy-worker.md`, `modeler.md`).
  - `schemas/parts_list.schema.json`: the top-level description says `access_path` sets the teardown order and the exploded-view direction. It sets only the teardown order: the worker reads no PartsList and takes explode directions from the StepGraph (section "3 · Teardown" above).
  - `schemas/common.schema.json`: `SourceRef.ref` gives `templates/hdd_35.json` as its example path. Templates live at `templates/categories/<category>.json`, as `docs/kiro-inputs/teardown.md` (requirement 9) and every example in `schemas/examples/` have it.
- **Re-identifying at the confirm pause.** Built for the typed model: `POST /api/jobs/{id}/identify` (`.kiro/specs/identify-by-label/`) adds the typed text as candidate 0 and reruns only the Researcher, up to 3 times per job. Still open: a label *photo* at this pause, and a rerun of the Detector with new frames, which would need a transition back to `detecting`.
- **Raw video cleanup schedule.** `docs/kiro-inputs/orchestrator.md` sets `delete_after` to 24 hours after processing and runs the cleanup task daily, so a video can stay for up to about 48 hours. To keep report 10's "within 24 hours" and the consent screen's promise, run the cleanup at least hourly, or delete the video as soon as its keyframes are extracted.
- **Blender cold start.** The image pull size and cold start are unmeasured; measure them in week 1. Report 06 suggests one warm Blender worker if a Job takes more than 30 seconds, and report 08 points out that this conflicts with one Job per model, the design on this page. The team picks one. A warm worker would not fit the fixed CLI as it stands, which takes one `<in_dir>` and `<out_dir>` per Blender process: it would need a loop that takes a new pair for each job, which changes the worker contract in `.kiro/steering/blender.md`. The demo plan's budget is 60 seconds on 2 vCPU (`docs/kiro-inputs/bpy-worker.md`, requirement 9), and the demo model is pre-baked either way.
- **Developer Sandbox limits.** Do its CPU quota and Jobs fit our workloads, the Blender Job included? Test in week 1.
- **OCR accuracy.** Run the 10-device test set from `docs/research/04-detection.md` before quoting any accuracy figure.
- **iFixit licensing.** Does a prize-bearing hackathon entry count as commercial use, and is a derived `PartsList` a "derivative dataset"?
- **Bedrock.** Do the AWS credits cover Claude on Bedrock, which is billed through Marketplace? Do the 5.5 models on Bedrock allow the `none` data-retention mode?
