# e-waste

> **Your own dead device, taken apart safely and rebuilt into something new, using only the parts that came out of it.**

Film an old gadget on your phone. A pipeline of model agents works out what it is and what is inside it, checks which parts are safe to reuse, and suggests builds made only from those parts and the extras you say you have or will get. Then it gives you an interactive 3D manual: first the teardown, then the new build.

Built for **Kiroween 2026**, in the **Resurrection** category (dead technology brought back to life). Submissions close **4 December 2026, 2:00 PM PT**. Judges must be able to use the app free of charge until **29 January 2027**.

"e-waste" is a working name. The team accepted decision D8 (rename before submission), but the new name is not chosen yet; the shortlist is in [docs/research/README.md](docs/research/README.md).

## What sets it apart

Apps that identify a gadget from a photo already exist (iFixit FixBot, Google Lens), and so do LEGO-style 3D build manuals. This project's design priorities are:

1. **Closed-world ideas.** Every build uses only parts from this device's parts list or the user's declared inventory. A validator rejects everything else, and the app shows each rejected idea with its reason.
2. **Grounded facts.** Every part, fastener and hazard points at a source (an iFixit guide, a manufacturer page, or one of our category templates), or it is marked as an inference.
3. **Safety is a gate.** A hazardous device ends with a disposal hand-off card, not a manual.
4. **Your own device, in 3D.** The viewer animates each step on a model of the device you filmed.

## How it works

1. **Film it.** After a consent screen, the user records 10–30 seconds of the device in the phone's browser: front, back, and the label if there is one. Or they tap **Try the recorded demo** and skip filming.
2. **Identify it.** Code picks the sharpest frames and label crops, runs an OCR pass, and looks up any FCC ID or UPC/EAN code it reads. The **Detector** proposes what the product is. The **Researcher** checks that guess against real product pages and images, using search and page-fetch tools that run in our own code. A device with no label is a normal case, not an error.
3. **Confirm it.** The user confirms the product, or picks the right one from a short list. When none of our category templates clearly fits, the user also picks the category, or "none of these", on the same screen.
4. **Break it down.** The **Teardown** agent writes a structured parts list from iFixit guides (linked by id, never copied), manufacturer pages and per-category templates. For radio devices it adds an FCC ID link for the user to open.
5. **Check it.** The **safety gate** runs a fixed hazard rule table, then one model pass. It can add a warning, put a part off limits, or stop the whole job with a disposal hand-off card.
6. **Dream it up.** The **Ideator** suggests builds in three tiers: *parts only*, *+ up to three cheap extras*, *+ a tool you don't have yet*. The user goes back and forth with it until they pick a direction.
7. **Build it.** The **Manual** agent writes a step graph for the teardown and the new build, and code checks that the steps open the device in a possible order. The **Modeler** turns the steps into a typed scene plan. A fixed Blender worker builds the parts from that plan and exports a static 3D model with one named piece per part, an exploded copy for AR, and a manifest.
8. **Follow along.** The viewer animates each step in the browser. You can orbit, pinch-zoom, tap a step to play it, and read its instructions. Parts from earlier steps fade out, the moving part is outlined, and a slider explodes the model. **View in AR** puts the exploded model on your desk (AR Quick Look on iPhone, Scene Viewer on Android).

## Stack

Decisions D1–D10 in [docs/research/README.md](docs/research/README.md) set this stack. [.kiro/steering/tech.md](.kiro/steering/tech.md) holds the binding version of this table and the rules behind it; the table below adds a few details.

| Layer | Choice |
|---|---|
| Client | Mobile web app: React + TypeScript, Vite, `@react-three/fiber` + drei. Video is recorded in the browser. Judges open this client (`web/`). An Expo (React Native) app in `app/` shows the 3D manual of the demo drive and is an extra (D18 in [docs/decisions.md](docs/decisions.md)). |
| Backend | Django + Django REST Framework on WSGI (gunicorn). The client polls a job-status endpoint; there are no WebSockets in v1. |
| Pipeline | Celery with a Redis broker: one chain per automatic segment, stopping at each human decision. Web research runs on its own queue. |
| Agents | Claude through the Anthropic Python SDK, on Amazon Bedrock or the first-party Anthropic API (`LLM_PROVIDER`). Structured output through Pydantic models generated from `schemas/`. Development, tests and CI run in replay mode (`LLM_PROVIDER=replay`). That is the plan of D6. What ran: the backend also has an Amazon Nova provider (`LLM_PROVIDER=nova`, D15), and the only live calls so far, three stages on 28 November, went to Amazon Nova 2 Lite on Bedrock. No Claude model has been called. The public host is to serve the recorded demo-drive job, which always replays, at no model cost (D19); no public host runs yet. |
| Contracts | JSON Schema files in `schemas/`, one per stage artifact; the invariants in `.kiro/steering/contracts.md` run as property-based tests. |
| 3D | A fixed bpy worker on Blender 5.2 LTS, headless and CPU-only. It runs a scene plan with fixed code, never model-written Python, and exports a static GLB for the viewer, an exploded GLB and an exploded USDZ for AR, a thumbnail rendered with Cycles on CPU, and `manifest.json`. |
| Data | Postgres for jobs and artifacts; S3 for video, frames and models, through presigned URLs. SeaweedFS stands in for S3 in local development. |
| Containers | Podman with Red Hat UBI 9 base images, running as an arbitrary non-root UID. |
| Hosting | OpenShift (Developer Sandbox) for building and recording the video; one EC2 VM running images built from the same Containerfiles under Podman for judges until 29 January 2027. The first plan was live model calls there; since 30 November the plan is that the public host serves the recorded demo drive only (D19). Neither runs yet. |
| Built with | Claude Code built the backend, the Blender worker and the web client. Kiro: no spec exists as of 1 December 2026 (`.kiro/specs/` is absent). `.kiro/` holds nine hand-written steering files, six hooks, two custom agents and an MCP config, and `docs/kiro-inputs/` holds 13 hand-written spec inputs (one per agent stage, plus media, LLM replay, orchestrator, bpy worker, web client and infra). |

## Architecture

```mermaid
flowchart TD
    subgraph Client["Mobile web app (React · Vite · r3f · drei)"]
        CAP["Record video in the browser<br/>consent screen first"]
        CHAT["Confirm product · ideation chat"]
        VIEW["3D manual viewer<br/>runtime step animation · ghosting · exploded view"]
        AR["View in AR: static exploded model<br/>Quick Look / Scene Viewer"]
        DISP["Disposal hand-off card"]
    end

    subgraph API["Backend (Django + DRF on WSGI)"]
        INGEST["Presigned upload"]
        JOB["Job state machine<br/>status endpoint for polling"]
    end

    subgraph Workers["Celery workers (one chain per automatic segment)"]
        MED["Media: ffmpeg<br/>sharpest frames · label crops"]
        OCR["OCR pass · FCC ID and UPC lookups"]
        A1["1 · Detector<br/>frames + OCR → candidates"]
        A2["2 · Researcher<br/>search · guarded fetch · base64 images"]
        A3["3 · Teardown<br/>sourced parts list"]
        SAFE{{"Safety gate<br/>rule table + one model pass"}}
        A4["4 · Ideator<br/>closed-world validator"]
        A5["5 · Manual<br/>StepGraph + access-order check"]
        A6["6 · Modeler<br/>typed ScenePlan"]
    end

    BL["bpy worker job<br/>Blender 5.2 LTS · headless · CPU<br/>static GLB · exploded GLB and USDZ · manifest.json"]

    subgraph Ext["External sources"]
        WEB[("Web search API")]
        IFX[("iFixit API<br/>raw responses cached 24 h at most")]
        TPL[("Category templates")]
        ASSETS[("Asset cache<br/>Poly Haven CC0 · Sketchfab CC BY")]
    end

    subgraph Store["Storage"]
        DB[("Postgres<br/>jobs · artifacts")]
        S3[("Object store<br/>video · frames · GLB · USDZ")]
    end

    CAP --> INGEST --> S3
    INGEST --> JOB
    JOB --> MED --> OCR --> A1
    A1 -- "candidates" --> A2
    A2 -. "mismatch, max 2 retries" .-> A1
    A2 -- "verified product" --> CHAT
    CHAT -- "user confirms" --> A3
    A3 --> SAFE
    SAFE -- "block_job" --> DISP
    SAFE -- "proceed (block_part continues)" --> A4
    A4 <-- "back and forth" --> CHAT
    CHAT -- "chosen build" --> A5
    A5 --> A6 --> BL --> S3
    S3 --> VIEW
    S3 --> AR

    A2 --- WEB
    A3 --- IFX
    A3 --- TPL
    A6 --- ASSETS

    JOB <--> DB
    Client -. "polls job status" .-> JOB
```

The pipeline stops and waits for the user at two points: **confirming the product** and **choosing the build**. Everything between those points runs on its own, and the client polls for progress. A `block_part` finding leaves that part in place and the job continues; only `block_job` ends it with the disposal card.

## Hosting and deployment

Podman is the local container workflow. Our own images (`deploy/containers/`: the app, the web client served by Caddy, and the Blender worker) are built on Red Hat UBI 9 and run as an arbitrary non-root UID, so the same images run in both places below. GitHub Actions builds the three images with Buildah (`.github/workflows/images.yml`); its run on `main` on 1 December built all three. It pushes none of them: the workflow can push to Quay.io, but no registry is configured. OpenShift Local is optional for development.

- **OpenShift, for building and the video.** The free Developer Sandbox is planned to run the web client, the API, the Celery workers, Postgres, Redis and the Blender job (`deploy/openshift/`: a Kustomize base, a `sandbox` overlay, and Job templates for Blender and for migrations). Nothing has run there yet: whether its CPU quota and Jobs fit these workloads is a week-1 test. One Tekton pipeline (git-clone, buildah, then `oc apply -k`) is planned there too. One optional day on ROSA (the `rosa` overlay), about $27, can add B-roll for the video, after the credit check below. The Sandbox expires after 30 days, and the app must stay up for 57 (4 December to 29 January), so it does not serve judges.
- **One EC2 VM, for judges.** Until 29 January 2027 a single x86-64 instance on AlmaLinux 9 is to serve the app. It is x86 because Blender has no arm64 Linux build. The first plan was that it calls Claude live on the D6 provider, so a judge can film their own device. Since 30 November the plan is that the public host serves the recorded demo drive only, because the stages that a visitor's own device needs are not all built (D19 in [docs/decisions.md](docs/decisions.md)). The recorded demo-drive job (**Try the recorded demo**, `POST /api/jobs/demo`) replays its fixtures and spends no model tokens. Phase 1 of `deploy/vm/` is written for that: Postgres, Redis, the API, four Celery workers and Caddy for TLS run as Podman Quadlet units, the app and web images are built on the instance, the secrets are generated there, and every app unit runs with `LLM_PROVIDER=replay`. It takes no bucket, model, registry or instance role from AWS. An hourly check on the instance drives the demo job against the public URL; in phase 1 a failed check is logged there and mails nobody. The instance starts as a `t3.xlarge`, about $4.27 a day, and can move to a `t3.large`, about $2.22 a day, once its memory use is measured (cost breakdown in [docs/deployment.md](docs/deployment.md)). Phase 2, a job from a judge's own video, is written down and not installed. **No instance runs yet:** none of the files in `deploy/vm/` or `scripts/vm-up.sh` has run on a host, and the host name is not chosen. See [deploy/vm/README.md](deploy/vm/README.md).

Run the two kinds of agent work differently:

- **Web research:** Claude on Bedrock has no server-side web search, web fetch or image URLs, so the Researcher's `search`, `fetch_page` and `fetch_image` tools run in our code on their own Celery queue. They block private-network and metadata-service addresses (SSRF guard), send images to the model as base64, and store the source URL with each result.
- **3D modeling:** the Modeler only writes a typed scene plan. The bpy worker runs it with fixed code (`blender -b`) in a short-lived job with a time limit, and the job's files go to the object store. The MCP add-on for Blender stays a local tool inside Kiro (`.kiro/settings/mcp.json`, disabled by default): it refuses commands under `blender -b`, and its socket has no authentication.

Costs and keys:

- AWS promotional credits exclude AWS Marketplace charges unless AWS authorizes them, and Claude on Bedrock is billed through Marketplace. One Haiku call in week 1, checked in Billing → Credits, decides whether Claude runs on credits or is paid in cash (on Bedrock or the first-party API). A full job costs about $0.45 cached to $0.76 uncached, and replay mode keeps development spend near zero. The ROSA service fee is billed through Marketplace too, so the optional ROSA day waits for the same credit check.
- iFixit content is never stored: artifacts and fixtures keep guide ids, links and our own wording, and raw responses live in Redis for 24 hours at most. Every request sends an API key, because anonymous access ends on 1 January 2027.

Stages, contracts, the job state machine and the 3D pipeline: [docs/architecture.md](docs/architecture.md). Environments, Red Hat tooling and model costs: [docs/deployment.md](docs/deployment.md). Both apply decisions D1–D10; where a page and a schema in `schemas/` disagree, the schema wins, except for the schema descriptions that docs/architecture.md lists under "Still open" ("Schema descriptions that lag the steering"), where the steering files hold until the schema owners update them.

## Demo project: hard drive → wall clock

The demo is a dead 3.5-inch hard drive turned into a wall clock. The platter becomes the clock face, and the neodymium magnets are a bonus. It suits a demo because:

- The label carries a model number, so the Detector has an easy, convincing win. The video may show no third-party trademarks, so the brand logo is blurred in the edit unless the hackathon manager allows it (D9).
- iFixit has HDD teardown guides, so the Teardown agent has real sources to link.
- The geometry is simple (a box, a disc, an arm). The bpy spike built nine parametric parts from one dimension table (`templates/dimensions/hdd_35.json`) in seconds.
- It takes 10 teardown steps for a full salvage (5 on the platter's own path) and 6 build steps, short enough to show in full. The only extras are a quartz clock movement kit (its hands come with it), two fender washers to centre its shaft, and an AA battery for the movement.
- The drive itself has no battery and no mains power. The hazards are magnets that pinch, sharp edges, loose magnets from the parts-only ideas (keep them away from children and medical implants), and the old data, which stays on the platter: a dead drive cannot be wiped, so the manual warns about it.
- It fits Resurrection: a dead drive, brought back as something new.

The video and the app's demo-drive job both run on replay fixtures written in our own words and a pre-baked model, so they keep working if the model API or the network fails. The full walkthrough is in **[docs/demo-project.md](docs/demo-project.md)**; the video shot list is in [.kiro/steering/demo-script.md](.kiro/steering/demo-script.md).

## Status

As of 1 December 2026. The feature freeze was planned for 27 November; the safety stage, the fit check and two ScenePlan fields came after it, on 1 December.

- **What runs.** The recorded demo job goes from the start screen to the 3D manual: start it, confirm the product, choose the wall clock, and step through 10 teardown steps and 6 build steps on the drive's model. It runs in replay mode with no model access, no storage and no Blender. Code: `backend/` (Django API and Celery pipeline), `blender/` (the worker that turns a ScenePlan into GLB and USDZ files), `web/` (the phone client).
- **The demo's answers are hand-written.** Every agent answer in the demo is a seeded fixture: a hand-written example stored under the request it answers. The status document of a job counts them (`fixtures: {replayed, seeded}`), and no text or screen calls them a model's answers.
- **One live model run is on record.** On 28 November the demo requests of three stages (`teardown`, `manual`, `modeler`) were sent to Amazon Nova 2 Lite on Bedrock, and the answer kept for each stage passed its rules: the Teardown's on a repair retry, the Modeler's only after a fix in our code. They are kept in `docs/research/nova-run-2026-11-28/`, with what the run showed, and the demo does not replay them. The Detector has not been called (no video is filmed), no job has called a model, and no Claude model has been called.
- **Real code and stand-ins.** Of the nine pipeline stages, seven are code that runs: `media`, `detector`, `teardown`, `safety`, `manual`, `modeler` and `bpy_worker`. `safety` joined them on 1 December: it runs the hazard rule table in code, and its model pass is not built. Two are stand-ins that serve a recorded output for the demo job and fail any other job: `researcher` and `ideator`. So a job from a visitor's own video still cannot finish.
- **Who built it.** Claude Code built the backend, the Blender worker and the web client, and none of that counts as Kiro use; no file records which tool built the Expo app in `app/` (`docs/submission/README.md`, "Who builds with what"). Next in Kiro: the Ideator's validator, the safety rule table (the one that runs since 1 December was built outside Kiro) and the manual's order check, then the modules listed in `docs/kiro-inputs/REBUILD.md`, built again from their specs.
- **The 3D contract.** On 1 December the ScenePlan gained `corner_radius` and `pieces` (`schemas/scene_plan.schema.json`): rounded corners, and a part drawn as several simple shapes. The worker builds them, and the Modeler's rules and prompt (version 3) know them. `blender/fit.py` measures a scene plan's fit in millimetres, and a test holds the three example plans to 0.5 mm of overhang and 0.1 mm of clash. `scripts/rebake-demo.sh` runs that check, bakes the demo model again and refreshes its copies.
- **The demo model.** 29 parts, baked with Blender 5.3.0 on 2026-12-01 from a scene plan that uses both new fields (`schemas/examples/hdd_demo/scene_plan.json`). The two tools are AI-generated models, which the manual says where they appear, and `assets/ASSETS.md` says what that means for the licence. Since 2026-12-02 the start screen is a drawn sheet for any device and carries no generated picture.
- **No public host.** Nothing serves the app on the internet. The files for a demo-only judges' host are in `deploy/vm/` and `scripts/vm-up.sh`; none of them has run on a host.
- **Never run yet:** a job on a live model, end to end (on 28 November three stages were called one at a time, outside any job); the stack in containers (Postgres, Redis, S3), although the three images build in CI (run 46762041425 on `main`, 1 December) and go to no registry; the Blender worker started by a job through Podman; the client on a phone, its AR links, and an upload from a browser to real storage.
- **Checks on this branch:** 977 backend tests and 248 web tests on 2026-12-01, 40 rule tests and 14 fit tests of the worker (its 23 bake tests need Blender's Python module and were last run on 2026-11-22), 49 hook tests, ruff, pyright, the schema check.
- **Before the code:** fifteen research reports in `docs/research/` with decisions D1–D10; the contracts in `schemas/` with worked examples for four devices; steering, hooks and custom agents in `.kiro/`; hand-written spec inputs in `docs/kiro-inputs/`; container and VM files in `deploy/`. D8 says to rename before submission; the new name is not chosen yet.
- **Before submission:** make the repository public with an OSI license shown in the About section and `/.kiro` committed at the root.
- **Decided on 30 November:** judges open `web/` and the Expo app in `app/` is an extra (D18); the public host is to serve only the recorded demo drive (D19); one person finishes the build with coding agents (D20). All three are in [docs/decisions.md](docs/decisions.md).

## How the project is run

These pages follow the forms Amazon teams use. Each was written after the build it describes and carries its date.

- [docs/press-release.md](docs/press-release.md): the PR/FAQ. What the product is, for whom, and what runs today.
- [.kiro/steering/product.md](.kiro/steering/product.md), "Tenets": seven ordered rules that settle a trade-off.
- [docs/decisions.md](docs/decisions.md): the decision log, D1 to D21, with status, date and consequences.
- [.kiro/steering/safety-policy.md](.kiro/steering/safety-policy.md): the hazard rule table of the safety gate.
- [docs/research/nova-run-2026-11-28/README.md](docs/research/nova-run-2026-11-28/README.md): the first live model run, and what went wrong in it.
- [docs/agent-work/README.md](docs/agent-work/README.md): which coding agents did the work, how it was checked, and what it cost in tokens.

## License

The code is under the MIT License ([LICENSE](LICENSE)); the AI-generated assets (the two tool models) are outside it, under the terms that [assets/ASSETS.md](assets/ASSETS.md) names.

## Read next

- [docs/research/README.md](docs/research/README.md): the research summary, decisions D1–D10, the v2 architecture and the 26-day plan.
- [docs/agentic-design.md](docs/agentic-design.md): what "agentic" means here and a proposed layer on top of v2: a bounded Supervisor, tool loops, critic verifiers, `needs_input`, cross-job memory, evals, and Red Hat-stack observability (OpenTelemetry, MLflow, Tempo, Grafana), with cost controls and a delivery order.
- [docs/kiro-inputs/README.md](docs/kiro-inputs/README.md): how to turn each requirements file into a Kiro spec, the build order, the credit budget and the write-up outline.
- [docs/submission/README.md](docs/submission/README.md): the dated submission checklist, the video plan and the Devpost description outline.
- [spikes/README.md](spikes/README.md): what the bpy and viewer spikes proved, and what still needs a real phone.
- [docs/agent-work/README.md](docs/agent-work/README.md): how this preparation was made: the research and workflow agents, how their output was checked, and the token cost.
