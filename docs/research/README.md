# Research: how to build e-waste for Kiroween 2026

Researched 2026-11-08 by ten parallel research lanes, one topic each. Each lane report cites every factual claim with a URL and a verbatim quote. This page pulls the reports together into one plan. It also lists the ten decisions the plan needed. The team accepted D1–D10 on 2026-11-09, and `README.md` and `docs/*.md` now follow them.

## Reports

| # | Report | Question it answers |
|---|---|---|
| 01 | [Hackathon rules](01-hackathon.md) | Deadlines, prizes, judging, submission requirements, past winners |
| 02 | [Kiro usage](02-kiro.md) | How to use Kiro so judges see real depth; the `.kiro` layout |
| 03 | [Prior art](03-prior-art.md) | What exists already, what judges have seen, how to stand out, naming |
| 04 | [Detection](04-detection.md) | Video to verified make and model: frames, OCR, lookups, search APIs |
| 05 | [Teardown data](05-teardown-data.md) | iFixit API and terms, FCC, manuals, right-to-repair, the PartsList design |
| 06 | [3D pipeline](06-3d-pipeline.md) | Headless Blender, MCP, glTF/USDZ animation, part geometry |
| 07 | [Client](07-client.md) | React Native vs web, 3D viewer, AR, upload, progress |
| 08 | [OpenShift hosting](08-openshift.md) | ROSA cost, credits, Developer Sandbox, Podman/UBI, a tiered hosting plan |
| 09 | [Agents and LLM](09-agents-llm.md) | Claude on Bedrock: models, prices, credits, SDK, structured output, orchestration |
| 10 | [Safety and impact](10-safety-impact.md) | Hazard table, legal patterns, disposal hand-off, privacy, e-waste numbers |

### Round 2: what to reuse instead of building

Written 2026-11-09, after the team accepted decisions D1–D10 as the base. Each lane asked one question: which existing open-source work, assets or templates save build time and Kiro credits.

| # | Report | Question it answers |
|---|---|---|
| 11 | [Web viewer reuse](11-reuse-viewer.md) | Runtime step clips, ghosting, explode, camera, bottom sheet, AR links; what to adopt, port or avoid |
| 12 | [3D assets and bpy reuse](12-reuse-3d-assets.md) | HDD dimensions (SFF-8301), CC0 assets, Blender exporters, container recipe, glTF post-processing |
| 13 | [Backend libraries](13-reuse-pipeline.md) | Django/Celery starters, state machine, OCR, SSRF guard, Anthropic SDK, replay, contracts, storage |
| 14 | [Kiro winners](14-kiro-winners.md) | What 18 winners' `.kiro` folders and write-ups contain; a credit budget; a write-up outline |
| 15 | [Deployment templates](15-reuse-deploy.md) | UBI images, ffmpeg source, Podman Quadlet on one VM, Kustomize, Tekton, GitHub Actions, secrets |

What round 2 changed: the judges' VM costs about $127 for 2026-12-04 to 2027-01-29 (one x86 `t3.large`), not $290, because Blender has no arm64 Linux build; vaul is unmaintained, so the step sheet uses react-modal-sheet; MinIO's license changed, so SeaweedFS is the dev object store; django-fsm 5.x and Viewflow carry AGPL-family licenses, so the state machine uses django-fsm-2. The outputs of round 2 live outside this folder: `.kiro/` (steering, hooks, MCP config), `schemas/`, `docs/kiro-inputs/`, `deploy/`, `spikes/` and `docs/submission/`.

Evidence for each report is in [`evidence/`](evidence/) as `{id, claim, url, quote}` entries.

### How the evidence was checked

A script fetched every cited URL and looked for each quote on the page, after collapsing whitespace. Pages that the script could not read were checked by hand (curl, `pdftotext`, or a real browser).

| Result | Claims |
|---|---|
| Quote found exactly on the page | 566 |
| Quote confirmed by hand (PDFs, encodings, JSON-LD, pages that block scripts) | 17 |
| Partial match: most of the quote found, split across HTML elements (mostly Devpost winner badges) | 34 |
| Confirmed only by the lane's own fetch, because the site blocks scripts (OSHA, CPSC, FTC, Waste Dive, Apple forums, two Red Hat pages) | 10 |
| **Total, round 1** | **627** |

Round 2 (reports 11–15), 461 claims: 376 quotes found exactly by the script; 16 partial matches split across HTML; 19 on pages the script fetched but could not match (SFF-8301 and WD PDF table rows, libraries.io version lists, Fedora and RPM Fusion pages rendered by JavaScript), of which 3 were confirmed by hand; 50 on hosts that refuse scripts (libraries.io, github.com, developers.redhat.com, one applefritter PDF), of which 7 were spot-checked by hand against pypi.org and the Red Hat FAQ in a browser and all agreed. The lanes themselves checked every quote against the page they fetched.

Statements marked "(inference)" or "(unverified)" in the reports are not in the evidence files and were not checked.

## The facts that drive the plan

1. **Kiroween 2026 is open now.** Submissions close **Friday 4 December 2026, 2:00 PM PT**: 26 days from 8 November. There are no extensions, and the project must be built inside the submission period (from 30 October) [01].
2. **The app must stay usable for judges until 29 January 2027.** Judges must be able to use it free of charge until then. So the original plan to run the cluster only for the demo window did not meet the rules [01]; see D5.
3. **The repository must become public** on GitHub, with an open-source license shown in the About section and `/.kiro` committed at the root [01].
4. **The video must run under 3 minutes**, be public on YouTube, and show no third-party trademarks. The current demo script is about 3 minutes and opens on a Western Digital label [01].
5. **Judging has two stages.** First a pass/fail check of theme fit and Kiro use. Then five criteria, each worth 20%: Potential Impact, Technological Implementation (depth and variety of Kiro use), Design, Innovation, and Presentation [01].
6. **Target prizes.**
   - Resurrection category: $5,000.
   - Best Student Project (Resurrection): $1,500 plus a year of Kiro Pro Max.
   - The overall prizes ($30k, $20k, $10k) and Best Demo ($1,000) are open to every entry [01].
7. **AWS promotional credits exclude AWS Marketplace charges** unless AWS authorizes them. Both the ROSA service fee and Claude on Bedrock are billed through Marketplace. Check "Applicable products" on each credit before relying on it [08][09].
8. **iFixit's terms (updated 6 November 2026) forbid storing its content.**
   - Caching is limited to 24 hours, and "derivative datasets" are forbidden, so iFixit text cannot go into replay fixtures.
   - Anonymous API access ends on 1 January 2027, with test outages on 1, 8 and 15–16 December. Get a key now [05].

## Decisions for the team

Each row holds the options and the recommendation with its reason. The team accepted the ten recommendations on 2026-11-09. What changed since, and every later decision, is in the decision log: [`docs/decisions.md`](../decisions.md).

| # | Decision | Options | Recommendation and why |
|---|---|---|---|
| D1 | Client platform | (a) Expo / React Native, as planned; (b) mobile web app (React + Vite + `@react-three/fiber` + drei); (c) both | **(b) first, Expo as a stretch goal.** The React Native 3D stack is the riskiest part of the plan: its maintainers call the replacement package "pre alpha and unusable", and open issues report broken pinch gestures and blank canvases on iOS. A link also lets judges try the app without installing anything, which the rules favour [07][01]. |
| D2 | How the 3D manual is built | (a) Blender bakes one glTF clip per step; (b) Blender exports a static GLB with one named node per part, plus `manifest.json`; the viewer animates steps at runtime | **(b).** Blender's glTF exporter drops material animation, so ghosting must happen in the viewer anyway. AR Quick Look and Scene Viewer play only one timeline. Runtime steps make ghosting, exploded view and cameras one code path [06][07]. |
| D3 | How the Modeler drives Blender | (a) MCP for Blender add-on in the cloud; (b) a fixed bpy worker that takes a typed scene plan (JSON) | **(b).** The add-on refuses to serve commands under `blender -b`, its socket has no authentication, and its telemetry may train AI models. Keep the MCP add-on for local work inside Kiro only [06][02]. |
| D4 | What AR shows | (a) per-step clips; (b) the static exploded model, or one looping teardown | **(b).** Per-step clips cannot play in AR Quick Look or Scene Viewer [06][07]. |
| D5 | Where judges' traffic runs (2026-12-04 – 2027-01-29) | (a) ROSA, about $1,557; (b) one EC2 VM running the same UBI images under Podman, about $127 (one x86 `t3.large`, re-priced in round 2; round 1 said about $290) [15]; (c) Developer Sandbox, free | **(b).** The Sandbox expires after 30 days, and the app must stay up from 2026-12-04 to 2027-01-29, 57 days (1,368 hours) [08][15]. Judging itself runs 2026-12-16 to 2027-01-29 [01]. The VM is x86 because Blender has no arm64 Linux build [15]. OpenShift stays for building, learning and the video: Sandbox free, plus one optional ROSA day for about $27 [08]. |
| D6 | Model provider | (a) Claude on Bedrock with credits; (b) Claude on Bedrock or the Anthropic API, paid in cash; (c) Amazon Nova as a fallback | **Test (a) with one Haiku call in week 1, then check Billing → Credits.** A full job costs about $0.45 (cached) to $0.76 (uncached) and 100 development runs cost $45–76, so (b) is affordable if credits do not apply [09]. |
| D7 | Progress updates to the client | (a) Django Channels WebSockets; (b) polling a job-status endpoint | **(b) for v1.** It runs on plain WSGI and survives cellular networks and proxies. Add Channels later only if the demo needs it. Lane 09 assumed Channels; lane 07 found polling simpler, and this page sides with lane 07 [07][09]. |
| D8 | Product name | Keep "e-waste", or one of: Resurrectronics, Partsmith, Frankenkit, Reanimator, Gadget Afterlife | **Rename before submission.** "e-waste" names the problem, not the product, and existing apps already use it. The candidates had only a quick collision check, not a trademark search [03]. |
| D9 | Demo device label in the video | (a) film the WD label; (b) blur the logo in the edit; (c) ask the hackathon manager | **(c), with (b) as the fallback.** The rules ban third-party trademarks in the video, but the label is what the Detector reads [01]. |
| D10 | FCC lookups | (a) automated FCC internal-photo lookup; (b) a link the user opens, for radio devices only | **(b).** The demo drive has no FCC ID (it is approved by Supplier's Declaration of Conformity), and fcc.gov and fccid.io block scripted requests [05][04]. |

## Proposed architecture (v2)

This applies D1–D7. Stages and contracts stay as in `docs/architecture.md`; the changes are in tools, hosting and the client.

```mermaid
flowchart TD
    subgraph Web["Mobile web app (React · Vite · r3f · drei)"]
        CAP[Record video in browser<br/>consent screen first]
        CONF[Confirm product · ideation chat]
        VIEW[3D manual viewer<br/>runtime step anims · ghosting · exploded view]
        AR[AR: static exploded model<br/>Quick Look / Scene Viewer]
    end

    subgraph API["Django + DRF (WSGI)"]
        UP[Presigned single PUT to S3]
        JOB[Job + Artifact models<br/>status endpoint for polling]
    end

    subgraph Workers["Celery (one chain per automatic segment)"]
        MED[Media: ffmpeg frames<br/>Laplacian sharpness · 8 buckets · label crops]
        OCR[OCR pass]
        LOOK[Code lookups<br/>FCCID.io · UPCitemdb]
        DET[Detector · Sonnet]
        RES[Researcher · Sonnet<br/>client tools: search API · guarded fetch · base64 images]
        TD[Teardown<br/>iFixit API, 24 h cache · category templates]
        SAFE{{Safety gate<br/>rule table + one model pass}}
        IDEA[Ideator · closed-world validator]
        MAN[Manual · StepGraph + access_path order check]
        MOD[Modeler · typed scene plan]
    end

    BL[bpy worker Job<br/>Blender 5.2 LTS · static GLB + manifest.json · Cycles CPU thumbnail]

    CAP --> UP
    UP --> JOB --> MED --> OCR --> LOOK --> DET --> RES
    RES -- "mismatch, max 2 retries" --> DET
    RES --> CONF
    CONF -- confirmed --> TD --> SAFE
    SAFE -- block --> DISP[DisposalHandoff card]
    SAFE --> IDEA
    IDEA <--> CONF
    CONF -- chosen build --> MAN --> MOD --> BL --> VIEW
    BL --> AR
    JOB -. polling .-> Web
```

### Changes, stage by stage

- **Media and Detector** [04]
  - Pick frames in code: decode at about 4 fps and score sharpness by Laplacian variance. Keep the sharpest frame in each of 8 time buckets, plus up to 4 label crops, within 20 image blocks per request.
  - Add a dedicated OCR pass.
  - Compute confidence in code from evidence (OCR and model agree, a lookup validates an identifier, visual features match), not from the model's own number.
  - Treat "no label" as a normal path, not an error.
- **Researcher** [04][09]
  - Claude on Bedrock has no server-side web search, web fetch or image URLs.
  - Build `search` (Brave or Tavily), `fetch_page` and `fetch_image` as client tools with SSRF guards, and send images as base64.
- **Teardown** [05]
  - Use the iFixit API 2.0 search, wiki and guide endpoints. There is no parts or tools endpoint, so fasteners and access paths come from the step text.
  - Store only references and our own wording; raw responses live in Redis for at most 24 hours.
  - Show iFixit attribution, links and warnings in the viewer.
  - Add per-category templates for devices with no guide.
- **Safety gate** [10]
  - Add six missing hazard classes: mercury backlights, beryllium oxide, refrigerants, ionization smoke detectors, toner, and button cells.
  - Mains power supplies: block opening, instead of a discharge step.
  - Split `block` into `block_job` and `block_part`.
  - Emit a `DisposalHandoff` artifact. Damaged batteries need a hazardous-waste route: The Battery Network (formerly Call2Recycle) boxes refuse them.
- **Ideator** [03][10]
  - Keep the closed-world validator and show a rejected idea live; it is the strongest differentiator.
  - Also reject weapon builds, high-voltage builds, and builds powered by salvaged cells.
- **Manual** [03]
  - Add a deterministic `access_path` order check before the Modeler.
- **Modeler** [06]
  - Emit a typed scene plan. A fixed bpy worker builds parametric parts and exports a static GLB with one named node per part, plus `manifest.json`.
  - Use Cycles on CPU for a thumbnail check. EEVEE needs a GPU, which contradicts `docs/architecture.md`.
  - Take tools from Poly Haven (CC0); drop Sketchfab and Poly Pizza from the cloud path.
- **Structured output** [09]
  - Use `client.messages.parse()` with one Pydantic model per contract, plus one repair retry.
  - Do not force `tool_choice`: Opus 5.5 rejects it.
- **Record and replay** [09][05]
  - Key fixtures by a SHA-256 of the canonical request.
  - Fixtures must not contain iFixit text. Build the demo HDD fixture from our own teardown photos and wording.
- **Privacy** [10]
  - Ask for explicit consent before upload (Apple requires it when data goes to a third-party AI).
  - Set Bedrock data retention to `none`.
  - Let users delete a job.
  - Warn that a salvaged platter still holds the old drive's data.

### Kiro, so Stage One passes and Technological Implementation scores [02][01]

- **Layout.** Commit `.kiro/` from day one.
  - `specs/`: one per agent, plus orchestrator, replay, client and infra.
  - `steering/`: product, tech, structure, contracts, safety policy, Blender, OpenShift and demo script.
  - `hooks/`: `<id>.json` in the v1 format. Do not copy the 2025 winners' `.kiro.hook` files.
  - `agents/`: two custom agents.
  - `settings/mcp.json`: AWS Documentation MCP, Context7, and MCP for Blender committed with `"disabled": true`.
- **Spec modes.**
  - Requirements-first for the agent stages, with property-based testing on the contract invariants: Ideator part ids exist, `StepGraph` is acyclic, any lithium cell yields `warn` or `block`, and replay is deterministic.
  - Design-first for the Modeler, the orchestrator and infra.
  - Vibe mode for spikes; write each finding into a spec afterwards.
- **Hooks.**
  - Validate contracts on save.
  - Run the replay suite when a prompt changes.
  - Run tests after each task.
  - Guard secrets.
  - Keep a usage log that feeds the write-up.
  - Use command actions; agent actions spend credits.
- **Credits.**
  - The free tier is 50 credits a month, and OSU is not on Kiro's Students list.
  - Request the 4,000 hackathon credits now; the hard deadline is 1 December, 12:00 PM PT.

## Plan: 26 days

Thanksgiving falls on 26 November; the plan assumes reduced work that week.

| Dates | Goal | Done when |
|---|---|---|
| **Nov 9–10** | Accounts and gates | Devpost registration with student details. Kiro credits requested for each member. iFixit API key. One Haiku call on Bedrock, with the credit line checked in Billing 48 hours later (D6). Email to the hackathon manager about the label trademark (D9). Email to `api@ifixit.com` about noncommercial hackathon use. |
| **Nov 9–15** | Spikes, de-risk in parallel | (1) Web viewer: load a static HDD GLB, run step animations and ghosting at runtime, test on a real iPhone (Safari) and an Android phone, and open the exploded model in AR. (2) bpy worker in a UBI image exports that GLB under an arbitrary UID. (3) Detector and OCR on the 10-device test set from lane 04. (4) `.kiro` scaffold: steering, the first specs, hooks. |
| **Nov 16–22** | Pipeline end to end in replay mode | Celery chains for every stage with Pydantic contracts and property-based tests. Safety gate with the revised table. Ideator validator. Polling endpoint. First deploy to the Developer Sandbox (Deployments, Route, Blender Job, one Tekton pipeline). |
| **Nov 23–27** | Real runs and polish | Live runs on the HDD and two backup devices (PC fan, mouse); replay fixtures recorded in our own wording. UI polish. The judges' EC2 VM running the same images. **Feature freeze on 27 November.** |
| **Nov 28 – Dec 2** | Submission material | Video under 3:00 (aim for 2:30), public on YouTube, with detection cut to about 20 seconds. Kiro write-up drawn from the usage log. Blog post and social post for the bonus prizes. Repo public with an OSI license (MIT or Apache-2.0) shown in About. Optional ROSA day for B-roll. |
| **Dec 3** | Submit | Devpost form in the Resurrection category, with student details, URLs and test credentials. One day of buffer before the 4 December, 2:00 PM PT deadline. |
| **Dec 4 – Jan 29** | Stay up for judges | VM and API keys stay live. The iFixit key is in place before anonymous access ends on 1 January. |

## Pitch, in one line

Do not lead with "AI identifies your gadget": iFixit FixBot and Google Lens already do that [03]. Do not lead with "LEGO-style 3D manual" either: Physical Studio Code won a sponsor prize with it at Hack the Valley 11 in October 2026 [03]. Lead with this:

> **Your own dead device, taken apart safely and rebuilt into something new, using only the parts that came out of it.**

For impact, use the Global E-waste Monitor 2024 figures:

- 62 billion kg of e-waste generated in 2022, 7.8 kg per person.
- 22.3% documented as properly collected and recycled.
- US$62 billion of recoverable resources unaccounted for.

Say "reuse first, then a certified recycler", and make no per-device CO₂ claims [10].

## Open questions

- Do the credits cover the ROSA fee and Claude on Bedrock? This is answered by the week-1 test call [08][09].
- Are the 4,000 Kiro credits per person or per team, and do they expire [02]?
- Does a prize-bearing hackathon entry count as commercial use of iFixit content, and is a derived `PartsList` a "derivative dataset" [05]?
- Do the Sandbox's CPU quota, WebSocket Routes and Jobs work for our workloads? Test in week 1 [08].
- On the target phones: does ghosting sort transparency correctly in iOS Safari, and is the frame rate acceptable on mid-range Android [07]?
- Did either teammate register for Kiroween 2025? That unlocks the $2,000 "Ghost of Kiroween Past" prize [01].
