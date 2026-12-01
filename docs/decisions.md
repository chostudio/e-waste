# Decision log

Written on 2026-12-01 from the files each entry names. It is a record made after the decisions, not the process that produced them: before this page the decisions sat in several documents. Tenets that settle day-to-day trade-offs are in [`.kiro/steering/product.md`](../.kiro/steering/product.md) ("Tenets").

## How to read this log

- One decision per entry, oldest first. A new decision gets the next number; an old entry is never rewritten, only given a new status.
- Status values: **accepted** (in force), **amended by Dn** (still in force, except for what Dn changes), **open** (not decided, or decided and waiting for a named person or fact).
- Each entry gives the context, the decision and its consequences. "Source" names the file that recorded it first. Two entries (D18, D20) have no earlier file: this log is their first record.
- "Built", "specified" and "not built" mean: code that runs in this repository; written down as a rule, schema or spec input only; neither.

## Index

| Id | Date | Decision | Status | Reasoning |
|---|---|---|---|---|
| D1 | 2026-11-09 | Client: a mobile web app first, an Expo app as a stretch goal | accepted; see D18 | [research summary](research/README.md) |
| D2 | 2026-11-09 | 3D manual: a static GLB with one named node per part; the viewer animates the steps | accepted | same |
| D3 | 2026-11-09 | The Modeler writes a typed scene plan; a fixed bpy worker runs it | accepted | same |
| D4 | 2026-11-09 | AR shows the static exploded model | accepted | same |
| D5 | 2026-11-09 | Judges' traffic runs on one EC2 VM with the same images under Podman | amended by D19 | same |
| D6 | 2026-11-09 | Model provider: test Claude on Bedrock with credits first | amended by D15 | same |
| D7 | 2026-11-09 | Progress: the client polls a job-status endpoint | accepted | same |
| D8 | 2026-11-09 | Rename the product before submission | open: no name chosen | same |
| D9 | 2026-11-09 | Ask the hackathon manager about the drive's label in the video; blur it as the fallback | open: no answer recorded | same |
| D10 | 2026-11-09 | FCC data is a link the user opens, for radio devices only | accepted | same |
| D11 | 2026-11-09 | Library and host swaps from research round 2 | accepted | below |
| D12 | 2026-11-20 | One device, end to end, in replay mode | accepted | below |
| D13 | 2026-11-20 | Claude Code builds first; Kiro builds three checked parts | accepted; the Kiro half has not started | below |
| D14 | 2026-11-21 | Modules are rebuilt in Kiro from their specs, with the existing tests as the acceptance check | accepted; not started | below |
| D15 | 2026-11-22 | Amazon Nova 2 Lite for now | accepted; amends D6 | below |
| D16 | 2026-11-20, 2026-11-28 | The demo replays hand-written fixtures and says so | accepted | below |
| D17 | 2026-11-22 | AI-generated tool models and start picture stay, outside the open-source licence | open: the repository's owner has yet to confirm | below |
| D18 | 2026-11-30 | Judges open `web/`; `app/` is an extra | accepted | below |
| D19 | 2026-11-30 | The public host serves the recorded demo drive | accepted; amends D5 | below |
| D20 | 2026-11-30 | One person finishes the build, with coding agents | accepted | below |
| D21 | 2026-12-01 | MIT licence for the code | open: the repository's owner has yet to confirm | below |

## D1–D10: the base, accepted 2026-11-09

The team accepted all ten on 2026-11-09. Options, the recommendation and its reason for each are in [`docs/research/README.md`](research/README.md) ("Decisions for the team"); the research reports beside it hold the evidence. `README.md`, `docs/architecture.md` and `.kiro/steering/tech.md` were written to follow them.

## D11: library and host swaps from research round 2 (2026-11-09)

- **Context.** Round 2 asked what to reuse instead of building, after D1–D10.
- **Decision.** SeaweedFS is the development object store, because MinIO's licence changed. The state machine uses django-fsm-2, because django-fsm 5.x and Viewflow carry AGPL-family licences. The step sheet uses react-modal-sheet, because vaul is unmaintained. The judges' VM is one x86 `t3.large`, because Blender has no arm64 Linux build.
- **Consequences.** The VM estimate for 2026-12-04 to 2027-01-29 fell from about $290 to about $127.
- **Source.** [`docs/research/README.md`](research/README.md), the paragraph "What round 2 changed".

## D12: one device, end to end, in replay mode (2026-11-20)

- **Context.** The gates planned for 10 November were not done on time. The first goal became a repository that runs end to end on the demo drive.
- **Decision.** Build one vertical slice first: the 3.5-inch hard drive through every stage the video shows, on recorded fixtures. A stage that is not built is a stand-in that serves its recorded output for the demo job and fails any other job. Both members agreed; the call of 2026-11-21 confirmed one product for the video and the judges.
- **Consequences.** The demo job reached `ready` on the first day. The submission covers one device. Example data for three more devices exists in `schemas/examples/`; the demo job does not use it.
- **Source.** [`docs/submission/README.md`](submission/README.md) ("Plan from Nov 20", "Call of 21 November"); [`docs/kiro-inputs/SLICE.md`](kiro-inputs/SLICE.md).

## D13: Claude Code builds first; Kiro builds three checked parts (2026-11-20)

- **Context.** Kiro was not installed on the laptop the build ran on, and the hackathon's credit grant takes days. The hackathon's credits FAQ says work done through another harness does not count as using Kiro.
- **Decision.** Claude Code builds the product for now. Kiro builds the three parts that carry the invariants: the Ideator's closed-world validator, the safety gate's rule table and the Manual's order check. Jakhangir decided it on 2026-11-20; on the call of 2026-11-21 both members agreed to get the working version done first.
- **Consequences.** Code that Claude Code wrote earns nothing on the Kiro criterion, and the write-up must name which tool built what. As of 2026-12-01 no spec exists (`.kiro/specs/` is absent), so nothing has been built with Kiro. `.kiro/` holds hand-written steering, hooks, custom agents and an MCP config.
- **Source.** [`docs/submission/README.md`](submission/README.md) ("Who builds with what").

## D14: modules are rebuilt in Kiro from their specs (2026-11-21)

- **Context.** Almost everything that runs was written with Claude Code (D13). Chris proposed on the call of 2026-11-21 to hand the working version to Kiro afterwards.
- **Decision.** Rebuild a module by way A: delete its code on a branch, keep its tests, and let Kiro write the spec and the code until the tests pass. Way B, where Kiro edits the working code, is the fallback and is called "edited in Kiro", never "built in Kiro".
- **Consequences.** The acceptance tests are Claude Code's work and the write-up says so. The orchestrator, the model-call layer, the Blender worker's `worker.py` and the deployment files are not rebuilt. As of 2026-12-01 no rebuild has started.
- **Source.** [`docs/kiro-inputs/REBUILD.md`](kiro-inputs/REBUILD.md).

## D15: Amazon Nova 2 Lite for now (2026-11-22; amends D6)

- **Context.** D6 said to test Claude on Bedrock with one call. On 2026-11-22 that call could not be made from the project's AWS account: Anthropic's use-case form had not been sent for the account, and the account's token quota for the Claude models was 0.
- **Decision.** Use Amazon Nova for now, because it answers on the account. Claude stays the plan for a stage that needs more thinking. Chris made the choice.
- **Consequences.** The backend has a Nova provider (`LLM_PROVIDER=nova`). The first model calls of this project's code ran on 2026-11-28 on Nova 2 Lite: the demo requests of `teardown`, `manual` and `modeler`, for $0.22 in all. All three answers passed the stages' rules, and reading them found wrong facts that the rules do not check. No Claude model has been called, the Detector has not been called, and no job has called a model. Documents that name Claude as the agents' model describe the plan of D6.
- **Source.** [`docs/submission/README.md`](submission/README.md) ("Model access"); [`docs/research/nova-run-2026-11-28/README.md`](research/nova-run-2026-11-28/README.md).

## D16: the demo replays hand-written fixtures and says so (2026-11-20, kept on 2026-11-28)

- **Context.** The slice was built without model access, so every model stage needed an answer to replay.
- **Decision.** A seeded fixture is the hand-written example output, stored under the request it answers and marked `"seeded": true`. It is never presented as a model's answer. On 2026-11-28 the three Nova answers were kept as research material and the demo went on replaying the hand-written examples.
- **Consequences.** The status document of a demo job counts its seeded fixtures. The web client marks a stand-in stage "Recorded example" and says that its output is not a model's answer. The video and the write-up may say that three stages ran on Nova 2 Lite; they may not say that the demo shows a model's answers.
- **Source.** [`docs/kiro-inputs/SLICE.md`](kiro-inputs/SLICE.md) (S2); [`fixtures/README.md`](../fixtures/README.md); [`docs/research/nova-run-2026-11-28/README.md`](research/nova-run-2026-11-28/README.md).

## D17: AI-generated tool models and start picture stay, outside the open-source licence (2026-11-22)

- **Context.** The demo model needed a screwdriver and a spudger, and the start screen a picture. The open models that research had found were not downloaded.
- **Decision.** Keep two tool models and one picture generated with Higgsfield. Each is labelled AI-generated where it appears. They are not covered by the repository's licence: the generator's terms bind whoever reuses them. Jakhangir decided it; Chris, who owns the repository, has yet to confirm.
- **Consequences.** A copy of the baked model in `app/` holds the two tools as well. If the answer becomes no, the two model files go, the demo model is baked again and the worker draws placeholder shapes.
- **Source.** [`assets/ASSETS.md`](../assets/ASSETS.md) ("Generated assets").

## D18: judges open `web/`; `app/` is an extra (2026-11-30)

- **Context.** D1 chose the web app, and the call of 2026-11-21 kept it until submission. An Expo app, `app/`, was merged on 2026-11-30. It is a viewer for the 3D manual of the demo drive.
- **Decision.** The link judges get opens the web client in `web/`. The Expo app stays in the repository as an extra. Jakhangir decided it.
- **Consequences.** Work before the deadline goes to `web/`. `app/` holds copies of the demo model and data, and a backend test fails when a copy drifts.
- **Source.** This entry. What `app/` does: [`app/README.md`](../app/README.md).

## D19: the public host serves the recorded demo drive (2026-11-30; amends D5)

- **Context.** After D5 and D6 the plan was live model calls on the judges' VM, so that a judge could film their own device. Three stages were still stand-ins, so a job that is not the demo fails.
- **Decision.** The public URL serves the recorded demo drive. A run on a visitor's own device is not offered.
- **Consequences.** Nothing a visitor starts on the public host calls a model, so the demo does not depend on a model provider. The sentences in `README.md` and `docs/architecture.md` that promise a live run on the judges' VM describe D5 as first planned. A run on the judge's own device moved to "What's next".
- **Source.** [`docs/submission/README.md`](submission/README.md) ("Description skeleton", the item noted on 2026-11-30); the stand-ins: [`backend/README.md`](../backend/README.md) ("Not built yet").

<!-- JOINER: another branch is building the `safety` stage. If it has merged, change "Three stages were still stand-ins" above to name the two that remain, and leave the date. -->

## D20: one person finishes the build, with coding agents (2026-11-30)

- **Context.** The plan of 2026-11-20 split the work between two members: the backend and the judges' host for one, the web client and the public-repository switch for the other.
- **Decision.** From 2026-11-30 Jakhangir does the remaining build alone, with coding agents.
- **Consequences.** The "Who" columns in `docs/submission/README.md` and `docs/kiro-inputs/REBUILD.md` are out of date for the remaining work. What only the repository's owner can do stays with him: making the repository public and confirming D17 and D21.
- **Source.** This entry.

## D21: MIT licence for the code (2026-12-01)

- **Context.** The rules ask for an open-source licence shown in the repository's About section. The submission checklist names MIT.
- **Decision.** [`LICENSE`](../LICENSE) holds the MIT text. The generated assets of D17 are outside it.
- **Consequences.** The repository's owner has to confirm it and show it in the About section when the repository goes public.
- **Source.** [`docs/submission/README.md`](submission/README.md) ("Checklist", the row for 2 December).

## Open decisions

| What | Waits for |
|---|---|
| The product's name (D8). "e-waste" is a working name; the shortlist is in `docs/research/README.md` | the team |
| Whether the drive's brand label may appear in the video (D9). The video blurs it unless the answer is yes | the hackathon manager's answer, which no file records |
| The generated assets (D17) and the licence (D21) | the repository's owner |
| Which parts are built in Kiro before the deadline (D13, D14). No spec exists as of 2026-12-01 | Jakhangir |
