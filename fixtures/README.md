# Replay fixtures

Recorded model calls for `LLM_PROVIDER=replay` (the `llm-replay` spec input). Layout:

- `fixtures/<stage>/<sha256>.json`: one recorded response per canonical request, named by the SHA-256 of that request.
- `fixtures/demo/inputs.json`: the demo-drive job's recorded pause inputs, as `{"endpoint", "body"}` entries in order (the `orchestrator` spec input, requirement 14).

Fixtures hold our own wording only: no iFixit text, no full-resolution user frames, no secrets. Recording one is a deliberate human step (`LLM_RECORD=1`). The app image copies this folder (`deploy/containers/Containerfile.app`).
