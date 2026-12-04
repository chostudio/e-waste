# Requirements: Manual order check

Source: `docs/kiro-inputs/manual.md` (requirement 7 and "Slice scope: the second message") and invariants 4 and 5 of `.kiro/steering/contracts.md`.

## Introduction

The Manual stage asks a model for a StepGraph. A model can answer with steps in an impossible order, with a dependency loop, or with a step that leaves out a safety sentence the SafetyReport requires. This feature adds a pure, deterministic check that runs on the model's StepGraph before the stage returns it. Code decides; the model only reports evidence (tenet 3).

Terms: a part *comes out* in the first teardown step whose `anim.target` is that part and whose `anim.type` is `translate` or `fade_out` (a part that leaves the scene without moving, as in invariant 4 of `contracts.md`). A step *touches* a part when the part is in the step's `parts` list. A *problem* is one string that names the step and the rule it breaks.

### Requirement 1: Dependencies form a DAG

**User story:** As a maker following the manual, I want every step to be possible to do in the listed order, so that I am never told to do something that needs a step I have not done.

#### Acceptance criteria

1. WHEN a step's `depends_on` names an id that is not a step of the graph, THE check SHALL report a problem that names that step and the unknown id.
2. WHEN the `depends_on` links contain a cycle, including a step that depends on itself, THE check SHALL report a problem that names a step on the cycle.
3. WHEN a step is listed before a step it depends on, THE check SHALL report a problem that names the earlier-listed step.
4. WHEN a StepGraph has none of these faults, THE check SHALL report no problem under this requirement.

### Requirement 2: Teardown follows the access path

**User story:** As a maker, I want a part to come out only after the parts that block it have come out, so that I do not force a part through another one.

#### Acceptance criteria

1. WHEN a part comes out in a teardown step that is listed before the step in which a part of its `access_path` comes out, THE check SHALL report a problem that names the earlier step and the blocking part.
2. WHEN a part of the `access_path` never comes out in any teardown step, THE check SHALL report a problem that names the step and the part that stays.
3. WHEN a part has an empty `access_path`, THE check SHALL report no problem for it.
4. WHEN a step's `anim.target` is a part that the PartsList does not list (an inventory item), THE check SHALL not apply requirement 2 to it.

### Requirement 3: Safety reaches the manual

**User story:** As a maker, I want the safety sentence for a part on the first step that touches it, so that I read the warning before I handle the part.

#### Acceptance criteria

1. WHEN a SafetyReport finding targets a part and a step touches that part, THE check SHALL require the finding's `required_step` sentence in the `warnings` of the first step that touches it, and SHALL report a problem that names that step when it is missing.
2. WHEN no step touches the part, THE check SHALL report no problem for that finding.
3. WHEN a finding targets `device`, THE check SHALL not apply requirement 3 to it (the Manual's `rules.py` covers it).

### Requirement 4: One call, readable result

**User story:** As the pipeline, I want one pure function that returns every problem, so that the stage can retry the model once with the full list or fail the job with a message a person can read.

#### Acceptance criteria

1. THE module `backend/agents/manual/checks.py` SHALL expose `check_step_graph(step_graph, parts_list, safety_report)` and SHALL import neither Django nor the model layer.
2. THE check SHALL return a list of strings, empty when the graph passes, and SHALL not modify its arguments.
3. WHEN the Manual stage validates the model's answer, THE stage SHALL add the problems of the check, so that a live answer with a problem gets the one repair retry and a replayed one fails the job with the problems in its error.
4. THE three example chains `schemas/examples/hdd_demo`, `bluetooth_speaker` and `pc_fan` SHALL pass with no problems, and the demo job SHALL still reach `ready`.
