# Building it again in Kiro

Agreed on the call of 21 November 2026. Chris proposed it: get the product working first, then hand the working version to Kiro and have Kiro build a new version of it. This page turns that into steps, an order and a rule for what the write-up may claim.

## Why

- The hackathon checks Kiro use twice: Stage One is pass or fail on it, and "depth and variety of Kiro use" is one of five criteria worth 20% each (`docs/research/01-hackathon.md`).
- The credits FAQ says: "Work done through another harness doesn't count as using Kiro for this hackathon." (`docs/submission/README.md`, "Who builds with what").
- Almost everything that runs today was written with Claude Code. None of it counts. What counts is what Kiro's own agent writes from a spec, with its design, tasks, hooks and property tests in `.kiro/`.

## Two ways to rebuild a module, and which to use

| | A. From the spec, with our tests as the check | B. Kiro reads the working code and rewrites it |
|---|---|---|
| What you do | Delete the module's code on a branch, keep its tests, give Kiro the spec input and the tests | Open the module in Kiro and ask for a new version |
| What Kiro produces | Requirements, a design, tasks, the code and property tests | A diff over existing code |
| What the write-up can say | "Rebuilt in Kiro from the spec; these tests were the acceptance check" | "Edited in Kiro" |
| Credits | More: the whole spec flow runs | Fewer |
| Risk | Kiro's version fails a test and needs another round | Judges see a copy, and nothing in `.kiro/specs/` |

Use A. It is Chris's idea made checkable: the working version supplies the tests and the examples, and Kiro supplies the code. B is the fallback for a module where A ran out of credits.

## The recipe for one module (way A)

1. Start a branch from the working branch: `kiro/<module>`.
2. Delete the files in the module's "delete" column below. Keep everything in its "keep" column. Run the tests once and see them fail: that is the starting point.
3. In Kiro, create the spec named in the table and paste its input from this folder (`README.md` here explains how). Then paste the scope line from `SLICE.md`, and then this line:

   > The tests in `<the keep column>` already exist and are the acceptance check. Do not edit them. Write the code at `<the delete column>` so that they pass, and add property tests for the properties this input lists.

4. Let Kiro write `requirements.md`, `design.md` and `tasks.md`, ask the `contract-reviewer` agent to check the spec against the schemas, then execute the tasks. The `post-task-checks` hook runs the checks after every task.
5. It is done when the module's tests and the whole suite pass, the demo job still reaches `ready`, and `.kiro/specs/<module>/` is committed with the code.
6. Add a line to the usage log: the spec, the credits it took, and one thing Kiro got wrong or caught.

Look at the credit counter (Settings, "Account & plan") after Kiro has written the spec and before executing tasks. A Free account has 50 credits; stop before zero, because a module half written leaves the demo job broken. The 4,000-credit grants may arrive only around 30 November (`docs/submission/README.md`, "Kiro credits").

## Order

First the three parts that had not been built when this plan was written. Each replaces a stand-in or checks a stand-in's output, and each input already ends with the message to paste. Since 2026-12-01 the second one, the safety rule table, exists (`backend/agents/safety/`, built with Claude Code): in Kiro it is now a rebuild from its spec, with the existing tests as the acceptance check, like the modules further down.

| Order | Spec | Builds | Input |
|---|---|---|---|
| 1 | `ideator` | the closed-world validator: the five recorded proposals become three ideas and two rejections | `ideator.md` |
| 2 | `safety-gate` | the rule table; the swollen power bank ends as `blocked` | `safety-gate.md` |
| 3 | `manual` | the order check (requirement 7) | `manual.md` |

Then the rebuilds, smallest first. Each is small, has no network or database in it, and has tests that say what it must do.

| Order | Spec | Delete, then let Kiro write | Keep as the check | Who |
|---|---|---|---|---|
| 4 | `teardown` (requirement 9 only) | `backend/agents/tools/template_match.py` (43 lines) | `backend/agents/tools/tests/test_template_match.py` | Jakhangir |
| 5 | `web-client` (requirement 5, the ideas screen's grouping) | `web/src/ideas/group.ts` (35 lines) | `web/src/ideas/group.test.ts` | Chris |
| 6 | `bpy-worker` (requirements 4, 5 and 8) | `blender/scene_rules.py` (about 190 lines) | `blender/tests/test_scene_rules.py`, and `blender/tests/test_bake.py` where Blender is installed | Jakhangir |
| 7 | `web-client` (requirements 6 to 8, the step player's pose model) | `web/src/viewer/pose.ts` (about 250 lines) | `web/src/viewer/pose.test.ts`, `clip.test.ts` | Chris |
| 8 | `media` (requirements 3 to 5) | `backend/agents/media/selection.py`, `geometry.py` | the tests beside them | Jakhangir |

After the credit grants arrive, in the same way: the rule files of the model stages (`backend/agents/detector/rules.py`, `teardown/rules.py`, `manual/rules.py`, `modeler/rules.py`), then the client's screens.

Not rebuilt, and said so in the write-up: the orchestrator and its API, the model-call layer with record and replay, the Blender worker's `worker.py`, the deployment files. They stay Claude Code's work.

## What the write-up may claim

- For each module, one line: who wrote the first version and when, and whether Kiro rebuilt it from which spec. The first version stays in the git history, so anyone can compare.
- The tests that served as the acceptance check were written with Claude Code. Say so. The property tests Kiro adds are Kiro's.
- A module rebuilt by way B is listed as "edited in Kiro", never as "built in Kiro".
