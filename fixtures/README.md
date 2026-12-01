# Replay fixtures

Recorded model calls for `LLM_PROVIDER=replay` (the `llm-replay` spec input). Layout:

- `fixtures/<stage>/<sha256>.json`: one recorded response per canonical request, named by the SHA-256 of that request. Each holds `stage`, `key`, `prompt_version`, `request` (the canonical request), `response` (the answer in its contract's JSON form), `model_id`, `usage` and `recorded_at`; a seeded one also holds `"seeded": true` and has no model id or usage.
- `fixtures/tools/<tool>/<sha256>.json`: one tool or lookup record per call, named by the SHA-256 of (tool name, canonical arguments). An iFixit guide record (`ifixit/`) holds references only, and a guide search record (`ifixit_find/`) holds a match level and guide ids (`backend/agents/tools/ifixit.py`). None is recorded yet; the three there are seeded (below).
- `fixtures/demo/inputs.json`: the demo-drive job's recorded pause inputs, as `{"endpoint", "body"}` entries in order (the `orchestrator` spec input, requirement 14). For the slice: `/inventory`, `/confirm`, `/choose`, hand-written from `schemas/examples/hdd_demo/`.
- `fixtures/demo/media/`: the demo video's recorded frame index and images (the `media` spec input, requirement 9). Not recorded yet.
- `fixtures/demo/model/`: the baked demo model: a static GLB, an exploded GLB, an exploded USDZ, a thumbnail and `manifest.json`.
- `fixtures/demo/ideator_round1_proposals.json`: five raw first-round ideas for the demo drive, before the validator runs.

Fixtures hold our own wording only: no iFixit text, no full-resolution user frames, no secrets. Recording one is a deliberate human step: `LLM_RECORD=1` with a live provider, then `manage.py record_stage <job id> <stage>`. The app image copies this folder (`deploy/containers/Containerfile.app`).

## What is hand-made, as of 2026-11-20

Nothing here is a recorded model answer yet.

- `demo/model/` is the bake of `schemas/examples/hdd_demo/scene_plan.json` by `blender/worker.py` (baked again on 2026-12-01 with Blender 5.3.0, after the head arm and the lid screws moved): `model.glb`, `model_exploded.glb`, `model_exploded.usdz`, `thumbnail.png` and `manifest.json`. The screwdriver and the spudger are placeholder shapes (`assets/ASSETS.md`), so its `attribution` list is empty. Re-bake with `scripts/rebake-demo.sh`, which also refreshes the Modeler fixture, the copies in `app/` and the example manifest.
- `demo/ideator_round1_proposals.json` is hand-written. It stands in for the Ideator's model round until that is built; the validator that sorts it is real code (`docs/kiro-inputs/SLICE.md`).
- A fixture that the `seed_fixture` command writes carries `"seeded": true`: it is the hand-written example output, not a model's.
- `detector/1e2ea6ab….json` is seeded: `schemas/examples/hdd_demo/detection_result.json` stored under the demo job's Detector request by `manage.py seed_fixture detector` (2026-11-20). With no recorded media, that request holds no frames (`backend/README.md`, "The Detector"), so the answer's frame numbers point at nothing yet. The status document of a demo job counts it under `fixtures.seeded`.
- `teardown/a62d7334….json` is seeded: `schemas/examples/hdd_demo/parts_list.json` stored under the demo job's Teardown request by `manage.py seed_fixture teardown` (2026-11-20). The status document counts it under `fixtures.seeded` too.
- `tools/ifixit_find/cc805bbd….json`, `tools/ifixit/d993d037….json` (guide 159818) and `tools/ifixit/a0ccc796….json` (guide 168938) are hand-written and carry `"seeded": true`, like a seeded fixture. They hold only what `docs/research/05-teardown-data.md` and the example PartsList give: no exact-model guide, the two family guides, their URLs, authors and license, guide 159818's 15 steps and empty tools list. They leave out the revision ids, the step and line ids, the caution flags, and guide 168938's steps and tools, which nobody has read from the API yet. Replace them with recorded records once the live iFixit client exists.
- `manual/31144e50….json` and `modeler/beeaa708….json` are seeded the same way (2026-11-20): `schemas/examples/hdd_demo/step_graph.json` and `scene_plan.json`, stored under the demo job's Manual and Modeler requests by `manage.py seed_fixture manual` and `seed_fixture modeler`. Their requests are built from the example chain's artifacts, so they change, and must be seeded again, when an upstream example, a prompt, an output model or `templates/dimensions/hdd_35.json` changes.
