# Spec input: manual

Paste the section below into a new Kiro spec (requirements-first) named `manual`. Background: `docs/demo-project.md` ("Manual") and `docs/research/05-teardown-data.md` (the PCB step, and the platter coming out before the head arm).

---

Build the Manual stage. It reads a `PartsList`, a `ChosenBuild`, a `SafetyReport` and the `UserInventory` (`schemas/user_inventory.schema.json`), and writes a `StepGraph` (`schemas/step_graph.schema.json`) with teardown steps first, then build steps.

**Requirements (EARS).**

1. THE Manual SHALL write a full-salvage teardown, ordered by walking `PartsList.access_path`:
   - it SHALL free every PartsList part that the ChosenBuild uses;
   - it SHALL also take out every other part whose `source` points at a cited source, meaning a `PartsList.sources` entry whose `kind` is not `template`, so the user keeps every documented part and not only the build's;
   - a part that only the category template lists (its `source` is the template entry) SHALL stay in the device unless the build uses it or it lies on the `access_path` of a part that the build uses or that comes out, because no cited step shows how to remove it;
   - salvage SHALL skip every part in `SafetyReport.forbidden_parts` and every part whose `access_path` includes a `block_part` target.

   The teardown ends when the last of these parts is out.
2. THE Manual SHALL route around every `block_part` target and never instruct opening it.
3. THE Manual SHALL put each `SafetyReport.required_step` into the warnings of the first step that touches the target part.
4. THE Manual SHALL read sizes from `UserInventory.extras[].spec`, such as the clock-shaft diameter and thread, instead of assuming them. WHEN a build step needs a size that no `spec` gives, THE step SHALL tell the user to measure it.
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
- Every part the ChosenBuild uses is free after the last teardown step, or is used in place: it stays assembled with the parts around it and the build steps say so (the pc_fan impeller and the bluetooth_speaker driver are examples).
- No teardown step takes out a part that only the category template lists, unless the build uses it or it lies on the `access_path` of a part that the build uses or that comes out.
- A part in `SafetyReport.forbidden_parts` comes out only when it lies on the `access_path` of a part that the build uses or of another part that comes out.
- Every SafetyReport finding with a part target appears in some step's warnings.
- Build steps never use a forbidden part.

**Demo expectation.** The HDD → platter clock manual has 10 teardown steps and 6 build steps, as in `schemas/examples/hdd_demo/step_graph.json`. Teardown step 1 is the hidden screw under the label. Steps 1, 2, 3, 6 and 7 free the platter. Steps 4, 5, 8, 9 and 10 take out the upper magnet plate, the head contact block, the head arm, the lower magnet and the controller board, each cited to a guide step. The spindle motor and the base casting stay in the drive, because only the category template lists them.

---

## Slice scope: the second message

For the one-device slice (`SLICE.md`), paste this as the next message, after the input above.

```text
Scope for this spec: the order check only. That is requirement 7, plus the check behind invariant 5 of
.kiro/steering/contracts.md ("Safety reaches the manual").

The Manual's model call is built separately, in backend/agents/manual/run.py. Build the pure module it
calls on the model's StepGraph before it returns. Move requirements 1 to 6 to a final section of
requirements.md headed "## Deferred (after the slice)", as plain bullets that keep their original
numbers in the text, with no "### Requirement" heading, acceptance criteria, design detail or tasks.

Where the code goes:

- backend/agents/manual/checks.py: a pure module with no Django import, with
  check_step_graph(step_graph, parts_list, safety_report). It returns a list of problems, empty when
  the graph passes; each problem names the step and the rule it breaks:
  (a) depends_on names only steps of the graph and has no cycle;
  (b) a part comes out in the first teardown step whose anim.target is that part and whose anim.type is
      translate; that step comes after the steps in which each part of the part's access_path comes out;
  (c) every SafetyReport finding with a part as its target has its required_step sentence in the
      warnings of the first step whose "parts" list that part.
- If backend/agents/manual/run.py exists by then, call the check there and raise with the problems when
  there are any, so the job fails with a message a person can read. If it does not exist, the module
  stands alone.

Done when:
- the three example chains pass with no problems: schemas/examples/hdd_demo, bluetooth_speaker and
  pc_fan (step_graph.json, parts_list.json, safety_report.json of each folder);
- these are Hypothesis tests: a graph built in a valid order passes; swapping two steps where one
  depends on the other is reported and names a step; a cycle in depends_on is reported; removing a
  required_step sentence from the first step that touches its part is reported;
- "cd backend && uv run ruff check . && uv run pytest -q" passes.
```
