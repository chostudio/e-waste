# PR/FAQ: e-waste

**About this page.** Amazon teams write a press release and a list of questions before they build. This one was written on 2026-12-01, after the build: it is a record, not a plan. The pitch line dates from 2026-11-08. There is no customer quote, because none is recorded in this repository and we do not invent one.

The text between the two rules is the Devpost "About the project" text. It has no links into the repository, so it can be pasted as it stands. Before pasting, read its dated lines again: the stand-in stages, "No Kiro spec exists" and the phone test of the AR links. Sources follow the FAQ.

---

## e-waste: a dead hard drive, taken apart safely and rebuilt as a wall clock, in a 3D manual you can follow

**For makers and students with an old gadget and basic tools: build something new from the parts you already own. The Kiroween 2026 entry shows the whole path on one device, as a recorded demo.**

*1 December 2026.* e-waste is a mobile web app, built for Kiroween 2026 in the Resurrection category. The entry covers one device, a dead 3.5-inch hard drive. Open the app, tap **Try the demo drive**, and follow a recorded job from the start screen to a 3D manual: 10 teardown steps, then 6 steps that build a wall clock around the drive's platter. "e-waste" is a working name.

### The problem

The project starts from a drawer of dead gadgets. In 2022 the world produced 62 billion kg of e-waste, and 22.3% of it was documented as properly collected and recycled (Global E-waste Monitor 2024). Apps that name a gadget from a photo already exist, and so do 3D build manuals. In our survey of 8 November 2026 we found nothing that goes the whole way: from the device in your hand, through a safety check, to something you can build from its own parts. Our line is: reuse first, then a certified recycler.

### The solution

The design has five steps. Each one says how much of it runs today.

1. **Film it.** After a consent screen you record 10 to 30 seconds of the device in the phone's browser. *Built; never run against real storage, and not offered in the public demo.*
2. **Verify it.** A Detector proposes the product from frames and label text, a Researcher checks the guess against product pages, and you confirm. *The Detector and the confirm screen are built. The Researcher is not built.*
3. **Parts and a safety gate.** A Teardown agent writes a parts list in which every part names its source or is marked as a guess. A rule table of 16 hazard classes then runs. Five of them, such as a swollen lithium battery, end the job with a disposal card and no manual. *The Teardown agent is built; its live iFixit client is not. Since 1 December 2026 the rule table runs as code, with no model pass after it. In the demo it reads the hand-written parts list and gives the same seven findings as our hand-written example.*
4. **Closed-world ideas.** Every idea uses only the parts of this device and the extras you say you own. An idea that needs anything else is rejected, and the app shows it with the reason. *The screen is built. The validator is specified and not built: the demo shows three ideas and two rejected ones from a hand-written example.*
5. **A 3D manual.** A Manual agent writes the steps, a Modeler turns them into a typed scene plan, and a fixed Blender worker bakes a model with one named piece per part. The viewer animates each step in the browser. *Built. The demo model has 29 parts. The AR links are written and, as of 28 November 2026, not tried on a phone.*

### What runs today

- **The recorded demo drive** runs from the start screen to the 3D manual, with no model call. Every agent answer in it is hand-written: an example we wrote, stored under the request it answers. No screen calls it a model's answer. The 3D model was baked ahead of time by the Blender worker from a hand-written scene plan.
- **One live model run is on record.** On 28 November 2026 the demo requests of three stages (Teardown, Manual, Modeler) went once to Amazon Nova 2 Lite on Amazon Bedrock. All three answers passed the stages' rules, the Teardown after one repair retry and the Modeler after a fix in our code. Reading them by hand found wrong facts that the rules do not check: three manual steps said to unscrew clockwise. The answers are in the repository (`docs/research/nova-run-2026-11-28/`), and the demo does not replay them. Not run on a model: the Detector, a whole job, and any Claude model.
- **Stand-ins.** Of the nine pipeline stages, seven are code that runs. As of 1 December 2026 two are stand-ins that serve a recorded output for the demo job: the Researcher and the Ideator. The safety gate was the third until that day; its rule table now runs as code, and its model pass is not built. A job from your own video still cannot finish.
- **Tools.** Claude Code built the pipeline, the Blender worker and the web client that the demo runs on. No Kiro spec exists as of 1 December 2026; the `.kiro` folder holds hand-written steering files, hooks, custom agents and an MCP config.
- **Generated pictures.** The two tool models in the 3D manual and the picture on the start screen are AI-generated, and the app says so where they appear.

### Getting started

Open the link under "Try it out" on this page in a browser. Tap **Try the demo drive**. No recording is needed. The job follows a recorded path: confirm the product, choose the wall clock, then step through the manual and drag the slider to explode the model.

---

## Customer FAQ

**Is it safe?** The demo drive is low risk, not zero risk: it has no battery and no mains power, and its manual warns about magnets that pinch, sharp head tips and loose magnets near children and medical implants. Status: since 1 December 2026 code runs the rule table of [`.kiro/steering/safety-policy.md`](../.kiro/steering/safety-policy.md) on every job. For the demo drive it gives the same seven findings as the hand-written example, from a hand-written parts list. The model pass that would look for hazards the rules missed is not built ([`backend/README.md`](../backend/README.md), "The safety stage").

**What about the data on my drive?** It stays on the platter. If the drive still works, overwrite it with a disk-wipe program before you open it. A dead drive cannot be wiped, so treat the platter as still holding the old files. The demo's safety report and manual say so ([`docs/demo-project.md`](demo-project.md)).

**What if my device has a battery?** The rule table constrains an intact lithium cell: plastic tools, tape and bag it, take it to hazardous-waste collection, and it never powers a build. A swollen, punctured, leaking or hot cell ends the job with a disposal card. Status: the rules are code, and tests run them on the worked example in `schemas/examples/swollen_power_bank/`. No job in the app reaches them with such a device: a job on any device but the demo drive fails earlier.

**Must I buy parts?** No. Ideas come in three tiers: parts only, up to three cheap extras, and a tool you do not own yet. The demo's wall clock is the middle tier: it adds a quartz clock movement kit, two fender washers and an AA battery.

**What happens to my video?** The public demo takes no video. In the design a consent screen comes first, because frames go to a third-party AI model; the raw video is deleted after 24 hours; and every screen of a job has a button that deletes it. Status: built in `web/` and `backend/`, never run against real storage.

**Does it work for my device?** Not today. The submission covers one hard drive, and a job on any other device fails early: no model provider is set up for it, and two stages, the Researcher and the Ideator, have no code. The repository holds category templates for 11 kinds of device; they are data, not a running path.

## Internal FAQ

**Why is identification not the product?** It already exists. iFixit's FixBot identifies a device from a photo, Google Lens answers questions about a video, and a hackathon project showed LEGO-style 3D hardware guides in October 2026 ([`docs/research/03-prior-art.md`](research/03-prior-art.md)). The entry leads with the chain and the closed-world rule.

**What does a job cost?** Nobody has measured a whole job. The run of 28 November, seven calls to Nova 2 Lite with a test call and the retries, cost $0.22. An estimate for Claude models, made before any call, is $0.45 to $0.76 a job ([`docs/deployment.md`](deployment.md), "How much a job costs"). The demo drive spends no model tokens.

**What happens when Bedrock is down?** Nothing changes for the demo drive: it replays its fixtures and calls no model. The public host serves only that job ([D19](decisions.md)).

**What was built with Kiro and what was not?** As of 2026-12-01 nothing was built with Kiro: `.kiro/specs/` does not exist. Claude Code built the backend, the Blender worker and the web client ([`docs/agent-work/README.md`](agent-work/README.md)); no file records which tool built the Expo app in `app/`. The plan gives Kiro the Ideator's validator, the safety rule table (the one that runs since 1 December is part of that backend, not Kiro's work) and the Manual's order check, then rebuilds of small modules from their specs ([D13, D14](decisions.md)).

**What are the biggest risks?**

1. Kiro use is a pass-or-fail check, and no spec exists yet.
2. With two stand-in stages, the Researcher and the Ideator, no job on a visitor's own device can finish.
3. As of 28 November the stack had never run in containers, and the client had not been tried on a phone ([`README.md`](../README.md), "Status").
4. A model answer can pass every rule and still state a wrong fact ([the Nova run](research/nova-run-2026-11-28/README.md)).

**What comes next?** A run on the judge's own device, which needs the two stand-in stages; more device templates; the Expo app; photo scans for exact geometry; naming a device whose label cannot be read. None of these is built ([`docs/submission/README.md`](submission/README.md), "Description skeleton").

## Sources for the press release

| Statement | File |
|---|---|
| Audience; the pitch | [`.kiro/steering/product.md`](../.kiro/steering/product.md) |
| 62 billion kg; 22.3%; "reuse first" | [`docs/research/10-safety-impact.md`](research/10-safety-impact.md), section 1; [`docs/research/README.md`](research/README.md) ("Pitch, in one line") |
| What exists already; the survey | [`docs/research/03-prior-art.md`](research/03-prior-art.md) |
| 10 and 6 steps; three ideas, two rejected | `schemas/examples/hdd_demo/step_graph.json`, `build_ideas.json` |
| 16 hazard classes, five that end the job | [`.kiro/steering/safety-policy.md`](../.kiro/steering/safety-policy.md) |
| What is built, the stand-ins, what never ran, 29 parts | [`README.md`](../README.md) ("Status"); [`backend/README.md`](../backend/README.md) ("Not built yet") |
| The Nova run | [`docs/research/nova-run-2026-11-28/README.md`](research/nova-run-2026-11-28/README.md) |
| Generated assets and their labels | [`assets/ASSETS.md`](../assets/ASSETS.md) |
| The public host serves the demo drive | [`docs/decisions.md`](decisions.md), D19 |
