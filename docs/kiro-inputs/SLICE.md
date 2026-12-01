# Slice scope: what to build in Kiro before the 27 November freeze

The spec inputs in this folder describe the whole product. The team agreed on 2026-11-20 to build one vertical slice first: the 3.5-inch hard drive, end to end, in replay mode (`docs/submission/README.md`, "Plan from Nov 20"). This page says, for each spec, which requirements to build now and which to leave, so Kiro credits and the eight days go to what the video shows.

## How to use it

1. Create the spec and paste its input, as `README.md` in this folder describes.
2. As the next message, paste that spec's **scope line** from the table below, then the rule that follows.

   > Build only the requirements listed as "now". Move every other requirement to a final section of `requirements.md` headed `## Deferred (after the slice)`, as plain bullets that keep their original numbers in the text. Do not give them `### Requirement` headings, acceptance criteria, design detail or tasks.

   The plain bullets matter: the `spec-traceability` hook reports every numbered criterion under a `### Requirement` heading that no task covers.
3. Build in the order under "Build order". Each step ends with the demo job still reaching `ready`.
4. Until the 4,000 hackathon credits arrive, an account has 50. Build one spec at a time, look at Settings, "Account & plan", after Kiro has written the spec, and stop executing tasks before the count reaches zero: a spec half built on the last credit leaves the demo job broken.

## Two additions that exist only for the slice

Paste S1 with the `orchestrator` input and S2 with the `llm-replay` input. Both keep the chain running while stages are missing and while the team has no model access.

**S1, stand-in stages (orchestrator).** WHERE a stage has no implementation yet, its task SHALL be a stand-in: for a demo job it stores the stage's recorded output as the Artifact, and for any other job it moves the job to `failed` with the error "stage <name> is not built yet". One setting, `STAGE_STANDINS`, lists the stand-in stages; removing a name switches that stage to its real code. The recorded outputs are the files of `schemas/examples/hdd_demo/` (one per Artifact kind) and the baked model in `fixtures/demo/model/`. The media stand-in reads `fixtures/demo/media/`, which does not exist until the demo video is filmed; until then it stores nothing, and the Detector stand-in does not need it.

**S2, seeded fixtures (llm-replay).** A management command, `seed_fixture <stage>`, SHALL compute the stage's canonical request for the demo job's inputs and store the matching file of `schemas/examples/hdd_demo/` as the response, marked `"seeded": true`. A seeded fixture is hand-written, not a model answer. WHEN a live call is recorded for the same key, the recorded fixture replaces it and the mark goes. The status endpoint of a demo job SHALL say how many of its fixtures are seeded, so the write-up and the video never present a seeded answer as a model's.

## Build order

| Step | What | Done when |
|---|---|---|
| 1 | `orchestrator` with every stage a stand-in, and the category-template matcher (`teardown` requirement 9) that the confirm pause needs. **Done on 2026-11-20 with Claude Code**: `backend/README.md` | `POST /api/jobs/demo`, then the recorded `/inventory`, `/confirm` and `/choose`, ends in `ready` with ten Artifact kinds stored (every kind except `disposal_handoff`, which only a blocked job writes) |
| 2 | The parts that need no model: the `safety-gate` rule table, the `ideator` validator, the `manual` order check (requirement 7) and the `bpy-worker` (**done on 2026-11-20 with Claude Code**: `blender/README.md`) | Each replaces its stand-in or checks the stand-in's output, and its property tests pass |
| 3 | `llm-replay`, then the model stages on seeded fixtures: `detector`, `teardown`, `manual`, `modeler`. **Done on 2026-11-20 with Claude Code** (`backend/agents/`); the `manual` order check is still Kiro's | Each stage's `run.py` replays its fixture and validates the output twice (model, then JSON Schema) |
| 4 | Second pass, before the judges' URL goes live. **Built on 2026-11-20 with Claude Code:** `media`, upload, job deletion, the sweep of old videos, and the client's consent, capture and upload screens. The Blender runner in the backend followed on 2026-11-22. Open: a run of the whole stack in containers | Rows marked "second pass" below |

Step 2 comes before step 3 on purpose. Those parts carry the invariants in `.kiro/steering/contracts.md`, cost no model tokens, and are what the video's safety and closed-world beats rest on.

## Scope by spec

| Spec | Now | Second pass | Deferred |
|---|---|---|---|
| `llm-replay` | 1, 2, 4, 5, 6, 8, 9, 11, and 12 for the iFixit client only; S2 | — | 3, 7, 10; in 12, the `search`, `fetch_page`, `fetch_image`, `reverse_image`, FCC and UPC records |
| `orchestrator` | Models, all states, 1, 2, 4, 5, 6 (`/confirm`, `/inventory`, `/choose`), 10, 11, 13, 14; S1 | 7, 9 | 3, 8, 12, 15; in 6, `/ideate` and `/photo` |
| `media` | 9 | 1–7, 10 | 8 |
| `detector` | 1, 2, 3, 4, 5, 7, 8 | — | 6; the 10-device evaluation |
| `researcher` | stand-in only; no spec yet | — | all |
| `teardown` | 1, 3, 4, 5, 7, 9; in 6, the `basis` values; source priorities 1, 2 and 5 | — | 2, 10, 11; in 6, the photo request; source priorities 3 and 4 |
| `safety-gate` | 1, 4, 5, 6, 7 | — | 2, 3 |
| `ideator` | 2, for the four reasons code can decide (`unknown_part`, `forbidden_part`, `too_many_extras`, `missing_tool`) | — | 1, 4, 5; in 2, `weapon_or_high_voltage` and `powered_by_salvaged_cell`, which need the model round. 6 is built: `/choose` in the orchestrator |
| `manual` | 1–6 with Claude Code (the model stage); 7 in Kiro: `manual.md` ends with the second message to paste | — | — |
| `modeler` | 1, 2, 3, 5 | — | 4 |
| `bpy-worker` | 1–6, 8, 9; runners `none` and `podman` | — | 7; runner `openshift-job` |
| `web-client` | 3, 4 (without the template pick), 5 (without the `confirm_photo` answers), 6–11, 14, 15 | 1, 2, 12, 13 | the template pick in 4; the `confirm_photo` answers in 5 |
| `infra` | 1, 2, 3, 8 | 6, 7, 9, 10 | 4, 5 |

Requirement 8 of `teardown` and requirement 3 of `ideator` are rules for the screen; `web-client` covers them in its requirements 11 and 5.

Second-pass rows are not optional. The consent screen promises that the raw video is deleted after 24 hours and that a job can be deleted, so `orchestrator` 7 and 9 and `web-client` 1 and 13 must exist before anyone uploads a real video.

## Notes for single specs

- **`orchestrator`.** Built, in `backend/jobs/`. Three things differ from what the spec input and the full demo describe:
  - `llm-replay` moved to step 3: a stand-in calls no model, so step 1 does not need it.
  - The recorded inputs in `fixtures/demo/inputs.json` are `/inventory`, `/confirm`, `/choose`, in that order. The slice has no `/ideate`, so the one ideation round must already see the inventory. The full demo's order (confirm, inventory, chat, choice) returns with `/ideate`.
  - The Ideator stand-in stores `schemas/examples/hdd_demo/build_ideas.json` unchanged, and that file says `round: 2`, because the example chain records the full demo's second round. So the slice's only round is numbered 2, and `ChosenBuild.chosen_in_round` is 2. `fixtures/demo/ideator_round1_proposals.json` says `round: 1`; settle the number when the validator replaces the stand-in.
- **`safety-gate`.** `safety-gate.md` ends with the second message to paste. A template hazard may now carry its own `required_step` sentence (`schemas/category_template.schema.json`), and with it a plain rule table reproduces all four example reports exactly, which keeps the demo chain's later stages on the same inputs. With the model pass deferred, every finding has `origin: "rule"`, which is what `schemas/examples/hdd_demo/safety_report.json` holds. Test devices for the slice: the HDD, and the swollen power bank from `schemas/examples/swollen_power_bank/` (expected `block_job` and a DisposalHandoff). The video's blocked-device shot is that second test.
- **`ideator`.** The model round stays a stand-in, and the validator is real. The stand-in's proposals are in `fixtures/demo/ideator_round1_proposals.json`: five raw ideas with the BuildIdea fields, before any check. A raw proposal is looser than a `BuildIdea`: it may carry more than three extras, which the schema forbids, because catching that is the validator's job. The validator SHALL turn the five into the `BuildIdeas` of `schemas/examples/hdd_demo/build_ideas.json`: the same three ideas, and the same two rejections with the same reasons (`unknown_part`, `too_many_extras`). The `detail` wording is the validator's own. This is the first spec to build in Kiro: `ideator.md` ends with the second message to paste, which names the two files to write, the fixture and the checks that say it is done. The round stays 2, the number in the proposals file, so the ChosenBuild and everything after it stay equal to the examples.
- **`bpy-worker`.** Built on 2026-11-20 with Claude Code: `blender/README.md`. It covers requirements 1 to 9, the thumbnail included. `fixtures/demo/model/` is its bake of `schemas/examples/hdd_demo/scene_plan.json`; the file names changed from `hdd_clock*` to `model.glb`, `model_exploded.glb`, `model_exploded.usdz` and `thumbnail.png`, so read them from the manifest's `*_key` values. The built bounding boxes, explode vectors, steps and camera presets equal the hand-written `schemas/examples/hdd_demo/model_manifest.json`. The screwdriver and spudger were placeholder shapes until 2026-11-22; since then `assets/` holds an AI-generated model of each (`assets/ASSETS.md`), and the demo scene has 29 parts: the drive gained side walls, lid screws and a label. Since 2026-11-22 the backend has the stage that starts the worker (`backend/agents/bpy_worker/`, runners `local` and `podman`) and stores its files in S3; the demo job still serves these baked files. The `podman` runner has never run against Podman.
- **`modeler`.** The example plan draws the drive's base as a flat plate, so the assembled drive reads as two plates with the internals between them. Add four thin wall parts as static context parts (requirement 1 allows them) so it reads as a closed drive.
- **`web-client`.** Until the API exists, load `fixtures/demo/model/manifest.json` and the files beside it. They match `schemas/model_manifest.schema.json` and the 16 steps of the example StepGraph, including what the first spike never showed: a `none` step, a `rotate` step, both `tool_anim` values, and a part with a `parent`. No demo step uses `fade_in` or `fade_out`, so those two clip types can wait.

## What the slice leaves out, to say plainly in the write-up

- The Researcher, later ideation rounds, the model's safety pass and the backup devices are not built.
- A fixture marked `seeded` is hand-written. Only fixtures recorded from live calls count as model output.
- A judge's own device runs only when the second pass is done and live model access works (`docs/submission/README.md`, "Model access").
