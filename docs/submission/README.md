# Kiroween 2026 submission

Sources: `docs/research/01-hackathon.md` (rules, read 2026-11-08) and `02-kiro.md`. Times are Pacific.

## Status on 2026-12-04 (read 09:31–09:45 PST)

**Live URL:** https://184-34-7-253.sslip.io (judges' site; one `t3.xlarge` instance, AlmaLinux 9, Podman, Caddy TLS). `/api/health` returned `{"status":"ok"}` at 09:31 PST.

**Try it.** Open the URL and tap "Try the recorded demo". The manual opens when the job reaches `ready`. Replay runs took 1.6 s to 3.0 s on 2026-12-04 (see `kiro-writeup.md`, section 8).

**View in AR** is built for an iPhone (Safari, not an in-app browser) and for an Android phone with Scene Viewer and ARCore. The files are served with the right types and the iOS file passes `usdchecker --arkit`; it is not yet tried on a real phone. The checks are in `work/kiro/eval/ar-audit.md`, git-ignored working notes kept outside the repository.

### What is live vs recorded

| Part | State on the judges' site | Evidence |
|---|---|---|
| Web app and API | Live | `/` 200, `/api/health` ok (09:31 PST) |
| Demo job (replay) | Live, but the answers are recorded examples, not model answers | Replay runs at 09:34 and later; `replay: true` in the job document |
| Model stages (Detector, Researcher, Ideator, Teardown, Manual, Modeler) | Replay: each returns its recorded answer for the demo | `LLM_PROVIDER=replay` (PR #17 body) |
| Safety gate | Rule table runs as code (not a model) | PR #6 and the backend README |
| Object store | Live (SeaweedFS on the instance, own keys) | PR #17 body |
| Blender worker | Image built on the server. The worker built the demo drive there by hand (`podman run` on the demo ScenePlan): 29 parts, 16 steps, 8 s, 2026-12-04. A job through the Podman runner has not run | PR #17 body; manual run on the server |
| Live model calls (Amazon Nova 2 Lite) | Run from a laptop on 3 public videos, not from the server | `work/kiro/eval/stages-eval.md` (git-ignored working notes kept outside the repository) |
| Live model calls from the server | No. Needs an instance role with `bedrock:InvokeModel` | PR #17 body |
| Web search for the Researcher | Not working for part numbers: the keyless search returns unrelated pages. PR #20 filters them out | PR #20 body; `work/kiro/eval/stages-eval.md` |
| AR (iOS USDZ and Android GLB) | Files served with the right types; iOS file passes `usdchecker --arkit`; not tried on a real phone | `work/kiro/eval/ar-audit.md` |

### Known limits

- Only the recorded demo drive runs on the judges' site. A judge's own video upload cannot produce a verified product until the Researcher finds sources.
- Live Nova runs were checked on 3 videos, once each. Nova's run-to-run variance is not measured.
- Drives rarely print an FCC or UPC code, so the code lookup cannot help for this device class.
- Blender has built the demo model on the server only in a manual run, not inside a job (see the Blender row above).
- Not tested on a real iPhone or Android phone.

## Checklist

Owners agreed on 2026-11-20. The Nov 10 gates were not done on time and moved to Nov 20–21.

| By | Artifact | Owner | Done |
|---|---|---|---|
| Nov 20 (was Nov 10) | Devpost registration for both members, with student details (LinkedIn, student email, year, degree, school). Jakhangir registered on Nov 20; Chris is open | each member | ☐ |
| Nov 20 (was Nov 10) | Kiro account at app.kiro.dev, then the Kiro credit request, one per member. See "Kiro credits" below: the grant takes days. Jakhangir's account exists and his request went in on Nov 20; Chris is open | each member | ☐ |
| Nov 20 (was Nov 10) | iFixit API key (`api@ifixit.com`), and the question whether a prize-bearing hackathon entry counts as noncommercial use | Jakhangir | ☐ |
| Nov 21 (was Nov 10) | One Haiku call on Bedrock from Jakhangir's own new AWS account (Chris's account access comes later); check Billing 48 hours later. See "Model access" below | Jakhangir | ☐ |
| Nov 20 (was Nov 10) | Ask the hackathon manager whether a device brand label may appear in the video. The hackathon page's "Email the hackathon manager" link goes to `sara@devpost.com` | Jakhangir | ☐ |
| Ongoing | `.kiro/` committed with every change; `docs/kiro/usage-log.md` growing | both | ☐ |
| Nov 27 | Feature freeze. Judges' URL live on the VM with test instructions | Jakhangir | ☐ |
| Dec 1, 12:00 PM | Hard deadline: credit requests | each member | ☐ |
| Dec 2 | Video under 3:00 (target 2:30), public on YouTube, no third-party trademarks or music | both | ☐ |
| Dec 2 | Blog post that mentions Kiroween 2026; social post starting with `#KiroweenHackathon26` | both | ☐ |
| Dec 2 | Repo public, OSI license (MIT) visible in the About section, `/.kiro` not gitignored (`git check-ignore -v .kiro/steering/product.md` prints nothing) | Chris (repo owner) | ☐ |
| Dec 3 | Devpost form: Resurrection category, Best Student Project, description, Kiro write-up, repo URL, app URL, video URL | Jakhangir | ☐ |
| Dec 4, 2:00 PM | Submission deadline; also the deadline to redeem credits | both | ☐ |
| Dec 4 – Jan 29 | App stays up and free for judges; iFixit key in place before anonymous access ends Jan 1 | Jakhangir | ☐ |

## Plan from Nov 20: one-device vertical slice (option B)

Agreed by both members on 2026-11-20. The first goal is a repo that runs end to end on the HDD demo; PR #3 (agentic design layer) waits until then.

**Scope.** One device, the 3.5-inch hard drive, through every stage the video shows, in replay mode on recorded fixtures. A stage that is not built yet is stood in for by its recorded output from `schemas/examples/hdd_demo/`, so the chain runs from the first day and each stage replaces its stand-in when it lands. `docs/kiro-inputs/SLICE.md` lists, requirement by requirement, what each spec builds now.

| Stage | In the slice | Until it is built |
|---|---|---|
| `llm-replay`, `orchestrator` | yes, first | — |
| `media` | replay path only; ffmpeg and OCR in the second pass | recorded frames in `fixtures/demo/media/`, once the demo video is filmed |
| `detector` | yes | `detection_result.json` |
| `researcher` | stand-in only | `verified_product.json` |
| `teardown`, `safety-gate` | yes; the gate's rule table, without its model pass | `parts_list.json`, `safety_report.json` |
| `ideator` | a stand-in for the whole stage on 2026-12-01: neither the model round nor the closed-world validator is built, and the accepted and turned-down ideas in the demo are hand-written | `fixtures/demo/ideator_round1_proposals.json`, `chosen_build.json` |
| `manual` | yes | `step_graph.json` |
| `modeler`, `bpy-worker` | yes | `scene_plan.json`, and the baked model in `fixtures/demo/model/` |
| `web-client` | yes | — |
| `infra` | images, `compose.yaml` and the judges' VM; OpenShift if time allows | — |

**Who does what.**

- **Jakhangir:** the backend, in the build order of `docs/kiro-inputs/SLICE.md` (which tool builds which part is under "Who builds with what" below), the judges' VM, the gates above and the Devpost form.
- **Chris:** the `web-client` spec in Kiro (polling, the product-confirm pause, the ideas screen, the step viewer and AR from `spikes/viewer/`; consent and upload in the second pass) and the public-repo switch. Until the API exists, the viewer loads `fixtures/demo/model/manifest.json` and the GLB and USDZ files beside it. The 9-part files in `spikes/viewer/public/` come from the first spike and do not match the 17-part example chain.
- **The contract between the two halves** is `schemas/model_manifest.schema.json`, `schemas/step_graph.schema.json` and the polling API in `docs/kiro-inputs/orchestrator.md`, whose request bodies and status document are written out as built in `backend/README.md`. Either side changes them only after telling the other.
- **Since 2026-11-30** Jakhangir does the remaining build alone, with coding agents (D20 in `docs/decisions.md`), so this split no longer holds for the work that is left.

**Days.**

| Dates | Backend (Jakhangir) | Viewer (Chris) |
|---|---|---|
| Nov 20–21 | Done on Nov 20: `orchestrator` with every stage a stand-in, so the demo job reaches `ready` (`backend/README.md`). Open: the gates, Kiro set up | `web-client` spec; viewer on `fixtures/demo/model/` |
| Nov 22–23 | In Kiro: the ideator validator, the safety rule table, the manual order check (second messages are in `docs/kiro-inputs/`). `bpy-worker` is done | Polling, confirm, ideas and choice screens against the demo job (a first version exists in `web/`) |
| Nov 24–25 | Done early, on Nov 20, with Claude Code: `detector`, `teardown`, `manual`, `modeler` on seeded fixtures. Open: live model access, then recording the demo run | Phone test in Safari and on Android; AR |
| Nov 26–27 | Second pass is built (job deletion, video deletion, `media`, upload). The Blender runner is built since Nov 22 (never run against Podman). Open: the whole stack in containers, judges' VM; **feature freeze**. On Dec 1 the three images build in CI and the VM's files exist; neither the stack nor the VM has run | Consent, upload and the blocked card exist in `web/`; deployed with the API |

**Cut line.** On the night of 27 November, anything that does not run end to end is dropped, and the video is filmed on the one drive.

## Who builds with what

Jakhangir decided on 2026-11-20: Claude Code builds the product for now, and Kiro gets a smaller set of tasks. Chris has not weighed in yet. The reasons: Kiro is not installed on Jakhangir's laptop, a Free account has 50 credits a month, and the 4,000-credit grant takes days ("Kiro credits" below).

What the hackathon's own pages say (read 2026-11-20):

- "Entrants must build a working software application that uses Kiro (IDE, CLI, Web, and/or Kiro Crew)" (https://kiroween.devpost.com/).
- From the credits FAQ, answering whether another agent such as Claude Code may run inside Kiro Crew: "Please build with Kiro's own agent. Work done through another harness doesn't count as using Kiro for this hackathon." (https://kiroween.devpost.com/details/credit-info). We read that as covering Claude Code outside Kiro too.
- Stage One is a pass or fail check of Kiro use, and "depth and variety of Kiro use" is one of five criteria worth 20% each (`docs/research/01-hackathon.md`).

So code that Claude Code writes earns nothing on the Kiro criterion, and the write-up names which tool built what.

**Split, decided by Jakhangir on 2026-11-20; Chris has not agreed yet.** Later the same day two parts moved from the Kiro column to Claude Code, because nothing ran without them: `llm-replay`, which every model stage waits on, and a first working `web-client`.

| Claude Code | Kiro, from the spec inputs, with property tests |
|---|---|
| `orchestrator` and the category-template matcher (done, `backend/`) | the `ideator` validator (invariants 1 and 2 of `.kiro/steering/contracts.md`) |
| `bpy-worker` (done, `blender/`), `media`, `infra` | the `safety-gate` rule table (invariant 6); the one that runs since 2026-12-01 (`backend/agents/safety/`) was built outside Kiro, so Kiro would build it again |
| `llm-replay` and the model stages (`detector`, `teardown`, `manual`, `modeler`) on seeded fixtures | the `manual` order check (invariants 4 and 5) |
| the first working `web-client` (`web/`), built from the viewer spike | what Chris adds to the client in Kiro: AR polish, consent and upload, phone fixes |

The Kiro column is small in code, so it fits few credits, and it is what the video and the write-up show: a spec, its properties, a counterexample, a rejected idea. Each item replaces one stand-in or checks one stand-in's output, so the demo job keeps reaching `ready` while it lands.

### Call of 21 November: what both members settled

Jakhangir showed Chris the staging demo. What came out of the call:

- **One product.** The video and the judges' demo show one device, the hard drive.
- **Client.** The web client stays until the submission. Nobody asked to switch to React Native; both use React.
- **Kiro.** Chris proposed, and Jakhangir agreed, to get the working version done first and then have Kiro build the modules again. `docs/kiro-inputs/REBUILD.md` has the recipe, the order and what the write-up may claim. The three parts in the Kiro column above still come first. Two of them, the ideator validator and the manual order check, were never built; the safety rule table was built outside Kiro on 2026-12-01.
- **AWS.** Chris gives access to his AWS account and sets a spending cap before any server runs. Whether the account's credits pay for Claude on Bedrock is not known yet; `docs/deployment.md` ("Credits: check before you spend") says how to check, and his fallback is Amazon's own models on Bedrock. The checklist row "One Haiku call on Bedrock" now means a call from that account.
- **The 3D manual.** Chris's remarks on the demo were: one step showed a blank rectangle, the exploded view pulled the parts too far, the moving part was hard to spot, and no step showed which tool to use. They were worked in the same night (`web/` and `blender/`; the demo model was baked again).
- **Footage.** Film the drive in person. A video of the same drive that is already online may be used only with its owner's permission, and the rules forbid third-party trademarks in the video either way.
- **Devpost.** The team link did not open for Chris; Jakhangir sends it again.

## Kiro credits

From https://kiroween.devpost.com/details/credit-info (read 2026-11-20):

1. Create a Kiro account at app.kiro.dev and find the Kiro user ID.
2. Register for Kiroween 2026 on Devpost.
3. Fill in the credit request form with the same email as the Devpost account, a link to the Devpost profile, the Kiro user ID, one category (ours: Resurrection) and 2 to 3 sentences about the project. A form that lacks any of these is declined, and may be sent again.
4. Devpost reviews it "within 48 business hours".
5. An ID check follows by email from `credits@devpost.com`: a selfie and a photo of a government ID, run by Didit. The Devpost profile name must match the ID exactly, middle names included. There are 3 attempts.
6. The code arrives "within 3 business days of completing your ID check". Open its link while signed in to the Kiro account that should get the credits: they cannot be moved afterwards.

A request sent on 20 November may therefore not pay out before 30 November, after the feature freeze. Credits are per person, so each member requests their own. The request form adds that credits are "distributed on a first-come, first-served basis while supplies last" and that requests are reviewed in batches, Monday to Friday. Until the credits arrive, Kiro work runs on the Free plan's 50 credits a month. The student plan is not open to us: on 2026-11-20 the school search on Kiro's student verification page answered "No matching supported school" for "Oregon".

What the forms ask for, as seen on 2026-11-20:

- The Kiroween registration form itself requires the Kiro user ID, so the Kiro account comes before registration. It also asks how much the entrant has used Kiro and which Kiro tools.
- The Kiro user ID is under Settings, "Account & plan", behind the "UserID" copy button. A Kiro account is made by signing in with Google, GitHub or AWS Builder ID; each login is a separate account, so keep to one.
- The credit request form asks for the first and last name as in the Devpost settings, the Devpost email, the profile URL, the country of residence, the Kiro user ID and the category text, and for consent to the identity check.

**Devpost project.** The draft project "e-waste" exists on Jakhangir's account since 2026-11-20 (2 of 5 steps: team and overview). A teammate joins through the secret invite link on its "Manage team" page; the link is not kept in this repository.

## Model access

Replay mode needs no model access: the slice is built and tested on fixtures written in our own wording, starting from `schemas/examples/hdd_demo/`. Live calls are needed only to record the demo run and for the judges' live path.

Chris's Bedrock access comes later, so Jakhangir tests from his own new AWS account. What AWS's own pages say (read 2026-11-20):

- New accounts on the Free plan get up to $200 in credits, and Amazon Bedrock is listed as "Available on both plans" (https://aws.amazon.com/free/).
- Promotional credits do not apply to AWS Marketplace charges: "Unless authorized by us, Promotional Credit will not be applied to any fees or charges for … AWS Marketplace" (https://aws.amazon.com/awscredits/).
- Whether Claude on Bedrock is billed as an AWS Marketplace charge is not stated on those pages. Our own research points that way: the first call to each Claude model needs the `aws-marketplace:Subscribe` permission (`docs/research/09-agents-llm.md`). So expect the credits not to cover it, and let the one Haiku test call settle it: `scripts/gates/bedrock_test_call.py`.
- A Free plan account is suspended after 6 months or when the credits run out; it then has 90 days to upgrade to a Paid plan before deletion (https://aws.amazon.com/free/faqs/).

Before the test call, `scripts/gates/aws_check.py` prints what the credentials on the machine may do: who they are, which Claude models Bedrock lists in the region, whether the bucket answers. It only reads and costs nothing, and each refusal is printed with AWS's error code, so a missing permission can be named to the account's owner.

**On 2026-11-22** Jakhangir signed in to Chris's account, so the test call moves there. It cannot be made yet. Anthropic's use case form has not been sent for the account, and the account's token quota for the three 5.5 models is 0 (`docs/deployment.md`, "Before the first Claude call on Bedrock"). Both are for Chris, who owns the account. The same look at the console and at AWS's model cards showed that the backend pointed at an endpoint (Mantle) that does not serve these models from `us-west-2`; it now calls `bedrock-runtime` with `global.` model ids.

**Later that day** Chris chose Amazon Nova for now: it answers on the account today, and an Amazon model suits an Amazon hackathon. Claude stays for a stage that needs more thinking. The backend has a Nova provider (`LLM_PROVIDER=nova`) since then; `scripts/gates/nova_test_call.py` is its one-call check. Say in the write-up which stages ran on which model: a recorded fixture names it in `model_id`.

**On 2026-11-28** the first model calls went through, on Nova 2 Lite: the demo requests of `teardown`, `manual` and `modeler`, one stage at a time, for $0.22 in all. All three answers passed the stages' rules, and reading them found wrong facts that the rules do not check. The answers are in `docs/research/nova-run-2026-11-28/`; the demo still replays the hand-written examples. What the write-up may say: these three stages ran on Amazon Nova 2 Lite through Bedrock and their answers are in the repository. What it may not say: that the demo shows a model's answers, or that the Detector or a whole job ran on a model.

If the credits do not cover Claude, use option (b) of D6: pay for the Anthropic API or Bedrock directly. `docs/research/09-agents-llm.md` estimates $0.45–0.76 a job, or $45–76 for 100 development runs.

## Video plan

`.kiro/steering/demo-script.md` holds the shot list: ten shots, 2:50, with the clicks and the narration (rewritten on 1 December 2026). It records the web app in a phone-sized browser window on a Mac, because the app has not been tried on a phone and AR has not been opened. Its Kiro shot (17 seconds: a spec's requirements, design and tasks, and one hook firing) is recorded after the Kiro session; without that session the shot is left out.

## Description skeleton (Devpost "About the project")

First draft from 2026-12-01, kept for its history. The text that goes on the form is `devpost.md`.

- **Inspiration:** a drawer of dead gadgets; 62 billion kg of e-waste a year and 22.3% documented as recycled (Global E-waste Monitor 2024).
- **What it does:** film it → identified and verified → sourced parts list and safety gate → builds from only its parts → animated teardown and build manual in 3D and AR.
- **How we built it:** Django + Celery agent stages written for Claude or Amazon Nova (`LLM_PROVIDER`; the demo replays hand-written answers; the only live calls, three stages on Nova 2 Lite, are under "Model access"), typed JSON contracts with property tests, a headless Blender worker, a React + three.js web viewer, UBI images for Podman and OpenShift (built in CI; run on neither yet).
- **Challenges:** no server-side web tools on Bedrock; iFixit terms; AR plays one timeline; EEVEE needs a GPU.
- **Accomplishments:** planned, not reached on 2026-12-01: the closed-world validator rejecting ideas live (not built; the rejected ideas in the demo are hand-written); a real device taken apart on stage (not filmed yet).
- **What we learned:** one honest story.
- **What's next:** more device templates; the Expo app beyond its viewer (`app/` shows the demo drive's 3D manual since 2026-11-30, D18); user photo scans for exact geometry. Two more, noted on 2026-11-30:
  - **A run on the judge's own device.** It needs the stages that are still stand-ins: three on 2026-11-30 (Researcher, Safety gate, Ideator), and two since 2026-12-01 (Researcher, Ideator), when the Safety gate's rule table became code that runs, without its model pass. Until then the public URL is to serve only the recorded demo drive (D19); no public host runs yet.
  - **Naming a device whose label cannot be read.** Embed each frame with an image model, then take the nearest neighbours in a catalogue of device photos, the way an art atlas groups paintings by look (image embeddings, a UMAP map, K-means or HDBSCAN groups, cosine neighbours, all computed ahead of time). Not built: it needs that catalogue, and no embedding model has been chosen or tested.

## Blog post outline (bonus prize)

Title idea: "Teaching agents to take a hard drive apart". Sections: the problem, why identification is the easy part, grounding and the closed-world rule, how Kiro specs mapped to agent contracts, what PBT caught, what we would do differently. Mention Kiroween 2026 by name.
