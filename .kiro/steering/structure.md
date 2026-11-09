---
inclusion: always
---

# Structure

```
web/                      Vite + React + TypeScript client
  src/capture/            video capture (input capture=environment) and presigned upload
  src/api/                API client; types generated from schemas/
  src/viewer/             3D manual: manifest loading, runtime clips, ghosting, explode, camera rig, step sheet, AR links
backend/                  Django project (WSGI)
  config/                 settings, urls, celery app, wsgi
  jobs/                   Job and Artifact models, state machine, status endpoint, presigned uploads
  agents/<stage>/         one package per stage: media, detector, researcher, teardown, safety, ideator, manual, modeler
                          each holds prompt.md (system prompt), run.py (validate input, call llm.run, validate output)
                          and tests/ (replay-mode tests; the replay-on-prompt-change hook runs them)
  agents/llm/             llm.run(stage, inputs, output_model, *, replay=False): providers bedrock, anthropic, replay;
                          fixture and tool-record recorder; run.py passes replay=job.replay
  agents/tools/           search, fetch_page, fetch_image (SSRF guard), FCC/UPC lookups, iFixit client, each taking
                          the same replay flag; category-template matcher (longest alias)
  contracts/              Pydantic models generated from schemas/; never edited by hand
blender/                  bpy worker: reads a ScenePlan (plus the StepGraph and the envelope), writes a static GLB, an exploded GLB and USDZ, thumbnail, manifest
assets/                   CC0/CC-BY assets with ASSETS.md provenance
schemas/                  JSON Schemas (source of truth), examples/, check.py
templates/                categories/ (teardown fallback, schema category_template) and dimensions/, in our own wording
fixtures/<stage>/         replay fixtures named by request SHA-256; fixtures/tools/<tool>/ holds tool and lookup
                          records; fixtures/demo/inputs.json holds the demo job's recorded pause inputs
deploy/                   containers/, vm/ (Quadlet, Caddy), openshift/ (Kustomize base and overlays)
scripts/kiro/             commands run by .kiro/hooks
docs/                     architecture, research, kiro-inputs, kiro/usage-log.md
```

## Conventions

- **One stage, one package.** A stage reads exactly the artifacts listed in `contracts.md` and writes exactly one. Shared helpers go in `agents/llm/` or `agents/tools/`, never in another stage's package.
- **Part ids are the join key.** The same snake_case id appears as the PartsList id, the Blender object name, the glTF node name and the manifest entry.
- **Generated code stays generated.** Regenerate `backend/contracts/` and `web/src/api/types.ts` from `schemas/` after a schema change. Edit the schema, not the output.
- **Python** is 3.12, managed with `uv`; lint with ruff, test with pytest and Hypothesis. **TypeScript** is strict; test with Vitest.
