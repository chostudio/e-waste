---
inclusion: manual
---

# Demo video script

Reference this file with `#demo-script` when building anything the video shows. It is the shot list for the Kiroween video: ten shots, recorded in one sitting on the Mac, with every click and every spoken word fixed here. Where the "Demo script" section of `docs/demo-project.md` disagrees, this file wins. Rewritten on 2026-12-01.

## Rules the script follows

Quoted from the Kiroween 2026 rules (https://kiroween.devpost.com/rules; the quotes are kept in `docs/research/evidence/01-hackathon.json`):

- **Length:** the video "should be less than three (3) minutes. Judges are not required to watch beyond three minutes". This script ends at **2:50**.
- **Device:** it "should include footage that shows the Project functioning on the device for which it was built". No phone is available, so the web app is recorded in a phone-sized browser viewport on the Mac, and the narration never says "phone".
- **Content:** it "must not include third party trademarks, or copyrighted music or other material unless the Entrant has permission to use such material". See "Blur and credits".
- **Judging:** five "equally weighted criteria": Potential Impact ("a real problem for a real audience"), Technological Implementation ("How thoroughly and skillfully does the project use Kiro?"), Design ("a complete, coherent product experience"), Innovation/Idea ("How creative and novel is the concept"), and Presentation ("Does the video clearly demonstrate the project working end-to-end?"). The map is at the end.

## What the video may claim

The video shows four things, and the narration stays inside them:

1. The web app playing the recorded demo drive from the start screen to the 3D manual. Every agent answer in it is hand-written and replayed, and the screens carry "Recorded demo". Shot 2 says so once, in plain words.
2. The 3D manual: 29 parts, 16 steps, the "Explode" slider, parts built from a typed scene plan by a fixed Blender worker.
3. Two checks in code: the safety gate's rule table (`backend/agents/safety/rules.py`) and the fit check in millimetres (`blender/fit.py`).
4. Kiro: the steering files, the `ideator` spec and one hook firing (shot 9).

Outside these bounds, never say or show: a run on a visitor's own video, a public host, a phone, AR, a live model answer, the closed-world validator as running code (the `ideator` stage has no code on `main` as of 2026-12-01, `backend/README.md`, "Not built yet"), or Kiro building anything the Kiro session did not build.

## Narration

Short sentences of at most 15 words, at about 130 words per minute, so a shot holds at most seconds × 130 / 60 words. Read numbers the usual way ("2022" is "twenty twenty-two"). Total: **308 words in 170 seconds**, about 109 words per minute, which leaves room for the clicks.

## Shots

### 1. The problem · 0:00–0:12 (12 s)

- **Screen:** the app's start screen, scrolled to the top: the hero picture with its caption "Illustration made with an AI image model". Text added in the edit: "62 billion kg of e-waste in 2022 · 22.3% documented as recycled · Global E-waste Monitor 2024".
- **Click:** nothing.
- **Say:** "Old gadgets die in drawers. In 2022 the world made 62 billion kilograms of e-waste. Only about 22 percent was documented as recycled."
- **Words:** 23 (room for 26)

### 2. Who it is for, and what the demo is · 0:12–0:25 (13 s)

- **Screen:** the start screen: the title "Give a dead gadget a second life", the "Try the demo drive" button and the "Recorded demo" badge under it.
- **Click:** rest the pointer on the "Recorded demo" badge for 2 seconds while the second sentence is spoken, then click **Try the demo drive** (it reads "Starting..." while the job runs). If "Working on your device" appears, let it run.
- **Say:** "Our app is for makers and students with basic tools. This demo replays one recorded job. We wrote every agent answer in it by hand."
- **Words:** 25 (room for 28)

### 3. Step one: confirm the device · 0:25–0:47 (22 s)

- **Screen:** "Is this your device?", with the trail "1 Confirm · 2 Choose · 3 Build", the note "Recorded demo. This job replays a recorded run...", the cards "What we found" and "What we checked" ("Verdict: match with 70% confidence"), then "Your inventory (optional)".
- **Click:** scroll slowly down through "What we found" (the evidence lines) and "What we checked" ("Compared with reference photos", "Sources"). Click the bottom button **Next: send the inventory**; the page scrolls to "Your inventory (optional)". Click **Send this inventory**; the card shows "Sent.". Click the bottom button, which now reads **Yes, this is my device**.
- **Optional cut-away:** 5 seconds of the label clip `nhvasGWt4Ak` under the first two sentences, logo blurred, its credit on screen.
- **Say:** "Step one: is this your device? The screen shows the model number from the label, its evidence and its sources. I add what I own: a clock kit, two washers and a battery. No drill. Then I confirm the device."
- **Words:** 40 (room for 47)

### 4. Step two: choose a build · 0:47–1:09 (22 s)

- **Screen:** "What do you want to build?", with the lead "In the demo drive only the recorded choice can be built.", the tiers "Tier 0 · Parts only", "Tier 1 · Plus a few cheap extras" and "Tier 2 · Needs a tool you do not have", and the card "Ideas we turned down".
- **Click:** scroll down past the three tiers to "Ideas we turned down" and hold 3 seconds on its first line, "Needs a part that is not in your device or your inventory". Scroll back up to the Tier 1 card "Platter wall clock" with its "Recorded choice" badge. Click **Build this: Platter wall clock**.
- **Say:** "Step two: choose a build. Ideas may use only the drive's parts and what I own. Ideas that break this rule are listed with a reason. The speaker idea needs an amplifier board I do not have. I choose the wall clock."
- **Words:** 42 (room for 47)

### 5. Step three: the manual, taking it apart · 1:09–1:30 (21 s)

- **Screen:** the manual: the 3D drive fills the screen, the top bar shows "Exit", "Recorded demo" and "Whole device", and the bottom panel shows "16 steps", "Manual: Platter wall clock", **Back** and **Start**. Keep the panel at its low height for the whole shot, so only its header shows.
- **Click:** click **Start**: the header reads "Take it apart: step 1 of 16", "Find the hidden lid screw under the label", "Tool: spudger", and the spudger plays its pry. Drag on the model to turn it a quarter turn, then scroll to zoom in a little. Click **Next**: "Take it apart: step 2 of 16", "Undo the seven lid screws and lift off the lid", "Tool: Torx T8 · 7 screws". Let the lid lift off.
- **Optional cut-away:** 6 seconds of the teardown clip `RSPVUHy0hKQ` over the last sentence, any logo blurred, its credit on screen.
- **Say:** "Step three: the manual, in 3D. Ten steps take the drive apart. Six steps build the clock. Step one finds a lid screw hidden under the label. Each step names its tool and counts its screws."
- **Words:** 36 (room for 45)

### 6. Build steps and the exploded model · 1:30–1:50 (20 s)

- **Screen:** the manual, with the panel dragged up to about half the screen.
- **Click:** drag the panel's handle up to half. Under "Build it", click **15 Press on the hands at 12 o'clock**: the header reads "Build it: step 15 of 16", the hands go on, and the parts handled before show see-through. Click **Whole device** in the top bar. Drag the **Explode** slider slowly to the right, then back to the left.
- **Say:** "Build steps put each part in place. Parts I already handled turn see-through. The model has 29 parts. A fixed Blender worker built them from a typed scene plan. The slider pulls the model apart."
- **Words:** 35 (room for 43)

### 7. Safety is a gate in code · 1:50–2:08 (18 s)

- **Screen:** the code editor, then the terminal (commands under "Before you record").
- **Click:** in the editor, open `backend/agents/safety/rules.py` at `ROWS: dict[str, Row] = {` (line 45) and scroll slowly to its closing brace (line 73). Switch to the terminal, already in `backend/`, and run the shot 7 command. Hold on its output: `blocked [('cell_pack', 'damaged_lithium'), ('pcb', 'lead_solder')]`.
- **Say:** "Safety is a gate in code. This table has 16 hazard classes. Here it reads our example of a swollen power bank. The result is blocked: a disposal card, no manual."
- **Words:** 31 (room for 39)

### 8. The fit, in millimetres · 2:08–2:20 (12 s)

- **Screen:** the terminal, at the repository root.
- **Click:** run the shot 8 command. Hold on its last line: `worst 0.500 mm over 29 parts`.
- **Say:** "Code also checks the 3D fit in millimetres. No part cuts into another. The worst part sticks out half a millimetre."
- **Words:** 21 (room for 26)

### 9. Kiro · 2:20–2:37 (17 s) · record after the Kiro session

- **Needs to show:** the `ideator` spec's `requirements.md`, `design.md` and `tasks.md` in `.kiro/specs/ideator/`, and one hook firing (`spec-traceability`, on saving a spec file). If that folder does not exist on the day, skip this shot; the video then ends at 2:33.
- **Screen:** the Kiro IDE on this repository, with the explorer open on `.kiro/`.
- **Click:** click `.kiro/steering/` so its files show (2 seconds). Open `.kiro/specs/ideator/requirements.md`, then `design.md`, then `tasks.md`, about 3 seconds each, with one scroll in each. In `requirements.md`, type a space at the end of any line and press Command-S. Hold on the hook's output ("Spec traceability: every acceptance criterion is covered.", or the ids it lists as uncovered). After the take, delete the space and save again.
- **Say:** "Kiro steering files hold our product, safety and contract rules. The idea stage has a spec: requirements, design and tasks. On save, a hook lists requirements no task or design covers."
- **Words:** 31 (room for 36)

### 10. Close · 2:37–2:50 (13 s)

- **Screen:** the manual, panel at half, showing the finished clock in 3D. Optional instead: 4 to 6 seconds of the rendered teardown film, captioned "Rendered from our own model". Last 2 seconds: a title card "e-waste · Kiroween 2026 · Resurrection".
- **Click:** under "Build it", click **16 Add a battery, set the time and hang it**, and let it play.
- **Say:** "Today the demo is one recorded drive. Next, your own device. Reuse first, then a certified recycler. A dead drive, back as a clock."
- **Words:** 24 (room for 28)

## Before you record

1. **Power.** Plug the Mac into its charger: two dev servers, Kiro and screen recording run together.
2. **Kiro.** Finish the Kiro session for the `ideator` spec and commit `.kiro/specs/ideator/`. Open Kiro on this repository with its hooks on.
3. **API.** In `backend/`: `uv sync`, then the two `CELERY_TASK_ALWAYS_EAGER=1` commands (migrate, then runserver) under "Run it" in `backend/README.md`. No Postgres, Redis, storage or Blender is needed: the demo job uses the baked model in `fixtures/demo/model/`.
4. **Web client.** In `web/`: `npm ci`, then `npx vite`, with `VITE_LIVE_UPLOADS` unset, so the start screen offers the demo drive only. Open the local address Vite prints.
5. **The job.** Each take starts a new demo job with **Try the demo drive** (`POST /api/jobs/demo`). Between takes click **Exit** on the manual; if the start screen does not come back clean, open a new tab (the job is kept per tab) and set the device size again.
6. **Window.** Chrome, DevTools open (Option-Command-I) and undocked into its own window, the device toolbar on (Shift-Command-M), Dimensions "iPhone 14 Pro Max" (430 × 932) or a custom device of that size, zoom 100%. Record with Shift-Command-5, "Record Selected Portion" drawn tight around the 430 × 932 viewport, "Show Mouse Clicks" on. Do Not Disturb on, bookmarks bar hidden. The editor and terminal for shots 7 and 8 use a font of 18 pt or more.
7. **Commands, typed into the shell history before recording** (outputs checked on 2026-12-01):
   - Shot 7, in `backend/`: `uv run --no-project --python 3.12 python -c 'import json; from agents.safety import rules; r = rules.evaluate(json.load(open("../schemas/examples/swollen_power_bank/parts_list.json"))); print(r["job_outcome"], [(f["target"], f["hazard_class"]) for f in r["findings"]])'`
   - Shot 8, at the repository root: `uv run --no-project --python 3.12 python blender/fit.py schemas/examples/hdd_demo/scene_plan.json 147 101.6 26.1`
8. **Footage.** Trim the optional clips to 5 to 8 seconds each, blur their logos, and put the rendered film beside them if it exists.
9. **Rehearse.** Run the whole click path twice. Read each shot's "Say" aloud against a timer. Practise the panel drag and the **Explode** slider (shot 6) and the save in Kiro (shot 9).
10. **Record.** Screen first, one take per shot; then the voice, one take per shot; cut each shot to its time range. No music, or only a track whose licence allows it.

## Blur and credits

- **Blur**, unless the hackathon manager allows it in writing: the brand name "Western Digital" wherever shot 3 shows it (the line under "What we found", the evidence line about frame 3, the "Product" row and source S1 under "What we checked"), and every logo in both YouTube clips. The model number stays.
- **Credit on screen** during each cut-away, and the full line in the YouTube description (CC BY asks for title, author, source, licence and a note of changes):
  - On screen: "Footage: Tek4You, YouTube, CC BY". Description: "Hard Disk Drive Teardown ASMR Part 2 | No Talking, No Music" by Tek4You, https://www.youtube.com/watch?v=RSPVUHy0hKQ, licensed under Creative Commons Attribution (CC BY). Trimmed and blurred by us.
  - On screen: "Footage: Chris Tech & Games, YouTube, CC BY". Description: "Western Digital Caviar Blue WD5000AAKX 500GB 7200RPM HDD Spinup" by Chris Tech & Games, https://www.youtube.com/watch?v=nhvasGWt4Ak, licensed under Creative Commons Attribution (CC BY). Trimmed and blurred by us.
  - The rendered film: "Rendered from our own model".
  - Description: "The start screen picture and the two tool models in the 3D manual are AI-generated."

## Criteria map

| Criterion (20% each) | Shots |
|---|---|
| Potential Impact | 1, 2, 7, 10 |
| Technological Implementation (Kiro use) | 9; the checks in code, 7 and 8 |
| Design | 3, 4, 5, 6 |
| Innovation/Idea | 4 (ideas from the device's own parts, the turned-down idea and its reason), 6 (typed scene plan, fixed Blender worker) |
| Presentation | 1, 2 and 10 (problem, audience, why it matters); 2 to 6 (the app end to end) |
