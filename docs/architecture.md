# Architecture

## Design principles

- **Every agent hands off typed JSON.** Agents never pass free text to each other. Each handoff is a schema-validated artifact stored on the job, so any stage can be re-run, inspected, or replayed on its own.
- **People make the two judgment calls.** The pipeline asks the user to confirm the product and to choose the build. The agents do the rest.
- **Ground claims in sources.** The Researcher and Teardown agents attach a source URL to every fact. When the Ideator suggests builds, it may only use parts that appear in the parts list or in the user's declared inventory.
- **Safety is a gate, not a footnote.** Lithium cells, large capacitors, CRTs, microwave transformers, and anything that runs on mains power get flagged before ideation starts. Some of them block the job (see below).
- **The demo must not depend on a slow call.** A 3D generation can take minutes. Every 3D asset has a cached or pre-baked fallback.

## Components

| Component | Choice | Notes |
|---|---|---|
| Mobile app | React Native (Expo) + TypeScript | `expo-camera` for recording; uploads go straight to the object store through a presigned URL |
| 3D viewer | `@react-three/fiber/native` + `drei` on `expo-gl` | `useGLTF`, and `useAnimations` for each step's clip; touch orbit and pinch-zoom |
| AR (iOS) | AR Quick Look | Opens the `.usdz` copy in Apple's built-in viewer, with no native code |
| API | Django + Django REST Framework | Presigned uploads, job CRUD, Django admin for inspecting jobs and artifacts |
| Progress stream | Django Channels (WebSocket, Redis channel layer) | Pushes each state change to the client |
| Orchestrator | `Job` and `Artifact` models with a status field, and Celery tasks per stage (Redis broker) | Each stage task validates its input artifact, runs the agent, writes the output artifact, and enqueues the next stage |
| Media worker | ffmpeg plus a sharpness filter | Pulls about 8 to 12 sharp keyframes, plus crops of anything that looks like a label |
| Agents | Claude via the Anthropic SDK with tool use | Sonnet for Detector, Researcher, Teardown; Opus for Ideator and Manual; Haiku for frame triage |
| 3D | Blender in a headless worker job, driven through a narrow MCP tool adapter around Blender's Python API | Isolated OpenShift Job; exports `.glb` with one named animation per step and `.usdz` for iOS AR |
| Storage | Postgres + S3-compatible object store | Video, frames, artifacts, `.glb` |

## Job state machine

```mermaid
stateDiagram-v2
    [*] --> uploaded
    uploaded --> extracting_frames
    extracting_frames --> detecting
    detecting --> researching
    researching --> detecting: mismatch (retry ≤ 2, with hint)
    researching --> awaiting_product_confirm
    awaiting_product_confirm --> detecting: user says "wrong product"
    awaiting_product_confirm --> tearing_down: confirmed
    tearing_down --> safety_review
    safety_review --> blocked: hard hazard
    safety_review --> ideating
    ideating --> awaiting_build_choice
    awaiting_build_choice --> ideating: user refines
    awaiting_build_choice --> writing_manual: build chosen
    writing_manual --> modeling
    modeling --> ready
    ready --> [*]
    blocked --> [*]
```

If the Researcher rejects the Detector's guesses twice, the job does not keep retrying. It moves to `awaiting_product_confirm`, shows its best candidates, and lets the user type the model number.

## Agents and their contracts

### 1 · Detector

**In:** keyframes and label crops.
**Tools:** vision (the frames themselves), with OCR coming from the model.
**Out:** `DetectionResult`

```json
{
  "candidates": [
    {
      "brand": "Western Digital",
      "model": "WD5000AAKX",
      "category": "3.5in SATA hard drive",
      "confidence": 0.86,
      "evidence": ["label text 'WD5000AAKX' in frame 4", "SATA + power connector visible in frame 7"]
    }
  ],
  "visible_condition": "label intact, no visible damage",
  "frames_used": [2, 4, 7]
}
```

### 2 · Researcher

**In:** `DetectionResult` and the frames.
**Tools:** web search, web fetch, image fetch.
**Job:** for each candidate, find official product pages and reference photos. Then compare features you can see (connector layout, screw pattern, label design, shape) against the user's frames.
**Out:** `VerifiedProduct`, with `verdict: match | mismatch | ambiguous`, specs, reference image URLs, and a `hint` for the Detector when the verdict is not a match ("the label says Seagate, not WD").

### 3 · Teardown

**In:** the confirmed `VerifiedProduct`.
**Tools:** iFixit API (guides, parts, tools), FCC ID lookup (internal photos), web search for service manuals.
**Out:** `PartsList`

```json
{
  "parts": [
    {
      "id": "platter_1",
      "name": "Aluminium platter, 95 mm",
      "qty": 1,
      "salvage_value": "high",
      "reusable_as": ["mirror", "clock face", "coaster"],
      "access_path": ["lid", "platter_clamp"],
      "source": "https://www.ifixit.com/..."
    }
  ],
  "fasteners": [{ "type": "Torx T8", "count": 7, "notes": "one hidden under the label" }],
  "tools_required": ["Torx T8", "Torx T6", "spudger"],
  "hazards": [{ "part": "voice_coil_magnets", "kind": "pinch", "severity": "medium" }]
}
```

`access_path` sets the teardown order. The Manual agent works out disassembly steps by walking these paths.

### Safety check (rules plus one model pass)

A deterministic rule table runs first, keyed on part type and hazard. One short model pass then catches anything the rules missed.

| Outcome | Examples | Effect |
|---|---|---|
| **block** | CRT, microwave HV capacitor or transformer, swollen lithium pack | Job ends with disposal guidance and a recycler lookup |
| **warn + constrain** | Lithium cells, mains PSU, large electrolytic capacitors | Ideator may not reuse the part live; Manual adds a discharge or removal step |
| **note** | Strong magnets, sharp edges, glass | Warning shown on the relevant steps |

### 4 · Ideator (conversational)

**In:** `PartsList`, the safety constraints, and a `UserInventory` (extra parts and tools the user says they have or will buy).
**Out:** `BuildIdeas`, sorted into three tiers.

- **Tier 0 · parts only:** everything comes from the device.
- **Tier 1 · + extras:** at most about 3 cheap, common parts, with an estimated cost.
- **Tier 2 · + tools:** needs a tool the user doesn't have yet, such as a soldering iron, drill, or 3D printer.

Each idea lists the parts it uses (by `PartsList.id`), the extras, the tools, a difficulty from 1 to 5, a time estimate, and a one-line pitch. A validator rejects any idea that names a part id not in the parts list or inventory. The chat loop keeps the full `BuildIdeas` history so the user can say "like idea 2, but without drilling." It ends when the user commits to a `ChosenBuild`.

### 5 · Manual

**In:** `PartsList` and `ChosenBuild`.
**Out:** `StepGraph`, an ordered list (a DAG, really) of steps, split into two phases:

```json
{
  "phase": "teardown",
  "steps": [
    {
      "n": 3,
      "title": "Remove the lid",
      "action": "unscrew",
      "parts": ["lid"],
      "tool": "Torx T8",
      "fasteners": 7,
      "instruction": "Remove the seven T8 screws, including the one under the label at the centre. Lift the lid straight up.",
      "warnings": [],
      "anim": { "target": "lid", "type": "translate", "vector": [0, 0, 60], "tool_anim": "screwdriver_spin" },
      "camera": { "focus": "lid", "angle": "iso_front" }
    }
  ]
}
```

The `anim` block describes what moves, not how it is keyframed. The Modeler turns it into keyframes, so the plan stays readable and checkable.

### 6 · Modeler (MCP tools + headless Blender)

**In:** `VerifiedProduct` (reference images and dimensions), `PartsList`, `StepGraph`.
**Out:** `manual.glb` (for the in-app viewer), `manual.usdz` (for AR Quick Look), and `manifest.json`, which maps each step number to an animation clip name and a camera preset.

How it works, in this order of preference for each part:

1. **Asset cache:** a part this project has already modelled (`hdd_35_platter`, `torx_screwdriver`).
2. **Asset libraries:** Poly Haven, Sketchfab, Poly Pizza, via `search_assets` and `import_asset`. Mainly used for tools.
3. **Parametric primitives:** built in `execute_blender_code` from the part's dimensions. Best for casings, discs, and boards.
4. **`generate_3d`:** used only for a hero object that nothing else covers. It returns one object per call and takes 1 to 3 minutes, so the result is cached.

After that:

- Each part is a separate object named after its `PartsList.id`. Imported models get rescaled to real dimensions using the reported bounding box.
- Each step becomes its own Action, placed on an NLA track, and exports as a named glTF animation (`teardown_03`, `build_02`).
- Before export, the agent calls `look` to render a check frame for each step and compares it against the step's intent. This is the Modeler's self-review gate.
- In the cloud, the Modeler submits a short-lived OpenShift Job that runs Blender in background mode. A private MCP adapter exposes only the required modeling operations through Blender's Python API. Do not assume the desktop add-on works headlessly; keep that setup for local development unless it is verified in the target image. The worker runs without a public MCP route and has CPU, memory, time, and filesystem limits.

### Viewer behaviour

- The 3D canvas fills the screen. The steps sit in a bottom sheet: swipe through them, or drag the sheet up for the full list.
- Tapping a step moves the scene to the end state of the previous step, then plays that step's clip and moves the camera to its preset.
- Ghosting, LEGO style: parts from earlier steps fade to 30% opacity, and the part that is moving gets an outline.
- An exploded-view toggle shows every part pushed outward along its `access_path` vector.
- Each step's instruction card shows the tool icon, fastener count, and any warnings.
- On iOS, a **View in AR** button opens `manual.usdz` in AR Quick Look (via `Linking` or a share sheet).

## Stretch: native iOS scanning module

Once the core pipeline works, add a small Swift module through the Expo Modules API, called from TypeScript:

- **ARKit measuring:** the user taps two points on the real device to measure it, as a check against the Researcher's spec-sheet dimensions.
- **Object Capture** (iOS 17+, LiDAR devices): scan the user's actual device into a textured model, which the Modeler can use instead of building primitives.

This is optional. The Researcher already gets official dimensions from spec sheets, and the Modeler scales parts from those.

## Making it a Kiro project

Since this is for Kiroween, each agent maps neatly onto a Kiro spec:

- `.kiro/specs/<agent>/`: requirements, design, and tasks for each agent, built around its JSON contract above.
- `.kiro/steering/contracts.md`: the shared schemas, so every spec and every generated agent stays consistent.
- A hook that re-runs schema validation and the fixture tests whenever a contract or an agent prompt changes.

## Open questions

- **3D on React Native: build a test first.** Before anything else, load a `.glb`, orbit around it, and play a named clip on a real phone through `expo-gl`. This is the riskiest part of the client.
- **Do animations survive the USDZ export?** Check whether per-step clips play in AR Quick Look. If not, AR shows the static exploded model.

- **Video length and size limits.** A 20 to 30 second cap probably keeps upload and frame extraction quick.
- **Where Blender runs.** A GPU box isn't needed for Eevee check frames, but cold-starting Blender takes time. Keep one warm worker running.
- **Cost of the ideation loop.** Opus on every turn adds up. One option is Sonnet for refining turns and Opus for the first round of ideas.
- **Legal and safety wording** for the blocked categories.
