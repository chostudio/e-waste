# Kiro inputs

Hand-written requirements for each Kiro spec, so that credits go to generating designs, tasks and code rather than to drafting requirement text. The Kiroween write-up should say this plainly: the team wrote the requirements and steering by hand, and Kiro turned them into specs, property tests and code for the parts built in Kiro. Since 2026-11-20 Claude Code builds the other parts; `docs/submission/README.md` ("Who builds with what") lists both, and the write-up names both.

Once a spec exists, `.kiro/specs/<name>/requirements.md` is the source of truth for that module, and its input file here is history. As of 2026-12-01 no spec exists.

## How to use one

1. In Kiro, create a spec with the name in the file's title (`detector`, `researcher`, …), choosing the mode the file names: requirements-first or design-first.
2. Paste the text below the `---` line as the first prompt.
3. Run **Analyze Requirements**, then let Kiro write `design.md` and `tasks.md`. Turn on property-based testing for the properties listed in the file. Before executing tasks, switch to the `contract-reviewer` custom agent (`.kiro/agents/`) and ask it to check the new spec against the schemas; it only reads.
4. Execute tasks with the model and effort from the budget below. The `post-task-checks` hook runs the checks after every task; the `spec-traceability` hook reports criteria no task covers; the `replay-on-prompt-change` hook reruns a stage's replay tests whenever the agent edits that stage's `prompt.md`. Work on `blender/` goes through the `blender-dev` custom agent, which brings MCP for Blender for a local Blender only.

**Until the 27 November freeze, follow `SLICE.md` in this folder.** It says which requirements of each spec to build now for the one-device slice, gives the line to paste after each input, and sets a build order that differs from the full one below.

Full build order, for after the slice: `llm-replay` → `orchestrator` → `media` → `detector`, `researcher`, `teardown`, `safety-gate`, `ideator`, `manual` (any order once the first two exist) → `modeler` → `bpy-worker` → `web-client` → `infra`. The spikes in `spikes/` already proved `bpy-worker` and the viewer half of `web-client`.

## Credit budget

Two entrants, about 8,000 hackathon credits if the 4,000 grant is per entrant (unconfirmed; it may be per team) (request them on the Devpost Resources tab before 1 December, 12:00 PM PT) plus 50 free credits a month each. Shares are a starting point; recalibrate from the Kiro usage dashboard on day 2.

| Bucket | Credits | Rule |
|---|---|---|
| Spec generation, refinement, Analyze Requirements (13 specs) | 1,200 | Auto model. Opus only for the `safety-gate` and `modeler` designs. |
| Spec task execution | 4,000 | Auto. Qwen3 Coder Next or Haiku 5.5 for fixtures, boilerplate and generated-type plumbing. |
| Vibe spikes and debugging | 1,200 | Low reasoning effort for small fixes. |
| Agent hooks, custom-agent and MCP demos | 600 | Manual or rare triggers; needed for the video and write-up only. |
| Reserve | 1,000 | Released after the 27 November feature freeze. |

Costs no credits: steering files, the six command hooks, `mcp.json`, the two custom-agent files, the write-up and the video. Chatting with a custom agent does spend credits, like any chat. The teammate with few credits owns that zero-credit work plus review, and spends the 50 free credits on Qwen3 Coder Next, which costs about a twentieth of Auto per request.

## Write-up outline (Devpost "How Kiro was used")

Modelled on the 2025 winners that led with counts and one concrete story each (`docs/research/14-kiro-winners.md`).

1. **Kiro by the numbers:** specs, steering files by inclusion mode, hooks (command vs agent), MCP servers, custom agents, PBT properties and counterexamples, credits used.
2. **Specs:** one per agent contract; the EARS line that shaped the design most (candidate: the Ideator's closed-world rule); where vibe mode was used and why.
3. **Steering:** the inclusion strategy, and the rule that changed agent behaviour most.
4. **Hooks:** trigger, action type, what each one caught.
5. **MCP:** Context7 against invented library calls; AWS docs for Bedrock and STS.
6. **PBT:** requirement → property → counterexample → fix, with the real counterexample from `docs/kiro/usage-log.md`.
7. **What failed:** one honest story.
8. **Credits:** where they went.
