# Agentic design

This page says what "agentic" means for this project, how agentic the v2 design already is, and the layer of changes that makes it more so. It is an **additive proposal on top of [architecture.md](architecture.md)**: it keeps decisions D1–D10, the three Celery chains, polling, the fixed bpy worker, replay mode and the existing guardrails. Nothing here replaces a rule in `.kiro/steering/`. Where a change needs the team to amend a steering file, this page says so under [What the team has to decide](#what-the-team-has-to-decide).

## What "agentic" means

Sources differ on the exact list, and most are vendor or glossary pages, not standards. The common core: a system is agentic when it **pursues a goal by choosing its own next action, uses tools, observes the result, and adapts**. Four properties come up repeatedly:

| Property | In one line |
|---|---|
| Goal-directed autonomy | Given an objective, it picks subtasks and their order instead of following a script |
| Tool use | It acts beyond the model's own text: search, lookups, code, other software |
| Feedback loop | It checks results against the goal and corrects course |
| State and memory | It carries context across steps, and sometimes across runs |

Agency is a spectrum, and more agents do not make a system agentic. See [GAAS](https://gaas.it.com/what-makes-ai-agentic-key-characteristics), [Redwood](https://www.redwood.com/resource/what-is-agentic-ai/), [Forkast](https://forkast.news/glossary/agentic-ai/), [Emergent Mind](https://www.emergentmind.com/topics/agentic-intelligence) and [memx](https://memx.app/glossary/agentic-ai/).

## Where v2 stands

The v2 design is deliberately conservative: *models report evidence; code decides*. That is a good fit for a safety-sensitive product and a four-week build, and it already has some agentic parts.

| Property | v2 today | Gap |
|---|---|---|
| Tool use | Researcher runs `search`, `fetch_page`, `fetch_image` in a loop with a budget (6 searches, 4 fetches). Teardown calls iFixit. | Detector has no tools. Teardown follows a fixed source priority. |
| Feedback loop | Detector retry on `mismatch` (max 2, with new frames and crops); one repair retry on a validation error; closed-world validator; Manual order check with one rerun. | Only code-checkable properties are verified. Nothing judges whether a Researcher image match, a Manual step or a rendered check frame is *good*. |
| Goal-directed autonomy | A fixed Celery chain per segment picks the next stage. | No component decides to take a different route (ask for a photo, skip research, rerun with a critique). |
| State and memory | Append-only `Artifact` rows per job. | Nothing carries over between jobs. |
| Asking for more input | The confirm pause; the open item "re-identifying at the confirm pause". | No agent can say "I need X". |
| Observability and evals | Token `usage` logged per call; replay tests and property tests. | No traces, no dashboards, no scored evals of agent behaviour. |

So v2 is a **workflow with some agentic stages**. The proposals below move it up the spectrum without giving up the guarantees that make it safe.

## Principle: agents propose, code disposes

Every agentic addition below follows one rule: **an agent may choose among actions that code has already allowed, and code validates the result.** The safety gate, the two user confirmations, the closed world, the schemas and the budgets stay in code and cannot be argued with. This is why the additions fit the existing "code decides" principle instead of fighting it.

## The five additions

### 1. Supervisor: a bounded policy at the decision points

v2 already has the places where something has to *decide*: a Researcher `mismatch`, a validation failure, a failed order check, a low-confidence confirm screen. Today each has one hard-coded response. Add a **Supervisor**: a small model call (Haiku, escalating to Sonnet) that runs only at those points and picks one action from a fixed set that code offers for that state.

| Decision point | Actions the code offers | Default if the Supervisor fails or is off |
|---|---|---|
| Researcher returns `mismatch` or `ambiguous` | `rerun_detector(new_frames)`, `rerun_detector(rotated_crops)`, `request_input(extra_media)`, `request_input(model_number)`, `show_candidates` | The current rule: retry up to 2 times, then `awaiting_product_confirm` |
| Stage output fails a verifier | `rerun_with_critique`, `accept_with_flag`, `fail` | One rerun, then `failed` |
| Memory holds a verified match | `use_memory_and_recheck`, `ignore_memory` | `ignore_memory` |
| A budget is nearly spent | `finish_cheaply` (skip optional critics), `stop` | `stop` |

It is **not** a free-roaming planner. It cannot add states, skip the safety gate, skip a confirmation, or call a tool outside its list. It does not run on every turn, so it adds a handful of small calls per job. It writes the reason for its choice to the trace, which makes the autonomy visible in the dashboards and the Devpost write-up.

The three Celery chains and the state machine stay. The Supervisor is one extra task that a chain consults at a decision point, and its answer is checked against the allowed transitions before the chain acts on it.

### 2. Tool loops that deserve the name

Give each stage a loop with a **budget**, a **goal check** and a **stop reason**, using only tools that run in our code and replay from recorded results (`llm-replay` requirement 12).

| Stage | Today | Add | Budget |
|---|---|---|---|
| Detector | No tools; reads images | `zoom_crop(frame, box)` and `reocr_region(frame, box, rotation)` over frames the media worker already extracted. It may *ask* for a fresh crop instead of retrying blind. | 4 tool calls |
| Researcher | Search, fetch page, fetch image (already a loop) | Add `lookup_memory`; let it choose which candidate to chase first; make the stop reason explicit (`confirmed`, `all_rejected`, `budget`) | 6 searches, 4 fetches (unchanged) |
| Teardown | Fixed source priority 1–5 | Let it try sources in the order that suits the device (for example the manufacturer manual before an iFixit family guide) and record why; keep the code that parses guides and the rejection rules | 8 tool calls |
| Ideator | One call per chat round; validator rejects go to the UI | **One reflection round:** feed the validator's rejection reasons back once so the tier is refilled with valid ideas. Rejected ideas still show in the UI. | 1 extra call per round |
| Manual | One rerun on an order-check failure | Same, plus the critic in the next section | 1 rerun, 1 critic rerun |
| Modeler | Emits one typed ScenePlan; no tool loop | **No change.** D3 stands: no loop and no model-written code. | 0 |

### 3. Verifier loops: deterministic first, then a critic where code cannot judge

v2 already has strong deterministic checks. Keep them as stage 1 of every verification. Add a **critic** (Haiku, a rubric, the output and the evidence, returning `pass` or `fail` plus a one-line critique) only where a property cannot be checked in code:

| Stage | Critic question | Deterministic check it follows |
|---|---|---|
| Researcher | Do the reference images show the same device as the user's frames? (supports the feature scoring) | Source URL was actually fetched; confidence computed in code |
| Teardown | Is anything obviously missing from this parts list for this device? | Every part has a source or `basis`; `access_path` is acyclic |
| Ideator | Is each idea buildable with the stated tools and extras, and is the cost estimate sane? | Closed-world validator |
| Manual | Could a person following only this text get stuck? | DAG and access-order check; required safety steps present |
| Modeler (check frame) | Does the rendered Cycles check frame show what the step says moves? | Every `PartsList.id` is an object; bounding boxes match dimensions |

Rules:

- A critic can **fail** an output and trigger one `rerun_with_critique`; it can never **pass** something a deterministic check rejected, and it can never lower a safety outcome (the same rule the safety gate uses for model findings).
- Critics are **off for the safety gate**. That stage stays rules plus one model pass.
- A critic's verdict is stored on the job as a small `verification` record next to the artifact (verdict, critique, rerun count), not in the artifact's contract, so no schema changes.

### 4. Asking for more input (`needs_input`)

This closes an item already listed as open in [architecture.md](architecture.md#open-questions): *"Re-identifying at the confirm pause … no endpoint that takes a photo or a model number at that pause."*

A stage, or the Supervisor on its behalf, can return:

```json
{
  "status": "needs_input",
  "kind": "extra_media | model_number | question",
  "prompt": "I can't read the last letter of the model number. Can you film the label up close?",
  "why": "WD5000AAKX and WD5000AAKS differ only in the last letter."
}
```

- `extra_media` and `model_number` are answered **at the existing `awaiting_product_confirm` pause**, not at a new state. The confirm screen shows the prompt beside the candidates, and the answer re-enters the Detector (the missing back-edge). The orchestrator gets one new endpoint, `POST /api/jobs/{id}/identify`, that takes a label photo or a typed model number, writes it as a new input, and moves the job from `awaiting_product_confirm` to `detecting`.
- `question` is asked inside the ideation chat, which is already a conversation.
- Limits: at most **one** `extra_media` and **two** `question` requests per job, so a job cannot loop on the user. The user can always ignore the request and confirm a candidate.
- It does not add a third mandatory pause: the job reaches `awaiting_product_confirm` either way.

### 5. Memory across jobs

A shared memory lets a repeat device skip work and lets agents learn from corrections. It has to fit three hard rules: iFixit content is never stored, raw video is deleted within 24 hours, and the consent screen promises privacy.

**What is stored** (a `MemoryEntry` table in the same Postgres; no new service):

| Kind | Key | Holds | Written when |
|---|---|---|---|
| Product | normalized brand + model, FCC ID | The confirmed `VerifiedProduct` in our own wording and its source links | The user confirmed it |
| Parts list | product key | The `PartsList` as already stored: iFixit guide ids and links, our wording | The Teardown passed verification and the job was not `failed` or `blocked` |
| Correction | category + wrong value | What an agent got wrong and what the user chose instead | The user rejected a candidate or picked another one |
| Build outcome | product key + idea id | Which build the user chose | `/choose` |

**What is never stored:** video, frames, label crops, the ZIP code, the user's inventory, or any iFixit text. A `MemoryEntry` holds only data the existing contracts already allow in an artifact.

**How it is used:** agents call `lookup_memory(kind, key)` as a code tool. It returns entries with a `last_verified` date. Rules:

- **Memory is a hint, not a source.** A remembered parts list still gets a fresh source check, and anything older than 90 days is re-verified. Parts from memory are marked so the UI can show them as remembered.
- **Exact-key lookup first** (normalized model string, FCC ID) with `pg_trgm` for near matches. Embeddings (`pgvector`) are a stretch: they need an extra Postgres extension in the VM's container for little gain on a small corpus.
- **Opt-in by the consent screen.** Add one line: confirmed product names and parts lists are remembered to speed up the next person's job. Declining sets `Job.remember = false` and the job reads memory but writes nothing.
- **Replay jobs use recorded lookups.** `lookup_memory` is a tool, so the demo job replays its recorded result, as for every other tool (`llm-replay` requirement 12), and judges' demo runs never depend on live memory.
- **Cost benefit:** a memory hit lets the Researcher check one candidate instead of searching, and lets the Teardown re-verify instead of re-extracting. That offsets part of the agentic overhead.

## Evals

Today the project has contract tests and property tests in replay mode. Add evals that score **agent behaviour**, in three layers:

| Layer | Runs | Cost | What it scores |
|---|---|---|---|
| 1. Replay and property tests | Every commit, in `post-task-checks` | Free | Schemas, invariants, guardrails (no teardown before confirmation, a `block_job` always ends the job), supervisor actions are always in the offered set, memory never stores forbidden fields |
| 2. Golden-set evals | On a prompt, tool or rubric change, and nightly | Cents per run in replay; live only on request | One case per scenario that exists in `schemas/examples/` (the HDD demo, the swollen power bank, the Bluetooth speaker, the PC fan) plus the 10-device test set from `docs/research/04-detection.md` once it runs. Score: correct model in top-1 and top-3, verdict correct, parts recall against the example `parts_list`, closed-world rejection reasons, order-check pass, critic agreement with the expected verdict |
| 3. Sampled live traces | On the judges' VM, a small share of finished jobs | Small | Whether the user confirmed the first candidate, loops per stage, first-try verifier pass rate, cost per job |

Details:

- **Supervisor scenarios** are scripted cases with an expected action: an ambiguous label should produce `request_input(extra_media)`, a known product should produce `use_memory_and_recheck`, a failed order check should produce `rerun_with_critique`.
- **Critics are tested against known-bad outputs.** Seed each stage with a flawed fixture (a Manual that uses a part before it is exposed, a parts list missing the platter) and check the critic fails it. Use a different model from the one being judged, and re-check the rubric by hand whenever it changes.
- **Gate.** A script `scripts/evals/run.py` writes scores to a JSON file; GitHub Actions (and the planned Tekton pipeline) fail the build if a metric drops below the stored baseline. The `replay-on-prompt-change` hook can call it for the stage that changed.
- **Evals are a Kiroween story.** They are the "real catch" the write-up asks for: a requirement, an eval, a counterexample, and a fix.

## Observability on the Red Hat stack

Red Hat does not ship one "AI observability product". It ships open-source parts that fit together, and they match what this project already runs:

| Part | Role | Red Hat connection |
|---|---|---|
| OpenTelemetry | The trace and metric format. Django, Celery, LLM calls and tools emit spans | *Red Hat build of OpenTelemetry* Operator on OpenShift |
| MLflow | Browsable agent traces (reasoning, tool calls, LLM requests) and eval runs. Traces are OpenTelemetry compatible | Integrated into Red Hat OpenShift AI; Red Hat describes it as developer preview, so **verify availability** before relying on it |
| Tempo | Stores distributed traces | *OpenShift Distributed Tracing Platform* |
| Prometheus + Grafana | Metrics and dashboards | Prometheus ships with OpenShift monitoring |

References: [AI agent observability (Red Hat)](https://www.redhat.com/en/blog/ai-agent-observability-building-production-grade-operational-layer), [distributed tracing for agentic workflows](https://developers.redhat.com/articles/2026/04/06/distributed-tracing-agentic-workflows-opentelemetry), [OpenClaw on Red Hat AI](https://www.redhat.com/en/blog/operationalizing-bring-your-own-agent-red-hat-ai-openclaw-edition).

### Sized for this project

The judges' VM is one `t3.large` (2 vCPU, 8 GiB) already carrying seven services and a Blender run that nobody has measured. A full Tempo and Grafana stack does not belong there. So use three tiers, and ship the cheapest one first:

| Tier | What | Where | Cost to build |
|---|---|---|---|
| **0. Built in** | An `AgentRun` table (job, stage, step, model, tokens in/out/cache, cost, latency, tool name, verifier verdict, supervisor action and reason) written by `llm.run` and the tool wrapper, shown in **Django admin** and a read-only `/api/jobs/{id}/trace` view the client can render as a timeline | Everywhere, including the VM | Small: `llm-replay` already requires logging `usage` per call to a table; extend it |
| **1. OpenTelemetry + MLflow** | Instrument with the OpenTelemetry SDK, using the GenAI semantic conventions where they exist; export OTLP to a collector that forwards to **one MLflow container** (traces and eval runs). Off unless `OTEL_EXPORTER_OTLP_ENDPOINT` is set | The OpenShift Sandbox (for the demo video), and the VM if memory allows | Medium |
| **2. Tempo + Prometheus + Grafana** | Cluster-wide traces and the dashboards below | OpenShift only (optional ROSA day, or Sandbox if its quota and operators allow; **untested**) | Optional; skip if time is short |

If MLflow on OpenShift AI is unavailable, run upstream MLflow as a plain container: it is open source and takes OpenTelemetry traces. If it proves too heavy for the VM, tier 0 alone is enough for the judges.

### One trace per job

```
job
├─ chain.segment1
│  ├─ stage.detector         attempt, frames used
│  │  ├─ llm.call            model, tokens, cache, cost, latency
│  │  └─ tool.call           zoom_crop / reocr_region
│  ├─ stage.researcher
│  │  ├─ tool.call × n       search, fetch_page, fetch_image, lookup_memory
│  │  └─ verifier            deterministic result, critic verdict
│  └─ supervisor.decision    point, offered actions, chosen, reason, default_used
├─ pause.awaiting_product_confirm
└─ …
```

Do not put video, frames or crops in spans; use artifact ids and hashes.

### Dashboards

| Dashboard | Metrics |
|---|---|
| Job health | Final status (`ready`, `blocked`, `failed`); time to `ready`; jobs stuck at a pause |
| Agent behaviour | Loop steps per stage; tool calls and errors; supervisor action counts and how often the default was used; `needs_input` rate by kind |
| Quality | First-try verifier pass rate per stage; critic fail rate; user "wrong product" rate; closed-world rejections per round |
| Cost | Tokens and dollars per job, stage and model; cache hit rate; cost of reruns and critics; share of jobs over budget |
| Memory | Hit rate; entries re-verified; Researcher searches saved |

## Cost and risk controls

v2 estimates a job at **$0.45 (cached) to $0.76 (uncached)**, and the judges' VM calls Claude live. The agentic layer adds supervisor calls, critics, reruns and a reflection round. Nobody has measured this, so treat the figures as budgets to test, not as results.

| Control | Rule |
|---|---|
| Agentic level | `AGENTIC_LEVEL` = 0 (current v2 behaviour), 1 (verifiers and `needs_input`), 2 (adds Supervisor, tool-loop extensions and memory). Default 0 until the level's evals pass; the judges' VM can run any level without a deploy |
| Per-job ceiling | `JOB_BUDGET_USD` (proposed **$1.25**, about 1.6× the uncached estimate). On crossing 80%, the Supervisor must choose `finish_cheaply`; at 100% critics and optional loops are skipped and the job proceeds on deterministic checks alone |
| Rerun limits | At most 1 critic rerun and 1 validation rerun per stage per job; the same action with the same inputs twice in a row is refused |
| Cheap critics | Haiku by default; critics see only the output, the rubric and the cited evidence, not whole conversations |
| Prompt caching | Keep one model and effort level per conversation (as v2 requires); cache system prompts and tool definitions |
| Replay | New agent calls are recorded as fixtures like every other stage, so CI and the demo job still cost nothing |
| Failure to default | If the Supervisor, a critic or the memory lookup errors or times out, the stage falls back to the v2 behaviour. The agentic layer can only add steps, never block the baseline |
| Abuse | The judges' VM is public; keep a per-IP job rate limit so a loop of retries cannot be used to burn the model budget |

## Delivery plan

The plan is a 26-day sprint with a feature freeze on **27 November** (see `docs/research/README.md`). The agentic layer must not threaten the baseline, so build in this order and stop at any line:

| Priority | Item | Why this order | Target |
|---|---|---|---|
| 1 | Tier-0 observability (`AgentRun` table, admin view) | Needed to measure everything else; almost free | With `llm-replay` (week 2) |
| 2 | Eval harness, layer 1 and the golden set | Lets every later change be judged | With the first stage specs |
| 3 | `needs_input` and `/identify` | Closes a known open item; small; high demo value | With `orchestrator` |
| 4 | Deterministic verifier checks wired to reruns | Mostly exists; connect them to `rerun_with_critique` | With each stage spec |
| 5 | Critics for Researcher and Manual, then others | Most value per call | After the baseline runs end to end |
| 6 | Supervisor at the Researcher decision point only | Highest-visibility autonomy, lowest risk | Before 27 November if the baseline is green |
| 7 | Memory (`MemoryEntry`, `lookup_memory`, consent line) | Needs the consent copy and privacy review | Before 27 November if time allows; otherwise post-freeze, off |
| 8 | OpenTelemetry + MLflow on the Sandbox | For the video and write-up | Submission week |
| 9 | Tempo + Grafana | Nice to have | Only with spare time |

## What the team has to decide

These touch binding files, so they are proposals, not edits:

1. **Add the Supervisor to `docs/kiro-inputs/orchestrator.md`** (a new requirement: it may choose among code-offered actions only), and the `POST /api/jobs/{id}/identify` back-edge in the same file. This also resolves the "Re-identifying at the confirm pause" open item.
2. **Amend the consent screen** for memory (one sentence, opt-out), and add `Job.remember`. Check the wording against `docs/research/10-safety-impact.md` and the iFixit terms (memory stores ids and links only).
3. **Add a requirement to `docs/kiro-inputs/llm-replay.md`:** `llm.run` and the tool wrapper write `AgentRun` rows, and record and replay `lookup_memory`, `zoom_crop` and `reocr_region`.
4. **Add critic and supervisor entries to `.kiro/steering/tech.md`** (model choice: Haiku, escalating to Sonnet; `AGENTIC_LEVEL`; `JOB_BUDGET_USD`) once agreed. Do not change `tool_choice` handling: Opus 5.5 rejects a forced tool choice, so keep it on auto.
5. **Confirm the per-job ceiling** after the week-1 credit check (D6). If the credits do not cover Claude, the ceiling is real cash.
6. **Decide where MLflow runs.** Measure the VM's memory with Blender running first (the existing open question). If it does not fit, serve tier 0 only to judges and run MLflow on the Sandbox for the video.

## What this does not change

- The two human confirmations, the safety gate's outcomes and `DisposalHandoff`.
- D3: the Modeler emits a typed ScenePlan; the cloud has no model-written Python and no Blender MCP.
- D7: the client polls; no WebSockets.
- The closed-world Ideator rule and the grounded-facts rule.
- iFixit content staying transient, and raw video deleted within 24 hours.
