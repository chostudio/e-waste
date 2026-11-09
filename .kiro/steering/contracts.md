---
inclusion: fileMatch
fileMatchPattern: ["schemas/**", "backend/agents/**", "backend/jobs/**", "web/src/api/**", "blender/**", "fixtures/**"]
---

# Stage contracts

Every agent hands off one typed JSON artifact. The JSON Schemas in `schemas/` are the single source of truth. Both kinds of code are generated from them, never written by hand:

- Pydantic v2 models, with `datamodel-code-generator`, into `backend/contracts/`;
- TypeScript types, with `json-schema-to-typescript`, into `web/src/api/types.ts`.

Generated Pydantic models drop the schemas' `if`/`then` conditions. So `run.py` validates each stage's output twice: once with the model, then against the JSON Schema with `jsonschema`. After any schema change, run `uv run --with jsonschema python schemas/check.py`; it also validates every file in `schemas/examples/`. Property tests draw inputs from the generated models with Hypothesis `from_type()` or polyfactory: hypothesis-jsonschema is fully tested only on older drafts, and these schemas use draft 2020-12.

## Pipeline order

| Stage | Reads | Writes |
|---|---|---|
| Media worker | video | frames, label crops, OCR table |
| Detector | frames, crops, OCR table | #[[file:schemas/detection_result.schema.json]] |
| Researcher | DetectionResult, frames | #[[file:schemas/verified_product.schema.json]] |
| *pause: user confirms the product* | | |
| Teardown | VerifiedProduct | #[[file:schemas/parts_list.schema.json]] |
| Safety gate | PartsList | #[[file:schemas/safety_report.schema.json]] (on a block: #[[file:schemas/disposal_handoff.schema.json]]) |
| Ideator (chat) | PartsList, SafetyReport, #[[file:schemas/user_inventory.schema.json]] | #[[file:schemas/build_ideas.schema.json]] |
| *pause: user chooses a build* | | #[[file:schemas/chosen_build.schema.json]] |
| Manual | PartsList, ChosenBuild, SafetyReport, UserInventory | #[[file:schemas/step_graph.schema.json]] |
| Modeler | VerifiedProduct, PartsList, StepGraph | #[[file:schemas/scene_plan.schema.json]] |
| bpy worker | ScenePlan, StepGraph | `.glb`, `.usdz`, #[[file:schemas/model_manifest.schema.json]] |

Shared types: #[[file:schemas/common.schema.json]]

## Invariants

Code checks each invariant, and each one is a property-based test. These checks are what make the agents' output trustworthy, so a failure blocks the stage instead of only logging a warning.

1. **Closed world.** Every `BuildIdeas.ideas[].parts_used` id exists in `PartsList.parts[].id` or `UserInventory.extras[].id`, and none appears in `SafetyReport.forbidden_parts`.
2. **Tiers.** Tier 0 has no extras. Tier 1 has at most 3 extras. Tier 2 names at least one tool missing from `UserInventory.tools`. Every `inv_` id in `parts_used` either appears as an extra's `inventory_id` or is a free item the user already owns; every extra's `inventory_id` appears in `parts_used`.
3. **Grounding.** Every `PartsList.parts[]` either carries `basis: "inference"` or `"template"`, or has a `source` whose prefix matches a `sources[].id`.
4. **Teardown order.** `StepGraph.steps[].depends_on` forms a DAG. A teardown step that removes part P comes after the steps that remove every part in P's `access_path`.
5. **Safety reaches the manual.** Every `SafetyReport.findings[].required_step` that targets a part appears in the warnings of the first step that touches that part.
6. **Lithium.** Any part classed `lithium_cell` or `damaged_lithium` produces `warn_constrain` or a block, never a lower outcome.
7. **Replay.** The same canonical request returns the same fixture byte for byte.
8. **Model to manifest.** Every ScenePlan part id appears exactly once in `ModelManifest.parts[].id`, and every StepGraph step appears in `ModelManifest.steps`.

## Confidence

The Detector reports evidence, not a confidence number. Code computes `VerifiedProduct.confidence` from `confidence_basis`, because models state confidence too high. The schema's description holds the weights.
