# Headless 3D manual pipeline: Blender, MCP, glTF/USDZ and part geometry

## TL;DR

- Pin Blender 5.2 LTS, maintained until July 2028 [1], and run `blender -b --python` from the official Linux tarball in our own UBI image. The `bpy` wheel also works but is tied to one Python version [2], 3.13 for Blender 5.x [3].
- Do not ship the popular MCP for Blender add-on to the cluster: it refuses to serve commands under `blender -b` [4], its socket has no authentication [5], and its telemetry may train AI models [6]. Write a small allowlisted bpy worker instead.
- Do not plan on EEVEE check frames in a CPU-only pod: EEVEE is a rasterizer [7] and Blender expects OpenGL 4.3 or Vulkan 1.3 [8]. Use Cycles on CPU [9] at thumbnail size, or skip renders.
- Per-step glTF clips work (one action per step, Actions mode, start at 0, sampling on) [10][11][12][13], but material animation is not exported [14], so ghosting belongs in the viewer.
- AR Quick Look gets one timeline, not per-step clips [15][16][17]: ship one looping sequence or a static exploded model.
- Model HDD parts parametrically; take tools from Poly Haven (CC0) [18]; drop Poly Pizza [19] and Sketchfab [20] from the cloud path; cache any generated mesh, since Meshy deletes outputs within 3 days [21].
- Least risky plan: Blender exports a static GLB with one named node per part plus `manifest.json`, and the app builds step clips, ghosting, exploded view and cameras at runtime [22][23].

## Findings

### 1. Running Blender headless in a container

**Version.** Blender 5.2 LTS shipped on 14 July 2026 with support until July 2028 [1]; `bpy` 5.2.3 is from 22 October 2026 [2]. Each `bpy` release supports one Python version [2], and Blender 5.1 moved to Python 3.13 [3]. PyPI has 5.2.3 wheels for Linux x86_64 (manylinux_2_28), macOS arm64 and Windows, with no Linux arm64 wheel; the Linux wheel is about 403 MB and the Linux tarball about 385 MB (unverified: read from file listings).

**`bpy` or `blender -b`.** `bpy` is mostly equivalent to a background-mode script [24], so it adds convenience, not capability. The tarball bundles its own Python, so the image needs no Python 3.13 base (inference). Use `-b`, which runs without UI and disables audio [25], and `--python-exit-code`, which turns a script exception into a failing exit code [26], plus `--factory-startup`.

**Images.** I found no maintained official headless image. The linuxserver image is a browser desktop [27]; BlenderKit's image targets rendering and testing [28] but sits on a VNC/XFCE desktop base (same page). Build our own UBI image from the tarball. Cold start is unmeasured (inference: one roughly 1 GB image pull per node, then seconds to start Blender).

**Arbitrary UID.** Blender keeps user config under `$HOME/.config/blender/5.2/`, and `BLENDER_USER_RESOURCES` can redirect it [29]; temporary files go to `TMPDIR`, which must already exist [30]. Point both at a group-writable `emptyDir`.

**CPU-only rendering.** Since 2022 Linux builds fall back to a headless EGL backend in background mode [31], and 5.2 added `gpu.init()` for background mode [32]. That backend still needs an OpenGL or Vulkan driver, which on a GPU-less pod means Mesa software rendering; I could not verify EEVEE on it (unverified). A render-farm vendor reports EEVEE-Next crashing or rendering black frames without a display or GPU [33] (vendor marketing). Cycles uses the CPU unless a GPU is configured [9], so it is the safe check-frame engine.

### 2. Blender MCP

**MCP for Blender** (formerly `blender-mcp`, now `ahujasid/mcp-for-blender`) is an add-on that opens a socket server inside Blender, plus a separate MCP server [34]. It has nine tools [35]: `execute_blender_code`, `look`, `get_scene_info`, `generate_3d` (Tripo, Hunyuan3D, Hyper3D Rodin, Meshy [36]), `search_assets`, `import_asset` (Poly Haven, Sketchfab, Poly Pizza), `get_addon_status`, `disable_telemetry` and `record_trajectory_feedback`. The add-on refuses to start under `blender -b` because commands would never execute [4]; the socket has no authentication or encryption [5]; telemetry may train AI models [6].

**Blender Lab's official MCP server** needs Blender 5.1 or newer and runs LLM-generated code without guards [37]. Its tool list and headless support are unverified (its repository refused fetches).

**API drift.** The legacy Action API was removed in 5.0 [38]. Models trained on older scripts tend to write `action.fcurves` (inference), so free-form `execute_blender_code` breaks where typed tools would not.

**Recommended adapter.** One process per Job: `blender -b --factory-startup --python-exit-code 1 --python worker.py`. `worker.py` reads one validated scene plan and runs about ten fixed operations: `add_box`, `add_cylinder`, `add_disc`, `import_cached_glb`, `set_transform`, `key_step`, `set_material`, `render_check`, `export_glb`, `export_usdz` (inference). The Modeler agent writes the plan, not Python. For the demo story, expose the same operations as MCP tools at the agent boundary.

### 3. glTF export, one clip per step

In the default Actions mode, each action must be active or stashed on an NLA track [10]. Since 4.4, tracks merge by action rather than by track name [11], so each step needs its own action (`teardown_03`). NLA Tracks mode, one animation per track, is the alternative [39]. Turn on "start at 0" [12], keep sampling on [13], and note that frame 0 sets object rest transforms [40]. Only transforms, pose bones and shape keys export; material animation is ignored [14]. Object-level animation is all this manual needs, so no armatures (inference). Baked ghosting is out: three.js reads `KHR_animation_pointer` only through a separately registered plugin [41].

**Compression and validation.** The 5.2 exporter writes Draco [42] and meshopt [43], and three.js GLTFLoader decodes both with a decoder attached (same page as [41]). Run glTF-Validator, which writes a JSON report [44], on the uncompressed file, because its README lists neither compression extension (inference).

**Budget.** Google's AR guidance: about 10 MB per model [45], ideally 30,000 to 50,000 triangles [46]. Scene Viewer plays only the first animation [47], so platform viewers cannot pick steps either.

### 4. USDZ for AR Quick Look

Blender writes USDZ as a zip of the stage and its textures [48], and with Animation on it exports the whole scene frame range as one timeline [15]. Quick Look plays embedded animations [49], but an Apple engineer said (2020) that one USDZ file cannot store multiple animations [16]. In August 2025 Apple advised laying animations end to end on one Blender timeline and splitting them in Reality Composer Pro [17], a Mac app needing macOS 26.5 [50], which is no use in a Linux Job. So `manual.usdz` holds either the whole teardown as one sequence or a static exploded model.

Alternatives: three.js `USDZExporter` gained basic animation export in May 2026 [51][52], but skeletal USDZ animation behaves differently in every tool [52]. Apple's AR tools page now leads to Reality Composer Pro and does not mention Reality Converter [50]; `usdzconvert` and `usd-core` were not checked (unverified). Blender's exporter with rigid animation is the simplest route.

### 5. Part geometry

| Source | Licence and access | Cost | Fit |
|---|---|---|---|
| bpy primitives | none | free, instant (inference) | Base, lid, platter, clamp, magnets, PCB |
| Poly Haven | CC0, no attribution [18] | free | Tools; lists a flathead, not Torx, screwdriver (unverified) |
| Sketchfab | login required [53]; server downloads need Sketchfab's consent [20] | free | Drop from cloud path |
| Poly Pizza | CDN blocks cloud IPs [19] | free | Drop from cloud path |
| Meshy | prepaid credits [54]; outputs deleted within 3 days [21] | credits | Offline hero assets |
| TRELLIS.2 | MIT [55]; self-host needs 24 GB GPU [56] | $0.25 to $0.35 on fal [57] | Offline hero assets |
| Hyper3D Rodin | fal or own key | $0.40, HighPack 3x [58] | Offline |
| Hunyuan3D 2.1 | licence excludes EU, UK, South Korea [59] | about $0.30 on fal (unverified) | Usable in the US |

Generated meshes arrive as one fused object (inference), while the manual needs separate named parts, so generation suits decorative hero objects only. Latency: the TRELLIS.2 README reports roughly 3 to 60 seconds per asset on an H100, and hosted APIs take minutes (unverified).

### 6. Minimal LEGO-manual plan

Do it at runtime. A StepGraph `anim` block (`target`, `type`, `vector`) maps onto one three.js keyframe track of times and values [22]. To play step *k*, snap every part to its pose after step *k−1*, then play a two-second clip held on its last frame with `clampWhenFinished` [23]. Ghosting sets earlier parts to 0.3 opacity; exploded view adds each part's `access_path` vector times a slider; camera presets are a lookup table in the manifest. That is a few hundred lines of TypeScript (inference). For USDZ and as a fallback, Blender can lay the steps end to end on one timeline and export per-step actions to glTF [10] and the full range to USD [15] from one scene (inference; test in week 1). Suggested order (inference): week 1, static GLB plus manifest plus runtime player on a real phone; week 2, the bpy worker as an OpenShift Job; week 3, baked clips and USDZ if time allows.

## Implications for e-waste

- **Keep** `docs/architecture.md` "6 · Modeler" (Blender in an isolated Job). **Change** its "MCP tool calls" to a typed scene plan run by a fixed bpy worker; **drop** `execute_blender_code` in production.
- **Change** `docs/architecture.md` "Open questions" ("A GPU box isn't needed for Eevee check frames"): the sources contradict it [8][33][7]. Use Cycles on CPU [9] or no check frames.
- **Change** the `look` self-review gate in `docs/architecture.md` "6 · Modeler": `look` is an MCP for Blender tool that needs a UI session [4]. Use a Cycles thumbnail plus a bounding-box check.
- **Keep** the per-step Action on an NLA track in `docs/architecture.md` "6 · Modeler", and record the settings: Actions mode, one action per step, start at 0, sampling on [10][11][12][13].
- **Change** step 2 (asset libraries) of `docs/architecture.md` "6 · Modeler": remove Poly Pizza [19] and Sketchfab [20]; pre-download Poly Haven tools into the asset cache [18].
- **Keep** ghosting and exploded view in `docs/architecture.md` "Viewer behaviour" at runtime, since they cannot be baked [14]; **add** snapping all parts to the previous step's end state.
- **Answer** the USDZ question in `docs/architecture.md` "Open questions": one timeline only [15][16]. **Change** README step 7 and the `docs/demo-project.md` demo script ("View in AR") to the exploded model or a full teardown loop.
- **Keep** `docs/deployment.md` "Running the Blender MCP workflow in the cloud"; its caution is confirmed [4]. **Add** `BLENDER_USER_RESOURCES` and `TMPDIR` to its arbitrary-UID gotcha [29][30].
- **Change** `docs/demo-project.md` "3D scene plan": model the clock movement parametrically and keep a Torx screwdriver in the asset cache.

## Risks and open questions

- EEVEE on Mesa software rendering in an OpenShift pod is unverified; test it in week 1 or never depend on it.
- Image pull size and cold start are unmeasured; keep one warm worker if a Job takes more than 30 seconds.
- Draco and meshopt decoding in React Native awaits the mobile lane's test.
- Quick Look playback of one long timeline (looping, scrubber) needs a real-iPhone test.
- The official Blender Lab MCP server's tools and headless support are unknown.
- 3D-generation prices change often; Tripo API prices could not be confirmed.

## Sources

1. Blender 5.2 LTS Release Notes (Blender Developer Documentation). https://developer.blender.org/docs/release_notes/5.2/. Date: released 14 July 2026.
2. bpy 5.2.3 (PyPI). https://pypi.org/project/bpy/. Date: 22 October 2026.
3. Blender 5.1: Python API release notes. https://developer.blender.org/docs/release_notes/5.1/python_api/. Date: 2026.
4. addon.py, MCP for Blender (main branch). https://raw.githubusercontent.com/ahujasid/mcp-for-blender/main/addon.py. Date: fetched 8 November 2026.
5. MCP for Blender README (ahujasid/mcp-for-blender, formerly blender-mcp). https://github.com/ahujasid/mcp-for-blender.
6. MCP for Blender README (ahujasid/mcp-for-blender, formerly blender-mcp). https://github.com/ahujasid/mcp-for-blender.
7. EEVEE (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/render/eevee/index.html.
8. Requirements (blender.org). https://www.blender.org/download/requirements/.
9. GPU Rendering (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/render/cycles/gpu_rendering.html.
10. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
11. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
12. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
13. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
14. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
15. Universal Scene Description (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/files/import_export/usd.html.
16. USDZ multiple skeletal animations (Apple Developer Forums). https://developer.apple.com/forums/thread/650515. Date: June 2020; older source.
17. How to get multiple animations into USDZ (Apple Developer Forums). https://developer.apple.com/forums/thread/797061. Date: August 2025.
18. Poly Haven API Terms of Service (GitHub). https://github.com/Poly-Haven/Public-API/blob/master/ToS.md.
19. MCP for Blender README (ahujasid/mcp-for-blender, formerly blender-mcp). https://github.com/ahujasid/mcp-for-blender.
20. Download API (Sketchfab for Developers). https://sketchfab.com/developers/download-api.
21. Asset retention (Meshy API docs). https://docs.meshy.ai/en/api/asset-retention.
22. KeyframeTrack (three.js docs). https://threejs.org/docs/pages/KeyframeTrack.html.
23. AnimationAction (three.js docs). https://threejs.org/docs/pages/AnimationAction.html.
24. Blender as a Python Module (Blender Python API docs). https://docs.blender.org/api/current/info_advanced_blender_as_bpy.html.
25. Command Line Arguments (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html.
26. Command Line Arguments (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html.
27. linuxserver/docker-blender (GitHub). https://github.com/linuxserver/docker-blender.
28. blenderkit/headless-blender (Docker Hub). https://hub.docker.com/r/blenderkit/headless-blender. Date: updated November 2026.
29. Blender's Directory Layout (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/advanced/blender_directory_layout.html.
30. Command Line Arguments (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html.
31. Introduce headless OpenGL rendering on Linux, commit 3195a38 (bf-blender-cvs archive). https://archive.blender.org/lists/bf-blender-cvs/2022-August/176810.html. Date: 15 August 2022; older source, still the defining change.
32. Blender 5.2 LTS: Python API release notes. https://developer.blender.org/docs/release_notes/5.2/python_api/. Date: 2026.
33. The EEVEE-Next Headless Dilemma (iRender; vendor marketing). https://irendering.net/eevee-next-headless-dilemma-cloud-render-farm-guide/. Date: 9 October 2026.
34. MCP for Blender README (ahujasid/mcp-for-blender, formerly blender-mcp). https://github.com/ahujasid/mcp-for-blender.
35. MCP for Blender README (ahujasid/mcp-for-blender, formerly blender-mcp). https://github.com/ahujasid/mcp-for-blender.
36. MCP for Blender README (ahujasid/mcp-for-blender, formerly blender-mcp). https://github.com/ahujasid/mcp-for-blender.
37. MCP Server (Blender Lab). https://www.blender.org/lab/mcp-server/.
38. Blender 5.0: Python API release notes. https://developer.blender.org/docs/release_notes/5.0/python_api/. Date: 2025.
39. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
40. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
41. GLTFLoader (three.js docs). https://threejs.org/docs/pages/GLTFLoader.html.
42. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
43. glTF 2.0 (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html.
44. KhronosGroup/glTF-Validator README (GitHub). https://github.com/KhronosGroup/glTF-Validator.
45. Scene Viewer (Google ARCore docs). https://developers.google.com/ar/develop/scene-viewer. Date: last updated 31 October 2024 (older source).
46. Scene Viewer (Google ARCore docs). https://developers.google.com/ar/develop/scene-viewer. Date: last updated 31 October 2024 (older source).
47. Scene Viewer (Google ARCore docs). https://developers.google.com/ar/develop/scene-viewer. Date: last updated 31 October 2024 (older source).
48. Universal Scene Description (Blender 5.2 LTS Manual). https://docs.blender.org/manual/en/latest/files/import_export/usd.html.
49. Quick Look (Apple Developer, augmented reality). https://developer.apple.com/augmented-reality/quick-look/.
50. Reality Composer Pro (Apple Developer, augmented-reality tools). https://developer.apple.com/augmented-reality/tools/.
51. USDZExporter (three.js docs). https://threejs.org/docs/pages/USDZExporter.html.
52. USDZExporter: Add animation support, PR #33589 (mrdoob/three.js). https://github.com/mrdoob/three.js/pull/33589. Date: merged 18 May 2026.
53. Download API (Sketchfab for Developers). https://sketchfab.com/developers/download-api.
54. Pricing (Meshy API docs). https://docs.meshy.ai/en/api/pricing.
55. microsoft/TRELLIS.2 README (GitHub). https://github.com/microsoft/TRELLIS.2.
56. microsoft/TRELLIS.2 README (GitHub). https://github.com/microsoft/TRELLIS.2.
57. Trellis 2 image-to-3D (fal.ai). https://fal.ai/models/fal-ai/trellis-2. Date: model page published 17 December 2025.
58. Hyper3D Rodin (fal.ai). https://fal.ai/models/fal-ai/hyper3d/rodin.
59. Tencent Hunyuan 3D 2.1 Community License (GitHub). https://raw.githubusercontent.com/Tencent-Hunyuan/Hunyuan3D-2.1/main/LICENSE.
