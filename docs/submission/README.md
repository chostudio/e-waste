# Kiroween 2026 submission

Sources: `docs/research/01-hackathon.md` (rules, read 2026-11-08) and `02-kiro.md`. Times are Pacific.

## Checklist

Owners agreed on 2026-11-20. The Nov 10 gates were not done on time and moved to Nov 20–21.

| By | Artifact | Owner | Done |
|---|---|---|---|
| Nov 20 (was Nov 10) | Devpost registration for both members, with student details (LinkedIn, student email, year, degree, school) | each member | ☐ |
| Nov 20 (was Nov 10) | Kiro credit request on the Devpost Resources tab, one per member | each member | ☐ |
| Nov 20 (was Nov 10) | iFixit API key (`api@ifixit.com`), and the question whether a prize-bearing hackathon entry counts as noncommercial use | Jakhangir | ☐ |
| Nov 21 (was Nov 10) | One Haiku call on Bedrock from Jakhangir's own new AWS account (Chris's account access comes later); check Billing 48 hours later. See "Model access" below | Jakhangir | ☐ |
| Nov 20 (was Nov 10) | Ask the hackathon manager whether a device brand label may appear in the video | Jakhangir | ☐ |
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
| `ideator` | the closed-world validator, which is real code; the model round is a stand-in | `fixtures/demo/ideator_round1_proposals.json`, `chosen_build.json` |
| `manual` | yes | `step_graph.json` |
| `modeler`, `bpy-worker` | yes | `scene_plan.json`, and the baked model in `fixtures/demo/model/` |
| `web-client` | yes | — |
| `infra` | images, `compose.yaml` and the judges' VM; OpenShift if time allows | — |

**Who does what.**

- **Jakhangir:** the backend specs in Kiro, in the build order of `docs/kiro-inputs/SLICE.md`, the judges' VM, the gates above and the Devpost form.
- **Chris:** the `web-client` spec in Kiro (polling, the product-confirm pause, the ideas screen, the step viewer and AR from `spikes/viewer/`; consent and upload in the second pass) and the public-repo switch. Until the API exists, the viewer loads `fixtures/demo/model/manifest.json` and the GLB and USDZ files beside it. The 9-part files in `spikes/viewer/public/` come from the first spike and do not match the 17-part example chain.
- **The contract between the two halves** is `schemas/model_manifest.schema.json`, `schemas/step_graph.schema.json` and the polling API in `docs/kiro-inputs/orchestrator.md`. Either side changes them only after telling the other.

**Days.**

| Dates | Backend (Jakhangir) | Viewer (Chris) |
|---|---|---|
| Nov 20–21 | Gates; Kiro set up; `llm-replay` and `orchestrator` with every stage a stand-in, so the demo job reaches `ready` | `web-client` spec; viewer on `fixtures/demo/model/` |
| Nov 22–23 | The parts that need no model: safety rules, ideator validator, template matcher, manual order check, `bpy-worker` | Polling, confirm, ideas and choice screens against the demo job |
| Nov 24–25 | The model stages on seeded or recorded fixtures: `detector`, `teardown`, `manual`, `modeler` | Phone test in Safari and on Android; AR |
| Nov 26–27 | Second pass (job deletion, 24-hour video deletion, `media`); judges' VM; **feature freeze** | Second pass (consent, upload, blocked card); deployed with the API |

**Cut line.** On the night of 27 November, anything that does not run end to end is dropped, and the video is filmed on the one drive.

## Model access

Replay mode needs no model access: the slice is built and tested on fixtures written in our own wording, starting from `schemas/examples/hdd_demo/`. Live calls are needed only to record the demo run and for the judges' live path.

Chris's Bedrock access comes later, so Jakhangir tests from his own new AWS account. What AWS's own pages say (read 2026-11-20):

- New accounts on the Free plan get up to $200 in credits, and Amazon Bedrock is listed as "Available on both plans" (https://aws.amazon.com/free/).
- Promotional credits do not apply to AWS Marketplace charges: "Unless authorized by us, Promotional Credit will not be applied to any fees or charges for … AWS Marketplace" (https://aws.amazon.com/awscredits/).
- Whether Claude on Bedrock is billed as an AWS Marketplace charge is not stated on those pages. Our own research points that way: the first call to each Claude model needs the `aws-marketplace:Subscribe` permission (`docs/research/09-agents-llm.md`). So expect the credits not to cover it, and let the one Haiku test call settle it: `scripts/gates/bedrock_test_call.py`.
- A Free plan account is suspended after 6 months or when the credits run out; it then has 90 days to upgrade to a Paid plan before deletion (https://aws.amazon.com/free/faqs/).

If the credits do not cover Claude, use option (b) of D6: pay for the Anthropic API or Bedrock directly. `docs/research/09-agents-llm.md` estimates $0.45–0.76 a job, or $45–76 for 100 development runs.

## Video plan

`.kiro/steering/demo-script.md` holds the shot list. Film on the phone the app targets, in Safari, not inside an in-app browser (AR Quick Look fails in WKWebView). Record the Kiro IDE for 20 seconds: a spec's tasks running, the traceability hook firing, one PBT counterexample.

## Description skeleton (Devpost "About the project")

- **Inspiration:** a drawer of dead gadgets; 62 billion kg of e-waste a year and 22.3% documented as recycled (Global E-waste Monitor 2024).
- **What it does:** film it → identified and verified → sourced parts list and safety gate → builds from only its parts → animated teardown and build manual in 3D and AR.
- **How we built it:** Django + Celery agents on Claude, typed JSON contracts with property tests, a headless Blender worker, a React + three.js web viewer, UBI images on Podman and OpenShift.
- **Challenges:** no server-side web tools on Bedrock; iFixit terms; AR plays one timeline; EEVEE needs a GPU.
- **Accomplishments:** the closed-world validator rejecting ideas live; a real device taken apart on stage.
- **What we learned:** one honest story.
- **What's next:** more device templates; the Expo app; user photo scans for exact geometry.

## Blog post outline (bonus prize)

Title idea: "Teaching agents to take a hard drive apart". Sections: the problem, why identification is the easy part, grounding and the closed-world rule, how Kiro specs mapped to agent contracts, what PBT caught, what we would do differently. Mention Kiroween 2026 by name.
