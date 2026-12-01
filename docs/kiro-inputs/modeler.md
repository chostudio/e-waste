# Spec input: modeler

Paste the section below into a new Kiro spec (design-first) named `modeler`. Background: `docs/research/06-3d-pipeline.md` and the `bpy-worker` spec input.

---

Build the Modeler agent. It reads a `VerifiedProduct` (dimensions), a `PartsList` and a `StepGraph`, and writes a `ScenePlan` (`schemas/scene_plan.schema.json`). It writes no Blender code: the bpy worker executes the plan with fixed code.

**Part geometry, in order of preference.**

1. A parametric primitive (`box`, `cylinder`, `disc`, `ring`, `plate`) for every device part, sized from spec-sheet dimensions and the dimension table that the category template's `dimensions_ref` names (for example `templates/dimensions/hdd_35.json`). The template is the `kind: "template"` entry in `PartsList.sources`. A job with no template entry, or a template whose `dimensions_ref` is null, has no table. A box or plate may round its upright corners with `corner_radius`, and a part may be drawn as `pieces`, simple shapes inside the part's own shape and dims (added 2026-12-01).
2. An asset cache entry (`cached_asset`), only for tools and build extras listed in `assets/ASSETS.md`, such as `torx_screwdriver`.
3. Nothing else in v1. Generated meshes (Meshy, Tripo and similar) are a stretch goal, and any result must be cached because providers delete outputs.

**Tools.** A StepGraph step names its tool only as free text in `tool`, so the Modeler maps each step whose `anim.tool_anim` is not `none` through this table. It adds each mapped asset once, as a `cached_asset` part whose id equals its `asset_ref`. The viewer uses the same table to find the node that plays `tool_anim`.

| `anim.tool_anim` | `tool` contains (case-insensitive) | part id and `asset_ref` |
|---|---|---|
| `screwdriver_spin` | `torx` | `torx_screwdriver` |
| `spudger_pry` | any text | `spudger` |

A step whose tool matches no row gets no tool part. Add a row here when `assets/ASSETS.md` gains a tool.

**Requirements (EARS).**

1. THE Modeler SHALL emit exactly one ScenePlan part per PartsList part used in the StepGraph, plus each inventory item that the StepGraph animates and each tool that the tool table maps. It MAY add static context parts that no step moves, such as the base casting, so the device looks whole; each one appears in the manifest like any other part.
2. THE Modeler SHALL keep every device part, static context parts included, inside the envelope, placed by the ScenePlan coordinate convention: the bottom face on z = 0, centred on X and Y. `position` and `rotation_deg` are device (world) coordinates even when `parent` is set; `parent` only groups nodes. The envelope is `VerifiedProduct.product.dimensions_mm`. When that is missing, it is the `envelope` of the dimension table (x, y, z read as w, h, d). With neither, the Modeler sizes parts from the table or inference and notes that no envelope applied. Tools and build extras (`inv_` ids) rest on a bench beside the device and are exempt.
3. THE Modeler SHALL use part ids as object names, so that glTF node names match PartsList ids.
4. WHEN the worker reports a failed bounding-box check, THE Modeler SHALL revise the plan once.
5. THE system SHALL pre-bake the demo HDD scene and keep its static GLB, exploded GLB and exploded USDZ with the demo fixtures, so the demo never waits on generation.

**Properties for PBT.**

- Every ScenePlan part id is unique.
- Every StepGraph `anim.target` exists in the ScenePlan.
- Every `dims` is positive.
- Every device part, placed at its `position` read as world coordinates whatever its `parent`, lies within the envelope plus a 10% margin. Tools and `inv_` extras are exempt.
- Every step whose `anim.tool_anim` is not `none` and whose `tool` matches a row of the tool table has that row's tool part in the ScenePlan, and no tool part appears that no step maps to.
