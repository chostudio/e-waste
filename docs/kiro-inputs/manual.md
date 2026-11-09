# Spec input: manual

Paste the section below into a new Kiro spec (requirements-first) named `manual`. Background: `docs/demo-project.md` ("Manual") and `docs/research/05-teardown-data.md` (the PCB step, and the platter coming out before the head arm).

---

Build the Manual stage. It reads a `PartsList`, a `ChosenBuild` and a `SafetyReport`, and writes a `StepGraph` (`schemas/step_graph.schema.json`) with teardown steps first, then build steps.

**Requirements (EARS).**

1. THE Manual SHALL derive the teardown order by walking `PartsList.access_path`, and stop once every part the build needs is free.
2. THE Manual SHALL route around every `block_part` target and never instruct opening it.
3. THE Manual SHALL put each `SafetyReport.required_step` into the warnings of the first step that touches the target part.
4. THE Manual SHALL read sizes from `UserInventory.extras[].spec`, such as the clock-shaft diameter and thread, instead of assuming them.
5. EACH step SHALL carry an `anim` block that describes what moves:
   - `translate` uses a `vector_mm` along the part's removal direction;
   - `rotate` uses an axis and an angle;
   - `fade_out` and `fade_in` are for parts that leave the scene or enter it.
6. EACH step SHALL carry a camera preset (`focus`, `angle`).
7. BEFORE the Modeler runs, code SHALL verify that:
   - `depends_on` forms a DAG;
   - every teardown step comes after the steps that remove its part's `access_path`.

   On failure, the Manual reruns once with the error.

**Properties for PBT.**

- A topological sort of `depends_on` exists.
- Teardown order is consistent with `access_path`.
- Every SafetyReport finding with a part target appears in some step's warnings.
- Build steps never use a forbidden part.

**Demo expectation.** The HDD → platter clock manual has about 8 teardown steps and 6 build steps. Teardown step 1 is the hidden screw under the label.
