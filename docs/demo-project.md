# Demo project: dead hard drive → platter wall clock

## Why this device

| Criterion | 3.5" HDD |
|---|---|
| Easy to identify | Big printed label with brand and model number, so the Detector can show it reading the text |
| Real blueprints exist | iFixit HDD teardown guides; specs on the manufacturer's site |
| Easy to model in 3D | Mostly simple shapes: base casting, lid, a 95 mm disc, the head arm, two magnets, a PCB |
| Short manual | About 8 teardown steps and 6 build steps |
| Cheap build | One extra part: a quartz clock movement kit (about $5 to $10) |
| Low risk | No batteries and no mains power. The only hazards are strong magnets (pinch) and sharp edges |
| Halloween angle | A dead drive, resurrected; spooky hands are an optional extra |
| Easy to find | Anyone with an old desktop has one, and they cost almost nothing at e-waste centres |

Backups if an HDD isn't available: a **PC case fan → USB desk fan** (needs one USB cable, no tools beyond wire strippers), or a **ball/optical mouse → keychain or fridge magnet**.

## What each agent should produce

**Detector:** "Western Digital WD5000AAKX, 3.5in SATA HDD, 0.9", citing the label frame.

**Researcher:** a match. It confirms the label layout and the SATA connector position against the official product photos.

**Teardown (parts list, simplified):**

| id | Part | Reuse |
|---|---|---|
| `lid` | Aluminium top cover | Clock backplate (Tier 2) |
| `platter_1` | 95 mm aluminium platter, 25 mm centre hole | **Clock face** |
| `platter_clamp` | Spindle clamp ring | Decorative bezel |
| `head_arm` | Actuator arm and heads | Display piece / clock hand (as a joke) |
| `vcm_magnets` ×2 | Neodymium voice-coil magnets on steel plates | Fridge or tool magnets |
| `pcb` | Controller board | Decor only |
| `base` | Base casting with spindle motor | Desk-stand version (Tier 2) |

Tools: Torx T8 (lid), smaller Torx (often T6) for the internals, spudger. Hazard: the magnets snap together hard (pinch).

**Ideator (one idea per tier):**

- **Tier 0, parts only:** the platter becomes a mirror or coaster, and the magnets become fridge magnets.
- **Tier 1, + clock movement kit:** a **platter wall clock**. ← the demo pick
- **Tier 2, + drill:** the same clock, but mounted on the lid as a brushed backplate, or kept in the base casting as a desk clock.

## Manual

### Teardown

1. Peel back the label at the centre to find the hidden screw. *(This step shows off grounded research: it is a real WD quirk.)*
2. Remove the lid screws (T8).
3. Lift the lid off.
4. Remove the top voice-coil magnet. ⚠ pinch
5. Unscrew the actuator pivot and lift out the head arm.
6. Remove the bottom magnet. ⚠ pinch
7. Remove the platter clamp screws.
8. Lift out the platter by its edges. Keep it face-up so it doesn't scratch.

### Build

1. Wipe the platter. Fingerprints show up on a mirror finish.
2. Test-fit the clock movement's shaft through the 25 mm centre hole.
3. Centre the shaft. A shaft is far narrower than 25 mm, so sandwich the platter between two large fender washers, or use a printed centring ring.
4. Fit the movement's hex nut over the front washer.
5. Press on the hour hand, then the minute hand, then the second hand, aligned at 12.
6. Put in an AA battery, set the time, and hang it from the movement's hook.

The shaft diameter and thread vary between clock kits. The Manual agent should read the kit size from the user's inventory, not assume one.

## 3D scene plan

- Parametric parts in Blender: base, lid, platter, clamp, arm, magnets, PCB. Imported from an asset library: a screwdriver and the clock movement.
- Teardown clips move parts upward or outward along their `access_path`. The screwdriver spins in place for the unscrew steps.
- The build clips run in reverse, LEGO style: each part drops into place, and the parts placed earlier are ghosted.
- **Pre-bake `hdd_clock.glb` and `hdd_clock.usdz` before the demo.** Then the live run can show the pipeline producing the manual, while the viewer loads in a second instead of waiting minutes for generation.

## Demo script (about 3 minutes)

1. **0:00** Film a real drive on a phone for about 10 seconds, making sure the label is visible.
2. **0:15** Watch the progress stream: frames extracted → "WD5000AAKX" detected → verified.
3. **0:40** Tap **Confirm**.
4. **0:50** The parts list appears, with an iFixit source link and a magnet warning.
5. **1:10** Ideation chat: "I've got a clock kit, no drill." The Ideator narrows to the Tier 1 platter clock.
6. **1:40** Choose the clock. The manual and 3D viewer load.
7. **1:50** Orbit and pinch-zoom. Tap teardown step 1 to show the hidden screw under the label. Tap build step 5 to show the hands going on.
8. **2:25** Tap **View in AR** to put the exploded drive on the table next to the real one.
9. **2:45** Hold up a finished physical clock that was made beforehand.
