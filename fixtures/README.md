# Replay fixtures

Recorded model calls for `LLM_PROVIDER=replay` (the `llm-replay` spec input). Layout:

- `fixtures/<stage>/<sha256>.json`: one recorded response per canonical request, named by the SHA-256 of that request.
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
