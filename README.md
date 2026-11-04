# e-waste

> Bring dead electronics back to life. Film an old gadget, and a pipeline of agents works out what it is, what is inside it, what you could build from those parts, and then gives you an interactive 3D manual for taking it apart and building the new thing.

Built for **Kiroween**.

## How it works

1. **Film it.** The user records a short video of the device: front, back, and the label if there is one.
2. **Identify it.** The **Detector** proposes what the product is. The **Researcher** checks that guess against real product images and specs.
3. **Confirm it.** The user confirms the product, or picks the right one from a short list.
4. **Break it down.** The **Teardown** agent finds the blueprints (iFixit guides, FCC internal photos, service manuals) and writes a structured parts list, including hazards.
5. **Dream it up.** The **Ideator** suggests builds in three tiers: *parts only*, *+ a few cheap extras*, *+ more tools*. The user goes back and forth with it until they pick a direction.
6. **Build it.** The **Manual** agent writes a step-by-step plan for both the teardown and the new build. The **Modeler** turns that plan into an animated 3D scene in Blender.
7. **Follow along.** The app's 3D viewer shows the scene. You can orbit and pinch-zoom, tap any step to play its animation, and read that step's instructions, LEGO-manual style. On iPhone, **View in AR** puts the model on your desk.

## Stack

| Layer | Choice |
|---|---|
| Mobile app | React Native (Expo) + TypeScript, `expo-camera`, `@react-three/fiber/native` + `drei` |
| Backend | Django + Django REST Framework, Celery workers, Django Channels for live progress |
| Agents | Claude (Anthropic SDK, tool use) |
| 3D | Blender (headless) via the Blender MCP; exports `.glb` (in-app viewer) and `.usdz` (AR Quick Look) |
| Data | Postgres, Redis, S3-compatible object store |

## Architecture

```mermaid
flowchart TD
    subgraph Client["Mobile app (React Native · Expo · TypeScript)"]
        UP[Video capture / upload<br/>expo-camera]
        CHAT[Confirm + ideation chat]
        VIEW[3D manual viewer<br/>r3f native · orbit · pinch-zoom · steps]
        AR[View in AR<br/>iOS AR Quick Look]
    end

    subgraph API["Backend (Django + DRF)"]
        INGEST[Ingest<br/>presigned upload]
        ORCH[Orchestrator<br/>job state machine · Celery]
        EVT[Progress events<br/>Django Channels WebSocket]
    end

    subgraph Media["Media worker"]
        FF[ffmpeg<br/>keyframes + label crops]
    end

    subgraph Agents["Agent pipeline (Claude)"]
        A1[1 · Detector<br/>vision + OCR → candidates]
        A2[2 · Researcher<br/>web search + visual match]
        A3[3 · Teardown<br/>blueprints → parts list]
        SAFE{{Safety check<br/>batteries · caps · mains}}
        A4[4 · Ideator<br/>parts + extras + tools → builds]
        A5[5 · Manual<br/>step graph: teardown + build]
        A6[6 · Modeler<br/>Blender MCP → animated .glb + .usdz]
    end

    subgraph Ext["External sources"]
        WEB[(Web search)]
        IFX[(iFixit API)]
        FCC[(FCC ID database)]
        ASSETS[(Poly Haven / Sketchfab<br/>/ generate_3d)]
    end

    subgraph Store["Storage"]
        DB[(Postgres<br/>jobs · artifacts)]
        S3[(Object store<br/>video · frames · .glb · .usdz)]
    end

    UP --> INGEST --> S3
    INGEST --> ORCH
    ORCH --> FF --> A1
    A1 -- candidates --> A2
    A2 -. "no match (≤2 retries)" .-> A1
    A2 -- verified product --> CHAT
    CHAT -- user confirms --> A3
    A3 --> SAFE --> A4
    A4 <-- "back and forth" --> CHAT
    CHAT -- chosen build --> A5
    A5 --> A6 --> S3
    S3 --> VIEW
    S3 --> AR

    A2 --- WEB
    A3 --- IFX
    A3 --- FCC
    A6 --- ASSETS

    ORCH <--> DB
    ORCH --> EVT --> Client
```

The pipeline stops and waits for the user at two points: **confirming the product** and **choosing the build**. Everything between those points runs on its own and streams progress to the client.

For agent inputs and outputs, the orchestrator's state machine, and the 3D pipeline, see **[docs/architecture.md](docs/architecture.md)**.

## Demo project: hard drive → wall clock

The demo is an old 3.5" hard drive turned into a clock. The platter becomes the clock face, and the neodymium magnets are a bonus. It suits a demo because:

- The label carries a model number, so the Detector has an easy, convincing win.
- iFixit has HDD teardown guides, so the Teardown agent has real sources to cite.
- The geometry is simple (a box, a disc, an arm), so the 3D model is quick to make and reads well.
- It takes about 8 teardown steps and 6 build steps with one cheap extra part, short enough to show in full.
- It fits Kiroween: a dead drive, resurrected.

The full walkthrough is in **[docs/demo-project.md](docs/demo-project.md)**.

## Status

Architecture and planning stage. No code yet.
