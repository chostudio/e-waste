---
inclusion: always
---

# Tech

Decisions D1–D10 in `docs/research/README.md` set this stack. Change a line here only together with that decision.

| Layer | Choice |
|---|---|
| Client | Mobile web app: React, TypeScript, Vite, `@react-three/fiber`, drei. AR uses `<model-viewer>` (AR Quick Look on iOS, Scene Viewer on Android). |
| API | Django + Django REST Framework on WSGI (gunicorn). The client polls the job status; there are no WebSockets in v1. |
| Pipeline | Celery with a Redis broker: one chain per automatic segment, stopping at each human pause. |
| Agents | Claude through the Anthropic Python SDK, on Amazon Bedrock or the first-party API, selected by `LLM_PROVIDER`. |
| 3D | A fixed bpy worker on Blender 5.2 LTS, headless (`blender -b`) and CPU-only. It turns a ScenePlan into a static GLB plus `manifest.json`. |
| Data | Postgres for jobs and artifacts; S3 for video, frames and models, reached through presigned URLs. |
| Containers | Podman with Red Hat UBI 9 base images, run as an arbitrary non-root UID. |
| Hosting | OpenShift (Developer Sandbox) to build and record the video. One EC2 VM running the same images under Podman serves judges until 2027-01-29. |

## Rules that come from research

- **Structured output.** Call `client.messages.parse()` with the stage's Pydantic model, which is generated from `schemas/`. Allow one repair retry on a validation error. Leave `tool_choice` on auto: Opus 5.5 rejects a forced tool choice.
- **No server-side web tools.** Bedrock has no server-side web search, web fetch or image URLs. The Researcher's `search`, `fetch_page` and `fetch_image` tools run in our code, behind the SSRF guard. Images go to the model as base64, at most 5 MB each and 20 image blocks per request. Send overview frames at 1280 px on the long edge to save tokens. Send label crops at full resolution, up to 2,576 px: small text needs the pixels.
- **Replay by default.** Development, tests and CI run with `LLM_PROVIDER=replay`. Fixtures are keyed by the SHA-256 of the canonical request, and a real model call happens only when a prompt or schema changes.
- **iFixit content is transient.** Pass guide content to the model per request, and cache raw responses in Redis for at most 24 hours. Artifacts and fixtures store guide ids, links and our own wording. iFixit's terms forbid storing their content or building datasets from it. Every request sends the API key, because anonymous access ends 2027-01-01.
- **Steps animate in the viewer.** The bpy worker exports one named node per part and no per-step clips. Ghosting, exploded view and cameras happen in the viewer. Blender's glTF export drops material animation, and AR plays only one timeline.
- **Check frames render with Cycles on CPU.** EEVEE needs a GPU.
- **The bpy worker executes plans, not code.** It runs a ScenePlan with fixed code and never runs model-written Python. In the cloud there is no MCP server for Blender.
