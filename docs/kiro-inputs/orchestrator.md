# Spec input: orchestrator

**Built on 2026-11-20 with Claude Code, not in Kiro:** the slice's share of this input is `backend/jobs/`, and `backend/README.md` holds the request bodies and the status document as built. The rest of this page is the original input, kept for the requirements still open (`SLICE.md`).

Paste the section below into a new Kiro spec (design-first) named `orchestrator`. Background: `docs/architecture.md` ("Job state machine") and `docs/research/09-agents-llm.md` and `13-reuse-pipeline.md`.

---

Build the job orchestrator: the Django models, the state machine, the Celery chains and the status endpoint the web client polls.

**Models.**

- `Job`: id, status, created_at, updated_at, `zip` (optional, for the disposal card), `delete_after` (24 hours after the raw video is processed), `template_category` (the category template the Teardown uses: the alias match for the confirmed Detector candidate, or the user's pick sent with `/confirm`; `none` when the user picked "none of these"), `replay` (boolean, default false; only `POST /api/jobs/demo` sets it).
- `Artifact`: job, `kind` (one per contract: `detection_result`, `verified_product`, `parts_list`, `safety_report`, `disposal_handoff`, `user_inventory`, `user_identification`, `build_ideas`, `chosen_build`, `step_graph`, `scene_plan`, `model_manifest`), `version`, JSON `payload`, `created_at`. Artifacts are append-only; a rerun writes a new version. `/inventory` writes a new `user_inventory` version (`schemas/user_inventory.schema.json`), `/identify` writes a new `user_identification` version (`schemas/user_identification.schema.json`) and a new `detection_result` version that holds the typed candidate first, and a photo sent to `/photo` writes a new `parts_list` version.

**States.** `uploaded → extracting_frames → detecting → researching → awaiting_product_confirm → tearing_down → safety_review → ideating → awaiting_build_choice → writing_manual → modeling → ready`, plus `blocked` and `failed`. Use django-fsm-2 transitions (MIT); django-fsm 5.x and Viewflow carry AGPL-family licenses.

**Requirements (EARS).**

1. THE orchestrator SHALL run each automatic segment as one Celery chain, and stop at the two human pauses. Segment 1: frames → detect → research. Segment 2: teardown → safety → first ideation round. Segment 3: manual → scene plan → bpy worker.
2. EACH stage task SHALL validate its input artifact against the JSON Schema, run the stage, validate the output, store it as an Artifact, and move the state. A validation failure after the repair retry SHALL move the job to `failed` with the error stored.
3. WHEN the Researcher returns `mismatch`, THE orchestrator SHALL rerun the Detector with the hint, at most twice, then move to `awaiting_product_confirm`. A Researcher run that `/identify` started is the exception: it never reruns the Detector (`.kiro/specs/identify-by-label/`, requirement 3.8).
4. WHEN the SafetyReport is `blocked`, THE orchestrator SHALL move to `blocked` and store the DisposalHandoff.
5. THE status endpoint `GET /api/jobs/{id}` SHALL return the state, the stage list with per-stage status and timestamps, the latest artifact of each kind, and the stored error of a `failed` job. At `awaiting_product_confirm` it SHALL also return the category-template match for each Detector candidate offered, which the orchestrator computes from `DetectionResult.candidates[].category` when the job enters that state (the `teardown` spec input, requirement 9). The client polls it every 2 seconds.
6. `POST /api/jobs/{id}/confirm`, `/inventory`, `/identify`, `/ideate`, `/choose` and `/photo` SHALL be the only ways to leave a pause state. `/confirm` carries the confirmed product and, when its template match was a tie or none, the category the user picked or `none`; the job SHALL NOT enter `tearing_down` without a `template_category`.
7. `DELETE /api/jobs/{id}` SHALL remove the job, its artifacts, and every S3 object under the job prefix.
8. THE research queue SHALL be separate from the default and modeling queues, so a slow web fetch never blocks the API or Blender.
9. A daily task SHALL delete raw videos older than 24 hours.
10. `GET /api/health` SHALL answer 200 whenever Django is up, without writing to the database and without waiting on Celery or Bedrock. Readiness probes and the VM's health check call it.
11. `POST /api/jobs/demo` SHALL create a job from the recorded demo-drive video with `replay` set. Every stage of that job reads its fixtures, and every tool and lookup its recorded result (the `llm-replay` spec input, requirements 11 and 12), whatever `LLM_PROVIDER` says, so it spends no model tokens and makes no outside calls. No other request SHALL set `replay`. The recorded pause inputs (product confirmation, inventory, chat messages, choice) ship with the demo fixtures in `fixtures/demo/inputs.json`, and the status endpoint of a demo job SHALL return them, in order, as `recorded_inputs`. The pause endpoints of a demo job SHALL accept only those inputs, which the client pre-fills and the VM's daily check posts; any other input gets a 400 that says the demo follows a recorded path.
12. WHEN the latest PartsList has a part with `basis: "template"` and the job reaches `awaiting_build_choice`, THE status endpoint SHALL return the template's `confirm_photo` text, and `POST /api/jobs/{id}/photo` SHALL accept one of three answers. The job never waits for any of them.
    - A photo: stored under the job's S3 prefix and added as a `user_photo` source in a new PartsList version. The state does not change.
    - A problem report that names a part, which several `confirm_photo` texts ask for: added as a hazard in a new PartsList version, then segment 2 reruns from the safety gate, whose rules decide the outcome. A swollen or hot cell ends the job in `blocked` (`damaged_lithium`).
    - A different category, as some `confirm_photo` texts ask for: it sets `template_category` and reruns segment 2 from the Teardown.
13. `POST /api/jobs/{id}/inventory` SHALL be accepted at `awaiting_product_confirm` and at `awaiting_build_choice`. It writes the next `user_inventory` version and leaves the state unchanged; at `awaiting_build_choice` the next `/ideate` round reads it. WHEN `/confirm` starts segment 2 and the job has no `user_inventory` artifact yet, THE orchestrator SHALL first write an empty UserInventory (`extras`, `tools` and `constraints` all `[]`) as version 1, so the first ideation round always has its input. Every ideation round reads the latest `user_inventory` version.
14. EACH entry of `recorded_inputs` SHALL be `{"endpoint": "/confirm" | "/inventory" | "/ideate" | "/choose", "body": {...}}`, and every pause endpoint SHALL finish its state transition before it answers, so a client or the VM's daily check can post the next recorded input as soon as the previous call returns.
15. `POST /api/jobs/{id}/zip` SHALL accept an optional five-digit US ZIP at any state and store it in `Job.zip`; WHEN the job is `blocked`, THE orchestrator SHALL regenerate the DisposalHandoff with drop-off options for that ZIP.

**Properties for PBT.**

- No transition leaves a pause state without a user action.
- Artifact versions for one kind are strictly increasing.
- For any sequence of valid transitions, the job ends in `ready`, `blocked` or `failed`, or waits in a pause state.
- No request other than `POST /api/jobs/demo` produces a job with `replay` set.
- No job enters `tearing_down` without a `template_category`, and a job whose template match was a tie or none gets it only from `/confirm`.
- A `/photo` request that carries only a photo never changes the job's state.
- Every job that reaches `ideating` has a `user_inventory` artifact before its first round runs, and an `/inventory` request never changes the job's state.

**Out of scope.** WebSockets. Auth beyond a per-job secret in the URL for v1.
