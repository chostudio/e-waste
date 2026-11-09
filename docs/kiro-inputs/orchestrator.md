# Spec input: orchestrator

Paste the section below into a new Kiro spec (design-first) named `orchestrator`. Background: `docs/architecture.md` ("Job state machine") and `docs/research/09-agents-llm.md` and `13-reuse-pipeline.md`.

---

Build the job orchestrator: the Django models, the state machine, the Celery chains and the status endpoint the web client polls.

**Models.**

- `Job`: id, status, created_at, updated_at, `zip` (optional, for the disposal card), `delete_after` (24 hours after the raw video is processed).
- `Artifact`: job, `kind` (one per contract: `detection_result`, `verified_product`, `parts_list`, `safety_report`, `disposal_handoff`, `build_ideas`, `chosen_build`, `step_graph`, `scene_plan`, `model_manifest`), `version`, JSON `payload`, `created_at`. Artifacts are append-only; a rerun writes a new version.

**States.** `uploaded → extracting_frames → detecting → researching → awaiting_product_confirm → tearing_down → safety_review → ideating → awaiting_build_choice → writing_manual → modeling → ready`, plus `blocked` and `failed`. Use django-fsm-2 transitions (MIT); django-fsm 5.x and Viewflow carry AGPL-family licenses.

**Requirements (EARS).**

1. THE orchestrator SHALL run each automatic segment as one Celery chain, and stop at the two human pauses. Segment 1: frames → detect → research. Segment 2: teardown → safety → first ideation round. Segment 3: manual → scene plan → bpy worker.
2. EACH stage task SHALL validate its input artifact against the JSON Schema, run the stage, validate the output, store it as an Artifact, and move the state. A validation failure after the repair retry SHALL move the job to `failed` with the error stored.
3. WHEN the Researcher returns `mismatch`, THE orchestrator SHALL rerun the Detector with the hint, at most twice, then move to `awaiting_product_confirm`.
4. WHEN the SafetyReport is `blocked`, THE orchestrator SHALL move to `blocked` and store the DisposalHandoff.
5. THE status endpoint `GET /api/jobs/{id}` SHALL return the state, the stage list with per-stage status and timestamps, and the latest artifact of each kind. The client polls it every 2 seconds.
6. `POST /api/jobs/{id}/confirm`, `/inventory`, `/ideate`, `/choose` SHALL be the only ways to leave a pause state.
7. `DELETE /api/jobs/{id}` SHALL remove the job, its artifacts, and every S3 object under the job prefix.
8. THE research queue SHALL be separate from the default and modeling queues, so a slow web fetch never blocks the API or Blender.
9. A daily task SHALL delete raw videos older than 24 hours.

**Properties for PBT.**

- No transition leaves a pause state without a user action.
- Artifact versions for one kind are strictly increasing.
- For any sequence of valid transitions, the job ends in `ready`, `blocked` or `failed`, or waits in a pause state.

**Out of scope.** WebSockets. Auth beyond a per-job secret in the URL for v1.
