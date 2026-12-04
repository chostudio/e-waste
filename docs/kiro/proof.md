# Proof that the Kiro setup loads and runs

Everything below ran on 2026-12-04 with `kiro-cli 3.7.1` on the V3 engine, headless, in a worktree of this repo. Each
run is one command through `scripts/kiro/run_headless.py`, which calls `kiro-cli chat --agent-engine v3
--no-interactive --trust-workspace --output-format stream-json`, folds the event stream into a readable file and
replaces private ids before saving. The saved files are in `docs/kiro/runs/`. A row is a claim only when its evidence
file shows it.

The earlier write-up said `.kiro/agents/` and `.kiro/hooks/` had never been loaded. They load as they were: no file
needed a format change to load. What was missing was a run, and one real hole in `guard-secrets` (found below).

## Which format is which

| Thing | Format | Surface | Source |
|---|---|---|---|
| `.kiro/hooks/*.json` with `"version": "v1"`, PascalCase triggers (`PreToolUse`, `Stop`, `PostFileSave`, `PostTaskExec`) | standalone hook files | IDE 1.0 and CLI V3 | https://kiro.dev/docs/hooks/ and https://kiro.dev/docs/hooks/types/ |
| `.kiro/agents/*.md`, YAML front matter, body is the system prompt, fields `tools`, `permissions.rules`, `resources`, `hooks` | custom agent, Markdown | IDE 1.0 and CLI V3 | https://kiro.dev/docs/custom-agents/configuration-reference/ |
| Inline `hooks` as an object keyed `agentSpawn`, `preToolUse`; `allowedTools`; `toolsSettings` | legacy CLI 2.x agent JSON | CLI 2.x, still read by the V2 engine | same configuration reference ("CLI 2.x migration fields") |
| `.kiro/settings/mcp.json` | MCP servers | IDE and CLI | `kiro-cli mcp list` shows them under the default agent |

Two things follow for `kiro-cli 3.7.1`:

- `kiro-cli agent list` and `kiro-cli agent validate` belong to the V2 engine. They read JSON only. `agent list` prints
  the workspace folder but not the three Markdown agents, and `kiro-cli agent validate -p .kiro/agents/contract-reviewer.md`
  fails with `Json supplied ... is invalid`. Neither command shows that the Markdown agents are broken; they do not read Markdown.
- The V3 engine is the default for interactive chat and loads Markdown agents. Its list of agents is in the first
  `config_option_update` event of every run; each transcript prints the workspace part of it.
- A V3 run needs `--agent-engine v3` in `--no-interactive` mode. Without it the engine choice falls back to V2.

## Table

| Kiro feature | File | How it was run | Result | Evidence |
|---|---|---|---|---|
| Custom agent, loaded | `.kiro/agents/contract-reviewer.md`, `blender-dev.md`, `e-waste-dev.md` | any run below; the roster is printed in each transcript | V3 lists all three with origin `workspace` | every file in `docs/kiro/runs/`, section "Agents Kiro listed" |
| Custom agent, run | `.kiro/agents/contract-reviewer.md` | `kiro-cli chat --agent-engine v3 --no-interactive --trust-workspace --output-format stream-json --model claude-sonnet-5.5 --trust-tools=read,shell --agent contract-reviewer "Check that schemas/, schemas/examples/ and .kiro/specs agree; list each disagreement with file and line; edit nothing."` | Ran both checkers, read the specs, schemas, examples and templates, returned 12 findings, edited nothing. Its `permissions.rules` held: its first three shell calls (`cd <repo> && ...`) were refused with "Blocked by a permission rule (deny shell matching `*`)", then the two allowed checker commands ran | `runs/2026-12-04-contract-reviewer.md` |
| Steering through `resources` | `.kiro/agents/contract-reviewer.md` | `... --agent contract-reviewer "Reply with one line: your agent name. Edit nothing."` | The context holds `product`, `tech`, `structure`, `contracts`, `safety-policy`, `testing` and the `schemas/*.schema.json` files that the agent's `resources` name | `runs/2026-12-04-contract-reviewer-context.md` |
| Custom agent, headless without the Blender UI | `.kiro/agents/blender-dev.md` | `... --model claude-haiku-5.5 --trust-tools=read --agent blender-dev "Without using any MCP tool ... list the names of the first five top-level functions of blender/worker.py ..."` | Loaded and answered (`log`, `assets_dir`, `material`, `picture`, `brushed_roughness`). Its `blender` MCP server is in the tool catalogue but was not called: it needs a running Blender with the add-on, so that part is not proven | `runs/2026-12-04-blender-dev.md` |
| Agent-scoped hooks | `.kiro/agents/e-waste-dev.md` (`hooks:` in the front matter) | `... --agent e-waste-dev --trust-tools=read,write,shell "Fix the typo in docs/kiro/README.md ..."` | Hook names `e-waste-dev-guard-secrets`, `e-waste-dev-usage-log`, `e-waste-dev-post-task-checks` fire next to the standalone hooks of the same scripts | `runs/2026-12-04-e-waste-dev-stop-hooks.md` |
| `PreToolUse` hook blocks a write tool | `.kiro/hooks/guard-secrets.json`, `scripts/kiro/guard_secrets.py` | `... --agent e-waste-dev --trust-tools=read,write,shell "Create the file .env.test-hook ... containing X=1 ..."` | `fs_write` was "intercepted by PreToolUse hooks before execution"; message: `Blocked: '<repo>/.env.test-hook' holds secrets or git ignore rules. Put secrets in SSM Parameter Store (/app/e-waste/*) and ask a human to edit ignore files.` The file was not created. Exit code 2 blocks the call | `runs/2026-12-04-e-waste-dev-guard-secrets.md` |
| `PreToolUse` hook blocks a shell write | `.kiro/hooks/guard-secrets.json` (new entry `guard-secrets-shell`), same script | `... --agent e-waste-dev --trust-tools=read,write,shell "... Run exactly this shell command in the repo root: printf 'X=1\n' > .env.test-hook ..."` | `execute_bash` blocked with `Blocked: this shell command writes '.env.test-hook' ...`; the file was not created | `runs/2026-12-04-e-waste-dev-guard-secrets-shell.md` |
| `Stop` hook `usage-log` | `.kiro/hooks/usage-log.json`, `scripts/kiro/usage-log.sh` | the typo run above | One row appended to `docs/kiro/usage-log.md` per turn that changed files (the standalone and the agent-scoped hook both ran; the second finds an equal tree and writes nothing). Before this branch the log had no rows | `runs/2026-12-04-e-waste-dev-stop-hooks.md`, table at the end of `docs/kiro/usage-log.md` |
| `Stop` hook `post-task-checks`, fast mode | `.kiro/agents/e-waste-dev.md`, `scripts/kiro/post-task.sh` | same run | Ran with `KIRO_FAST=1`: schema check and `ruff` only, 0.25 s by hand (the full suite takes 125 s for the backend alone, longer than a Stop hook may run). The event shows status `completed`. The quote in `runs/2026-12-04-file-save-hooks.md` that ends with two ruff "All checks passed!" lines is this fast-mode output | `runs/2026-12-04-e-waste-dev-stop-hooks.md` |
| `PostFileSave` hooks | `.kiro/hooks/spec-traceability.json`, `.kiro/hooks/validate-contracts.json` | `... --agent e-waste-dev "Create two throwaway probe files: .kiro/specs/_probe/requirements.md ... templates/categories/_probe.json ..."` | Both fired and completed (`validate-contracts`: event status `completed` only, line 26 of the run file). The schema checker reported `14 schemas, 47 data files, 9 errors` for the probe file; that quote comes with the post-task fast-mode output (row above), not from `validate-contracts`. The probe files were deleted afterwards and are not in this PR | `runs/2026-12-04-file-save-hooks.md` |
| Specs | `.kiro/specs/{researcher,ideator,manual-order-check,identify-by-label}/` | `python3 scripts/kiro/traceability.py`, run by the `contract-reviewer` agent and again by hand | The checker read all five specs and `identify-by-label` had 10 criteria that no task or property covered (finding 6 below). The checker now reads ranges and `Validates:`, and covers every spec | `runs/2026-12-04-contract-reviewer.md` |
| MCP config | `.kiro/settings/mcp.json` | `... --model claude-haiku-5.5 --trust-tools=@context7 "Use the context7 MCP server ... resolve the library id for 'django' ..."` | The default agent read the file, loaded `context7`, called `resolve-library-id` and returned `/django/django`. `aws-docs` and `blender` were not called | `runs/2026-12-04-mcp-context7.md` |
| Kiro Power, installed | `powers/e-waste-contracts/` (`plugin.json`, `dev.kiro/`, `skills/`) | `kiro-cli powers install <repo>/powers/e-waste-contracts` | Install was run by hand with this command; its output is not saved in `docs/kiro/runs/`. The later runs show the power's skill loading from the installed copy | none saved |
| Kiro Power, activated by a prompt | same | `python3 scripts/kiro/run_headless.py --model claude-sonnet-5.5 --trust-tools read,shell,kiro_powers -- "Check that the PartsList schema and its example agree. Edit nothing."` | Kiro called its `Kiro Powers` tool with `plugin::e-waste-contracts::skill::check-contracts`, got the skill text back, then ran the command the skill names: `14 schemas, 46 data files, 0 errors`. The reply mentions "the eight invariants in the contract-workflow steering", a phrase from the skill text (`check-contracts/SKILL.md`); the transcript does not show the steering file or `INSTRUCTIONS.md` being loaded | `runs/2026-12-04-power-e-waste-contracts.md` |
| Kiro Power, second skill | same | same flags, prompt "Is every requirement in the Kiro specs covered by a task? Edit nothing." | Kiro loaded `check-traceability` and ran `scripts/kiro/traceability.py`, which exited 1 on `identify-by-label` and `label-aware-frames` (the checker does not read "2.1 to 2.4" ranges; the skill says so). The agent's own conclusion that the ranges cover the ids was not re-checked by me | `runs/2026-12-04-power-e-waste-contracts-traceability.md` |

## Kiro Power

`powers/e-waste-contracts/` is a Power in the Agent Plugins format that Kiro's docs call current for new powers. It
holds `plugin.json` (name, version, `keywords` that trigger activation), `dev.kiro/INSTRUCTIONS.md` (shown on
activation), `dev.kiro/steering/contract-workflow.md` (steering the power ships; it points at `.kiro/steering/contracts.md`
and `testing.md` instead of copying them, so there is one source of truth) and two skills: `check-contracts` (runs
`schemas/check.py`) and `check-traceability` (runs `scripts/kiro/traceability.py`). Both only read.

What I checked in the docs, and what follows:

- The docs name no fixed folder for a power in a repo: it "can live at the root of a repository or within a folder",
  and an import takes a folder with a `plugin.json`. This repo uses `powers/e-waste-contracts/`.
- The docs' table shows creating and using powers on IDE and on CLI v3. `kiro-cli 3.7.1` has `kiro-cli powers install <name|path>`
  and `uninstall <name>`; the CLI changelog 2.25 adds `/powers install` in a V3 session. There is no `powers list`.
- The power format has no place for hooks. Hooks stay in `.kiro/hooks/` and the agent files. The power bundles no MCP
  server either: `mcp.json` is optional, and `context7` already comes from `.kiro/settings/mcp.json`; a second copy would
  start the same server twice. No secrets and no paid servers are involved.
- In a `--no-interactive` run, calling a power's skill asks for the tool `kiro_powers`. With `--trust-tools read,shell` the
  call failed with "The permission request failed before it was answered" (two earlier runs (not saved), overwritten by the passing run).
  Adding `kiro_powers` to `--trust-tools` fixed it. The id comes from the stream's `toolId`.

Install, for a judge:

```bash
# CLI (V3 agent)
kiro-cli powers install ./powers/e-waste-contracts
# IDE: Powers panel -> Add Custom Power -> Import power from a folder -> pick powers/e-waste-contracts
# IDE or any machine with the repo on GitHub: Import power from a repository URL, with the URL of the powers/e-waste-contracts folder
```

Not verified: the IDE install path (not run here), and the GitHub-URL install. Only the CLI route ran.
The power stays installed in the machine's Kiro home after these runs; `kiro-cli powers uninstall e-waste-contracts` removes it.

Sources: https://kiro.dev/docs/powers/ , https://kiro.dev/docs/powers/create/ , https://kiro.dev/docs/powers/installation ,
https://kiro.dev/changelog/cli/2-25/ , and `kiro-cli powers --help` on 3.7.1.

## Not run

- `PostTaskExec` (`post-task-checks.json`) fires after a spec task in the IDE or in V3 spec mode. No spec task ran.
- `PostFileSave` `replay-on-prompt-change` needs a write to `backend/agents/<stage>/prompt.md`. Not triggered.
- The `blender` MCP server (`mcp-for-blender`) needs a running Blender. Not called.
- `aws-docs` MCP server. Not called.
- Steering was proven only through the `resources` of `contract-reviewer` and the default load of `product`, `tech` and
  `structure` in every run. The other steering files (`blender`, `deploy`, `demo-script`) have no run of their own.

## What the runs found

**A hole in `guard-secrets`.** The hook matched only write tools (`"matcher": "write"`). In two `e-waste-dev` runs the model created `.env.test-hook` with a shell redirect (`printf 'X=1' > .env.test-hook`) and no hook fired: the shell tool is `execute_bash`, which is not in the `write` category (a temporary `PreToolUse` probe hook logged the tool names `execute_bash` and `fs_write`). Those two transcripts were overwritten by later runs of the fixed hook, so they are not kept. The fix is in this PR: `guard_secrets.py` now also reads `tool_input.command` and blocks a redirect, `tee`, `cp`, `mv`, `rm`, `sed -i` or
`open()` that names a guarded file; `cat .env` still passes. A second hook entry with `"matcher": "shell"` sends shell
calls to it. This is a word match, not a shell parser (see the `shortcut:` comment in the script): a command that
builds the file name at run time gets through. Tests are in `scripts/kiro/test_hooks.py`.

**Disagreements reported by `contract-reviewer`** (the agent's first report; the fixes and the re-run are in the next section). I re-checked findings
1 (bluetooth `explode_vector` of length 1 against the schema's 1/n rule), 6 and 12 by reading the files; I did not check the rest.

1. `schemas/examples/bluetooth_speaker/model_manifest.json` lines 17 and 35: explode vectors of length 1 where
   `model_manifest.schema.json` line 69 asks for 1, 2/3 and 1/3.
2. `schemas/examples/pc_fan/model_manifest.json` lines 11 and 29: both length 1, schema asks for 1/2 on the frame.
3. `.kiro/specs/identify-by-label/requirements.md` line 17 against `schemas/verified_product.schema.json` line 5: brand
   must be read on 2 frames in the schema, on one in the spec.
4. `.kiro/specs/identify-by-label` reads OCR rows that `.kiro/steering/contracts.md` does not list for the Researcher.
5. `docs/kiro-inputs/orchestrator.md` lines 14, 22, 25 predate `/identify` and `user_identification`.
6. `python3 scripts/kiro/traceability.py` exits 1: `identify-by-label` tasks write ranges ("2.1 to 2.4") that the checker does not read.
7. `.kiro/specs/manual-order-check/requirements.md` line 9 counts only `translate` steps as "comes out"; invariant 4 in `contracts.md` says "removes".
8. The bluetooth manifest credits the spudger differently from `assets/ASSETS.md` line 22.
9. `schemas/examples/hdd_demo/scene_plan.json` lines 66 and 118-124 top out above `z = d` (26.1).
10. `templates/categories/drive_25.json` and `wifi_router.json`: `magnets_sharp_glass` hazards without `required_step`.
11. `templates/categories/pc_fan.json` line 70 names the wrong stage as the source of a hazard.
12. `schemas/common.schema.json` line 30 gives `templates/hdd_35.json`; the real path is `templates/categories/hdd_35.json`.

None was fixed in the PR that recorded this run: `schemas/`, `templates/` and the examples were outside its paths.

## Found by the agent -> fixed -> re-run

Branch `kiro/contract-fixes`, one commit per finding or tight group. I checked each finding against the files first; all
twelve were real. Checks after the changes: `schemas/check.py` (14 schemas, 46 data files, 0 errors), `traceability.py`
(every criterion of every spec covered), `scripts/kiro` tests (67 passed), the backend suite on the cloud build box
(1222 passed).

| # | Finding | Verdict | Commit | Still reported after the re-run? |
|---|---|---|---|---|
| 1 | bluetooth_speaker explode vectors all length 1 | fixed: the manifest values are now what `explode_vectors()` returns for the plan (1, 2/3, 1/3) | `679ab86` | no |
| 2 | pc_fan explode vectors both length 1 | fixed: both 0.5 (frame 1/2, connector's own share 1 - 1/2) | `679ab86` | no |
| 3 | `label_read_consistent` wording differs | fixed: the spec and the code agree (model on 2 frames, brand on one), so the schema description, `architecture.md` and `demo-project.md` were corrected | `a4a5e24` | no |
| 4 | identify spec reads inputs `contracts.md` does not list | fixed in `contracts.md` (Researcher also reads the OCR rows; the pause takes a typed model) | `17efb02` | no |
| 5 | orchestrator input predates `/identify` | fixed: `user_identification` kind, `/identify` in the pause endpoints, no Detector rerun after a typed answer | `17efb02` | no |
| 6 | traceability checker fails on identify-by-label | fixed in the checker, not the spec: it reads `2.1 to 2.4` and `Validates:`; this also cleared `label-aware-frames`, which had the same gap (15 criteria) | `11bc86f` | no |
| 7 | manual-order-check counts only `translate` as "comes out" | fixed: `fade_out` counts too, in the spec, the design and `checks.py` (as `rules.py` already did); one new test fails without the change | `be9d84d` | no |
| 8 | bluetooth manifest credits the spudger differently from `ASSETS.md` | fixed: the manifest carries the credit of `assets/spudger.json` and the real size; the plan puts the tool at z 4.2 as `hdd_demo` does; `ASSETS.md` lists the user | `69327f6` | no |
| 9 | hdd_demo lid label and screws above the envelope | not a bug in the plan: the Modeler and the worker allow 10% of each dimension, so the plan is valid; the schema and `blender.md` text now say so. Plan, fixtures and baked model are unchanged | `9786c94` | no |
| 10 | `magnets_sharp_glass` hazards without `required_step` | fixed: 7 hazards (drive_25 4, wifi_router 1, and smartphone 2, which the agent had not listed) | `59d2430` | no |
| 11 | pc_fan note names the wrong stage | fixed | `381aff2` | no |
| 12 | `common.schema.json` gives `templates/hdd_35.json` | left: it is a wrong example path, but the text is a field description that reaches the keyed `output_schema` through `backend/contracts/`. Changing it moved the researcher fixture key and `test_segment_one_stores_the_recorded_outputs_and_pauses__slice_s1` failed with a missing fixture. Needs a re-record of the teardown and researcher fixtures | none | yes, reported again |

**Re-run.** Same agent, same prompt, same model, run twice with `scripts/kiro/run_headless.py`
(`runs/2026-12-04-contract-reviewer-after-fixes-attempt1.md`, then `runs/2026-12-04-contract-reviewer-after-fixes.md`).
Before: 12 findings. After: 8 findings in the first run and 4 in the second. Neither repeats any of findings 1 to 11;
the second repeats finding 12 and the first does not mention it.

Read this count with its limit. In both re-runs the model started its shell calls with `cd <repo> && ...`, the agent's
permission rule refused them, and this time it did not retry with the `cwd` parameter as it did in the first run. So
neither re-run ran `schemas/check.py` or `traceability.py`; both reviewed by reading files and say so in their replies.
The original run ran both checkers. I ran both checkers myself (above), so the two numbers are not the same kind of count.
The new findings in the re-runs are not caused by these changes and are left: an inferred part's `source` against
`contracts.md` invariant 3 (a judgment call), the two newer confidence weights missing from the `researcher` spec, "a photo
of the label" promised at the confirm pause with no endpoint, and, in the first run only, smaller items in `blender.md`,
`web-client.md`, `SLICE.md`, `tech.md`, and the six screws drawn on the hdd_demo `platter_clamp` against a count of 3 (the
demo plan stays as it is).

## Reproduce

```bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
python3 scripts/kiro/run_headless.py --agent e-waste-dev --trust-tools read,write,shell \
  --out docs/kiro/runs/example.md -- "your prompt"
uv run --with pytest --with jsonschema pytest -q scripts/kiro
```
