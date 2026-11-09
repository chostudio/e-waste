# Demo project: dead hard drive → platter wall clock

The device for the Kiroween video and for the judges' replay run. Numbers in brackets point at the research reports in `docs/research/` (for example [05] is `docs/research/05-teardown-data.md`), and D1–D10 are the accepted decisions in `docs/research/README.md`. The shot list is owned by `.kiro/steering/demo-script.md`; the "Demo script" section below must keep the same timings.

## Why this device

| Criterion | 3.5" HDD |
|---|---|
| Easy to identify | A printed label with brand and model number and no e-label, which suits the high-precision detection path [04]. The Detector can show itself reading the text. |
| Sourced teardown data, at family level | No iFixit guide covers this exact model, so the PartsList records `source_match: "family"` [05]. Searching `WD5000AAKX` finds only a sibling model's page (WD2500AAKX), which has zero guides (inference) [05]. Two community guides cover the product family: guide 159818 ("WD Blue Hard Drive Teardown") and guide 168938 ("How To Open A Desktop Hard Drive"). Community guides are probably not reviewed by iFixit staff (unverified) [05]. The drive has no FCC ID (Supplier's Declaration of Conformity), so there is no FCC lookup (D10). |
| Easy to model in 3D | Mostly simple shapes: base casting, lid, platter, clamp, head arm, magnets, PCB. The outer envelope comes from SFF-8301. The platter size (about 95 mm with a 25 mm hole) has no strong source, and no public sizes were found for the clamp, magnets, arm or PCB [12]. The head parking ramp and the head contact block are also marked `measure` in `templates/dimensions/hdd_35.json`, though no source was searched for them. Measure the demo drive once and replace every `measure` value in that file. |
| Short manual | 10 teardown steps for a full salvage (5 of them are on the platter's own path) and 6 build steps. |
| Cheap build | Tier 1 adds three bought extras, the Tier 1 maximum: a quartz clock movement kit (its hands come with it), two large fender washers to clamp the platter centred on its shaft, and an AA battery. The BuildIdeas example estimates them at $8, $1 and $0.50 (`extras[].est_cost_usd`), with no source. |
| Low risk, not zero risk | No battery and no mains power inside, so the safety gate lets it through with notes and warnings [10]. The hazards are: strong magnets that pinch while you remove them; sharp edges on the head tips; **the old drive's data, which stays on the platter** [10]; and **loose magnets from the Tier 0 idea, which children can swallow** (keep them 15 cm (6 in) from medical implants too) [10]. |
| Halloween angle | A dead drive, resurrected; spooky hands are an optional extra. |
| Easy to find | Anyone with an old desktop has one, and they cost almost nothing at e-waste centres. |

## What each stage should produce

Contract examples for this device are in `schemas/examples/hdd_demo/`, one per stage: `detection_result.json`, `verified_product.json`, `parts_list.json`, `safety_report.json`, `user_inventory.json`, `build_ideas.json`, `chosen_build.json`, `step_graph.json`, `scene_plan.json` and `model_manifest.json`.

**Detector.** One candidate: Western Digital `WD5000AAKX`, category "3.5in SATA hard drive". Its evidence cites the label text in frames 3 and 4 and in a label crop, the SATA connectors in frame 6 and the drive's shape in frame 1. It reports one identifier, the model number, read in frames 3 and 4 with `ocr_agrees: true`, and gives no confidence number of its own (`.kiro/steering/contracts.md`, "Confidence"). The serial number printed on the same label stays out of search queries and stored artifacts (inference) [04].

**Researcher.** Verdict `match` for that candidate. The rule is to find the official product page and at least two reference images, then check four features: label layout, connectors, logo position and shape [04]. In the example, the manufacturer page (S1) is named but no lookup result from it is recorded, and the two reference images come from a retailer listing (S2). Three features match; logo position is `unclear`, because glare covers the logo corner in every frame.

Code, not the model, then computes `VerifiedProduct.confidence` from `confidence_basis`: +0.5 when OCR and the model agree on the model string, +0.3 when a lookup validates an identifier, +0.2 when three of the four features match, and −0.4 for a conflicting identifier. The UI acts on the result [04]:

- at 0.8 or more, the Confirm screen shows a single candidate;
- from 0.5 to 0.8, the user picks the product from a top-3 list;
- below 0.5, the app asks for a still photo of the label or a typed model number.

The example earns `ocr_model_agree` and `visual_features_match`, so its confidence is **0.7**. No lookup validated an identifier: the drive has no FCC ID, no UPC was scanned, and no manufacturer-page result is recorded. So the demo drive lands on the top-3 list. The example DetectionResult holds only one candidate, so that list shows one row.

**Teardown.** The PartsList in `schemas/examples/hdd_demo/parts_list.json`, simplified here:

| id | Part | Source | Reuse |
|---|---|---|---|
| `pcb` | Controller PCB | S1 step 2 | Decor only |
| `lid` | Top cover | S1 step 4 | Clock backplate (Tier 2) |
| `head_dock` | Head parking ramp | S1 step 6 | none |
| `vcm_top_plate` | Upper magnet plate | S1 step 7 (inference) | Fridge magnet |
| `head_flex_block` | Head contact block | S1 step 9 | none |
| `platter_clamp` | Platter clamp | S1 step 10 | Decorative bezel |
| `platter_1` | Platter (platter count for this model unverified) | S1 step 11 (inference) | **Clock face**, mirror |
| `head_arm` | Actuator arm and heads | S1 step 12 | Display piece |
| `vcm_magnet_bottom` | Lower voice-coil magnet | S1 step 14 | Fridge magnet |
| `spindle_motor` | Spindle motor | T1, the category template | Turntable, but only with a driver board |
| `base` | Base casting | T1, the category template | Paperweight, desk clock stand |

- **Sources.** S1 is iFixit guide 159818 and S2 is guide 168938, both community guides under CC BY-NC-SA 3.0; S3 is a Make: article on salvaging the magnets; T1 is the category template `templates/categories/hdd_35.json`. The viewer shows an attribution card with links to the guides and the article. Our fixtures and manual text use our own words and never store iFixit text [05].
- **Fasteners.** The lid has 7 Torx T8 screws: 6 around the edge and 1 under the label (S1, S2). The PCB has 4 screws, the upper magnet plate 2, the head contact block 2 and the platter clamp 3. Their sizes are unverified.
- **Tools.** A Torx T8 for the lid (S2 names a size 8 Torx). Smaller Torx bits for the inside: the PartsList lists T6 and T4, but the internal sizes are unverified, so the inventory and the StepGraph say "small Torx set". A spudger.

**Safety gate.** The job outcome is `proceed`, with five notes and two warnings (`schemas/examples/hdd_demo/safety_report.json`). Every finding has `origin: "rule"`: each one matches a hazard that the category template lists, so the model adds none here.

- `data_bearing_media` (note) on the whole drive: if it still works, wipe it with a disk-wipe program before the teardown, because deleting files or a quick format leaves the data readable.
- `data_bearing_media` (note) on the platter: treat it as still holding the old drive's files.
- `magnets_sharp_glass` (note) on both magnet parts: they pinch as they snap onto steel.
- `loose_magnets` (warn) on both magnet parts, because the Tier 0 idea turns them into loose fridge magnets.
- `magnets_sharp_glass` (note) on the head arm: its thin head tips have sharp edges.

No part is forbidden. The rules are in `.kiro/steering/safety-policy.md`, and the HDD row of `docs/kiro-inputs/safety-gate.md` expects the same findings.

**Ideator.** One idea per tier. The user's inventory (`schemas/examples/hdd_demo/user_inventory.json`) declares the clock movement (`inv_clock_movement`), the kit's hands (`inv_clock_hands`), two large fender washers (`inv_fender_washers`) and a new AA battery (`inv_aa_battery`). Its tools are a Torx T8, a small Torx set and a spudger, and its one constraint is "no drill".

- **Tier 0, parts only** (`idea_1`): a platter mirror and magnet set. The platter becomes a small round mirror and the two magnets become fridge magnets. The idea carries the loose-magnet warning and the data notes.
- **Tier 1, three bought extras** (`idea_2`): a **platter wall clock**, with the clock kit, the two washers and the AA battery. The hands came with the kit, so `parts_used` lists them as a free item the user already owns, not as an extra (invariant 2 in `.kiro/steering/contracts.md`). It needs no drill. This is the demo pick (`chosen_build.json`).
- **Tier 2, needs a drill** (`idea_3`): the same clock mounted on the drilled lid, so the brushed aluminium frames the mirror. It names a drill with a 10 mm bit, which the user lacks.
- **Rejected, each with its reason.** A Bluetooth speaker in the drive shell needs a speaker driver and an amplifier board, which are in neither the PartsList nor the inventory, so it is rejected as `unknown_part`. This closed-world rejection is the one the video shows live. A backlit platter clock with an LED ring is rejected as `too_many_extras`: it needs five bought extras (clock kit, washers, battery, LED ring, USB cable), and Tier 1 allows three. The rejection is the main differentiator, so the video has to show it [03].

## Manual

The manual opens with the disclaimer pattern from [10] §4. Each warning is one imperative sentence on the step where it applies. The step titles and warnings below follow `schemas/examples/hdd_demo/step_graph.json`.

**Before you start.** If the drive still works, overwrite the whole drive with a disk-wipe program before you take it apart; deleting files or a quick format leaves the data readable. A dead drive can't be wiped, so its data stays on the platter: use a drive whose data you don't mind hanging on a wall.

### Teardown

The numbering matches the StepGraph and manifest examples (`schemas/examples/hdd_demo/step_graph.json`, `model_manifest.json`). It follows guide S1 with one change: S1 takes the controller board off at its step 2, but no other step depends on the board, so the examples move it to the end, after the clock's path. The platter comes out before the head arm, as in S1 [05].

1. **Find the hidden lid screw under the label** (spudger; S2 steps 1–2). Press along the label until you feel a dip, then peel back just that part: desktop drives may hide one lid screw there. *Warning: if the drive still works, overwrite the whole drive with a disk-wipe program before you take it apart; deleting files or a quick format leaves the data readable.* *This step shows grounded research: the cited guide documents the quirk, and the demo taps it.*
2. **Undo the seven lid screws and lift off the lid** (Torx T8; S1 step 4, S2 steps 1–2): six around the edge and the one under the label.
3. **Lift out the head parking ramp** (small Torx set, if a screw holds it; S1 step 6). *Warning: hold the arm by its thick body, not by the thin head tips, which have sharp edges.*
4. **Remove the upper magnet plate** (2 screws, small Torx set; S1 step 7). *Warning: keep your fingers out of the gap as the magnet comes free, because it snaps onto nearby steel hard enough to pinch. Warning: keep the salvaged magnets away from children, and 15 cm (6 in) from medical implants.*
5. **Unscrew the head contact block** (2 screws; S1 step 9). Its ribbon cable still ties it to the head arm, so let it hang.
6. **Unscrew the platter clamp** (3 screws; S1 step 10).
7. **Lift out the platter by its edges** and lay it face-up on a soft cloth so it doesn't scratch (S1 step 11). *Warning: treat this platter as still holding the old drive's files, unless you overwrote the whole drive before you took it apart. Warning: hold the arm by its thick body, not by the thin head tips, which have sharp edges.*
8. **Lift out the head arm** (S1 step 12). The head contact block comes with it on its cable. If the arm won't come free, leave it and the lower magnet in the drive: the clock needs neither. *Warning: hold the arm by its thick body, not by the thin head tips, which have sharp edges.*
9. **Pry up the lower magnet** (spudger; S1 step 14). *Warning: keep your fingers out of the gap as the magnet comes free, because it snaps onto nearby steel hard enough to pinch. Warning: keep the salvaged magnets away from children, and 15 cm (6 in) from medical implants.*
10. **Remove the controller board.** Turn the drive over, undo its 4 screws and lift the board away (S1 step 2). *Warning: if the drive still works, overwrite the whole drive with a disk-wipe program before you take it apart; deleting files or a quick format leaves the data readable.*

Only steps 1, 2, 3, 6 and 7 are on the platter's path: its `access_path` is lid → head parking ramp → clamp, and step 7 lifts the platter itself. The other steps salvage the rest: the magnets for the Tier 0 idea (the head contact block and the head arm come out on the way to the lower magnet), and the PCB as decoration. The Manual spec (`docs/kiro-inputs/manual.md`) writes the full salvage, so the StepGraph example keeps all ten steps; the video can still skip from step 7 to the build.

### Build

Every build step except step 5 repeats the platter's data warning from teardown step 7, as the StepGraph example does.

1. **Wipe the platter clean** with a dry microfibre cloth, in straight lines from the centre out. From now on, hold it only by the edges.
2. **Test-fit the movement's shaft in the centre hole.** Check the kit's spec first: an M8 shaft thread, and dials up to 6 mm thick. Push the shaft through the platter's 25 mm hole from the back. The shaft is much thinner than the hole, so the platter slides around on it.
3. **Sandwich the platter between the two washers**: one washer on the shaft, then the platter, then the second washer from the front. Washer, platter and washer come to about 4.3 mm (1.5 + 1.27 + 1.5), inside the kit's 6 mm limit.
4. **Centre the platter and fit the hex nut.** Thread the kit's nut on finger-tight, centre the platter on the shaft and turn the hanger to the top, then tighten the nut by hand.
5. **Press on the hands at 12 o'clock**: hour, then minute, then second.
6. **Add a battery, set the time and hang it.** Put in the new AA cell, set the time with the knob on the back, and hang the clock from the movement's hanger.

The kit numbers come from the example inventory (`UserInventory.extras[].spec`). A typical kit has an M8 shaft and takes dials up to about 6 mm [12], but kits vary in shaft diameter and thread, so the Manual reads the size from the spec and never assumes one. Whatever centres the platter on the shaft must be in the user's inventory as well (something they have or will buy), next to the clock kit. Under the closed-world rule the validator rejects an idea that relies on anything else.

## 3D scene plan

- **Contract.** The Modeler writes a typed ScenePlan (`schemas/scene_plan.schema.json`); the example for the drive plus the clock is `schemas/examples/hdd_demo/scene_plan.json`. A fixed bpy worker turns it into:
  - one static GLB with one named node per part id;
  - an exploded GLB and an exploded USDZ, the same static exploded pose for Android Scene Viewer and iOS AR Quick Look (`exploded_glb_key`, `usdz_key`);
  - a manifest (`schemas/model_manifest.schema.json`). The example is `schemas/examples/hdd_demo/model_manifest.json`; the bpy spike's own output, for the drive only, is `spikes/viewer/public/manifest.json`;
  - a Cycles CPU thumbnail.

  The model writes no Blender code, and MCP for Blender is not used in the cloud (D2, D3) [06].
- **Coordinates.** Millimetres, Z up. The drive's bottom face (the controller board) sits on z = 0 and the drive is centred on X and Y, so every drive part lies inside the 147 × 101.6 × 26.1 mm envelope in `VerifiedProduct.product.dimensions_mm`. Tools and build extras rest on the bench, outside the drive's footprint.
- **Parts.** The example ScenePlan has 17 parts, and the manifest lists each one once:
  - 11 drive parts, parametric primitives sized from `templates/dimensions/hdd_35.json`: base casting, spindle motor, lid, head parking ramp (`head_dock`), upper magnet plate, head arm, head contact block (`head_flex_block`, parented to the arm so it follows the arm out), platter clamp, platter, lower magnet and PCB. The base casting and the spindle motor are static context: no step moves them, and their explode vectors are zero. The bpy spike built 9 of these parts (`spikes/README.md`); the head parking ramp and the head contact block were added later.
  - 4 build extras on the bench, named by their inventory ids. The clock movement is a 56 × 56 × 16 mm box, the size of a typical kit, and the user's kit spec takes precedence [06][12]. The hands are one 55 mm box that stands for all three. The two washers are drawn as one ring 4.27 mm thick that stands for the washer, platter, washer sandwich, so from build step 3 it overlaps the platter on purpose (the `scene_note` in `templates/dimensions/hdd_35.json`). The AA battery is a cylinder.
  - 2 tools from the asset cache. The Torx driver is Poly Haven's CC0 screwdriver with a parametric T8 tip, because no CC0 Torx driver was found. The only spudger model found is CC BY on Sketchfab, so the manifest's `attribution` credits it [12].
- **Runtime animation.** The viewer reads the manifest and animates each step at runtime. To play step k, it snaps every part to its pose after step k−1, then plays step k once and holds the last frame [06].
  - Teardown steps move a part along its removal direction (`anim.vector_mm`). Step 1 moves nothing (`type: "none"`) and plays only its tool animation.
  - Build steps run the other way, LEGO style: each one carries its part to its place on the clock in one straight line. Build step 4 instead turns the movement 20° so its hanger points up.
  - Parts from earlier steps are ghosted at 30% opacity.
  - The exploded view offsets each part by its explode vector times the slider value.
  - Each step has a camera preset (`cameras` in the manifest).
  - The tool animation follows each step's `anim.tool_anim`: `screwdriver_spin` on teardown steps 2, 4, 5, 6 and 10; `spudger_pry` on step 1, the label peel, and on step 9, the lower magnet; `none` on steps 3, 7 and 8. Build steps play no tool animation.

  The viewer spike (`spikes/README.md`) shows teardown step playback, ghosting, the outline on the moving part, the explode slider and camera presets working in desktop Chrome, on its 9 parts and 7 teardown steps. Build-step playback, tool animations and the iPhone Safari and Android phone tests are still open.
- **AR.** **View in AR** opens the static exploded model: the exploded USDZ through a `rel="ar"` link for AR Quick Look on iOS, or the exploded GLB through Scene Viewer on Android. AR has no per-step clips: Scene Viewer plays only the first animation, and one USDZ holds only one timeline (D4) [06][07]. Open it from Safari, because Quick Look fails in in-app browsers [07].
- **Pre-bake.** Bake the demo scene (the drive plus the clock) before filming, and keep its static GLB, exploded GLB and exploded USDZ with the demo fixtures, as requirement 5 in `docs/kiro-inputs/modeler.md` asks. Then neither the video nor the judges' run waits on Blender. The spike's output, which covers the drive only, is in `spikes/viewer/public/`.
- **Fallback.** If 3D on the phone fails the week-1 test, render one MP4 per step. Keep the step sheet and the static AR link [07].

## Demo script (under 3:00, aim for 2:30)

Same timings and shots as `.kiro/steering/demo-script.md`, with the details for this device.

| Time | Shot | Details for the HDD demo |
|---|---|---|
| 0:00 | A dead hard drive on a desk; the browser camera films it for 10 seconds | Hold the label still for about 2 seconds so one frame is free of glare (inference) [04]. |
| 0:12 | Progress list: frames, OCR, detected model, verified | Identification is a commodity (FixBot, Lens), so keep it short. Detection and Confirm get about 20 seconds (0:12–0:30). The old script spent 0:00–0:50 on filming, detection and confirmation [03]. |
| 0:25 | Tap **Confirm** | Human decision 1. The fixture's confidence is 0.7 (OCR and model agree, +0.5; three of four features match, +0.2; no lookup validated an identifier). That is below 0.8, so the user picks the drive from a top-3 list, then taps **Confirm**. The fixture has one candidate, so the list shows one row. |
| 0:30 | Parts list with source links and a magnet warning | Family-level sources S1 and S2 with the attribution card. The magnet notes and warnings, plus the data notes on the drive and the platter. |
| 0:50 | Ideation chat: "I have a clock kit, no drill." One idea is rejected live with its reason | The fixture's closed-world rejection, the Bluetooth speaker in the drive shell, appears under its reason (`unknown_part`). The Tier 1 clock is offered. The spoken line stays as in the steering file. The ChosenBuild example's note also mentions the two washers, and the fixture's inventory lists them, the kit's hands and the AA battery. |
| 1:20 | Choose the platter clock | Human decision 2. |
| 1:30 | 3D viewer: orbit, pinch, tap teardown step 1 (hidden screw under the label), then a build step with ghosting | Teardown step 1 is the label step above: the lid stays put and the spudger plays its pry animation. For the build, use step 5 (hands going on), with the platter, washers and movement ghosted. |
| 2:00 | **View in AR**: the exploded drive on the table beside the real one | The static exploded model, not a step clip. |
| 2:10 | A second device is blocked (for example a swollen battery pack) and gets the disposal card | Its contract examples, ending in the disposal card, are in `schemas/examples/swollen_power_bank/`. The card shows why the job stopped, what to do now, what not to do, drop-off options and the manufacturer contact. Do not charge the pack; keep it isolated while filming. |
| 2:20 | The finished physical clock on the wall | Made beforehand, from a drive whose data doesn't matter. Wrap up by about 2:30. |

**Filming rules.**

- **Length.** Under 3:00, aiming for 2:30. Public on YouTube [01].
- **Phone.** Film in Safari on the target phone. The rules ask for the project on the device it was built for [01], and AR Quick Look does not open from in-app browsers [07].
- **Trademarks.** The video must show no third-party trademarks [01]. Blur the WD logo in the edit unless the hackathon manager allows it (D9).
  - The brand name also appears as text on the detection result and the Confirm card. Include that in the same question to the manager (inference).
- **Music.** No copyrighted music unless it is permitted [01].
- **What to film.** Only the devices: keep faces, mail and screens out of frame [10].
- **Replay.** The live run uses replay fixtures and the pre-baked model, so the video still works when Bedrock or the network fails on the day. The fixtures hold our own teardown photos and wording, never iFixit text [05].

## Backup devices

Use these if the HDD run fails or a drive isn't available. Each needs its own replay fixture; its contract examples are the starting point.

- **PC case fan → USB desk fan** (`schemas/examples/pc_fan/`). An unbranded 120 mm, 12 V, 3-pin case fan whose hub sticker gives only voltage and current. Detection is weaker on case fans, which are often rebrands (inference) [04]. Here the Detector returns two category-level candidates (120 mm and 140 mm, because no frame shows a scale), and the Researcher's verdict is `ambiguous` with confidence 0. Below 0.5 the client asks for a still photo of the label or a typed model number (`docs/kiro-inputs/web-client.md`, requirement 4), and neither settles the size, because the hub label names no model. Both candidate categories match the same template alias ("pc case fan"), so no template pick is needed. The example's `hint` suggests asking the user to measure one edge of the frame (120 or 140 mm) at the confirm step, but no client, researcher or orchestrator requirement defines such a prompt, and the schema describes `hint` as input for the Detector retry. Treat the measure prompt as a proposal for the lead, not as a specified step. The teardown runs from the category template `templates/categories/pc_fan.json` (`source_match: "template"`). The safety gate proceeds with one note that the model found, not a rule (`origin: "model"`): keep your fingers clear of the blades while the fan is plugged in. The ideas are a blow-spin pinwheel (Tier 0), the chosen USB desk fan with one sacrificial USB cable from the inventory, wire strippers and electrical tape (Tier 1), and a soldered version that needs a soldering iron (Tier 2). A full-speed fan on the PC's power supply is rejected as `unknown_part`. The manual has 6 teardown steps and 6 build steps; the first teardown step warns the user to pull the PC's power cord out of the wall and leave the power supply closed.
- **Bluetooth speaker → USB desk speaker** (`schemas/examples/bluetooth_speaker/`). An unbranded portable speaker that no longer turns on. Its base sticker carries only ratings, so the run is category level (`ambiguous`, confidence 0) and uses the template `templates/categories/bluetooth_speaker.json`. It holds an intact lithium-ion cell, so the gate proceeds but marks the battery `lithium_cell` → `warn_constrain` and lists it in `forbidden_parts`: plastic tools, then tape and bag it for hazardous-waste collection. The driver's magnet gets a `loose_magnets` warning and the main board a lead-solder note. The ideas are a magnetic screw tray (Tier 0), the chosen USB desk speaker with three bought extras: an amplifier board, a USB power lead and an audio cable (Tier 1), and the same speaker with an outside volume knob, which needs a drill (Tier 2). Two ideas are rejected: one powered by the salvaged cell (`powered_by_salvaged_cell`) and a power bank built from it (`forbidden_part`). The manual has 9 teardown steps and 11 build steps, and the build needs soldering. A swollen battery ends the job with the disposal card instead (`.kiro/steering/safety-policy.md`).
- **Mouse.** The research plan (`docs/research/README.md`, Nov 23–27 row) names a mouse as the second backup, next to the PC fan. This page adds the Bluetooth speaker beside it; if the team drops the mouse, update that row. `templates/categories/wireless_mouse.json` is its category template, and it has no contract examples yet.

Contract examples now cover four scenarios: the HDD (`schemas/examples/hdd_demo/`), the blocked device for the 2:10 shot (`schemas/examples/swollen_power_bank/`), the Bluetooth speaker (`schemas/examples/bluetooth_speaker/`) and the PC fan (`schemas/examples/pc_fan/`).
