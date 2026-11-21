# Replay fixtures

Recorded model calls for `LLM_PROVIDER=replay` (the `llm-replay` spec input). Layout:

- `fixtures/<stage>/<sha256>.json`: one recorded response per canonical request, named by the SHA-256 of that request. Each holds `stage`, `key`, `prompt_version`, `request` (the canonical request), `response` (the answer in its contract's JSON form), `model_id`, `usage` and `recorded_at`; a seeded one also holds `"seeded": true` and has no model id or usage.
- `fixtures/tools/<tool>/<sha256>.json`: one tool or lookup record per call, named by the SHA-256 of (tool name, canonical arguments). An iFixit guide record holds references only (`backend/agents/tools/ifixit.py`). None is recorded yet.
- `fixtures/demo/inputs.json`: the demo-drive job's recorded pause inputs, as `{"endpoint", "body"}` entries in order (the `orchestrator` spec input, requirement 14). For the slice: `/inventory`, `/confirm`, `/choose`, hand-written from `schemas/examples/hdd_demo/`.
- `fixtures/demo/media/`: the demo video's recorded frame index and images (the `media` spec input, requirement 9). Not recorded yet.
- `fixtures/demo/model/`: the baked demo model: a static GLB, an exploded GLB, an exploded USDZ, a thumbnail and `manifest.json`.
- `fixtures/demo/ideator_round1_proposals.json`: five raw first-round ideas for the demo drive, before the validator runs.

Fixtures hold our own wording only: no iFixit text, no full-resolution user frames, no secrets. Recording one is a deliberate human step (`LLM_RECORD=1`). The app image copies this folder (`deploy/containers/Containerfile.app`).

## What is hand-made, as of 2026-11-20

Nothing here is a recorded model answer yet.

- `demo/model/` is the bake of `schemas/examples/hdd_demo/scene_plan.json` by `blender/worker.py` (2026-11-20, Blender 5.2.3): `model.glb`, `model_exploded.glb`, `model_exploded.usdz`, `thumbnail.png` and `manifest.json`. The screwdriver and the spudger are placeholder shapes (`assets/ASSETS.md`), so its `attribution` list is empty. Re-bake with the command in `blender/README.md`.
- `demo/ideator_round1_proposals.json` is hand-written. It stands in for the Ideator's model round until that is built; the validator that sorts it is real code (`docs/kiro-inputs/SLICE.md`).
- A fixture that the `seed_fixture` command writes carries `"seeded": true`: it is the hand-written example output, not a model's.
- `detector/1e2ea6ab….json` is seeded: `schemas/examples/hdd_demo/detection_result.json` stored under the demo job's Detector request by `manage.py seed_fixture detector` (2026-11-20). With no recorded media, that request holds no frames (`backend/README.md`, "The Detector"), so the answer's frame numbers point at nothing yet. The status document of a demo job counts it under `fixtures.seeded`.
- `manual/31144e50….json` and `modeler/beeaa708….json` are seeded the same way (2026-11-20): `schemas/examples/hdd_demo/step_graph.json` and `scene_plan.json`, stored under the demo job's Manual and Modeler requests by `manage.py seed_fixture manual` and `seed_fixture modeler`. Their requests are built from the example chain's artifacts, so they change, and must be seeded again, when an upstream example, a prompt, an output model or `templates/dimensions/hdd_35.json` changes.
