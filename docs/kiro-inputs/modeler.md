# Spec input: modeler

Paste the section below into a new Kiro spec (design-first) named `modeler`. Background: `docs/research/06-3d-pipeline.md` and the `bpy-worker` spec input.

---

Build the Modeler agent. It reads a `VerifiedProduct` (dimensions), a `PartsList` and a `StepGraph`, and writes a `ScenePlan` (`schemas/scene_plan.schema.json`). It writes no Blender code: the bpy worker executes the plan with fixed code.

**Part geometry, in order of preference.**

1. An asset cache entry (`cached_asset`), for parts and tools modelled before, such as `torx_screwdriver`.
2. A parametric primitive (`box`, `cylinder`, `disc`, `ring`, `plate`) sized from spec-sheet dimensions and the team's per-category dimension tables.
3. Nothing else in v1. Generated meshes (Meshy, Tripo and similar) are a stretch goal, and any result must be cached because providers delete outputs.

**Requirements (EARS).**

1. THE Modeler SHALL emit exactly one ScenePlan part per PartsList part used in the StepGraph, plus each inventory item and tool that the StepGraph animates.
2. THE Modeler SHALL keep every part inside the device's `dimensions_mm` envelope, except tools and build extras.
3. THE Modeler SHALL use part ids as object names, so that glTF node names match PartsList ids.
4. WHEN the worker reports a failed bounding-box check, THE Modeler SHALL revise the plan once.
5. THE system SHALL pre-bake the demo HDD scene and keep `hdd_clock.glb` and `.usdz` in the asset cache, so the demo never waits on generation.

**Properties for PBT.**

- Every ScenePlan part id is unique.
- Every StepGraph `anim.target` exists in the ScenePlan.
- Every `dims` is positive.
- Every part without a `parent` lies within the envelope plus a 10% margin.
