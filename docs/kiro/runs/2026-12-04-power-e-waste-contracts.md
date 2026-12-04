# Headless run: default agent

Command (run in the repo root, kiro-cli 3.7.1):

```
kiro-cli chat --agent-engine v3 --no-interactive --trust-workspace --output-format stream-json --model claude-sonnet-5.5 --trust-tools=read,shell,kiro_powers "Check that the PartsList schema and its example agree. Edit nothing."
```

Exit code: 0

## Agents Kiro listed for this workspace

Workspace (.kiro/agents/): blender-dev, contract-reviewer, e-waste-dev. Bundled and global agents not listed: 22.

## Context files Kiro loaded for the agent

- .kiro/steering/product.md
- .kiro/steering/structure.md
- .kiro/steering/tech.md
- mcp:context7/skill://context7-mcp/SKILL.md#70bf3d23dacce817

## Events, in order

- tool_call: Kiro Powers {"id": "plugin::e-waste-contracts::skill::check-contracts"}
- tool_result: Kiro Powers -> completed: {"response": "---\nname: check-contracts\ndescription: Check that the JSON Schemas in schemas/, their examples and the category templates agree. Use when a schema, an example in schemas/examples/ or a template in templates/categories/ changed, or when asked whether a schema (PartsList, ScenePlan, StepGraph, SafetyReport and so on) and its example match.\n---\n\n# Check the contracts\n\nRun from th
- hook: guard-secrets-shell [guard-secrets.json] completed
- tool_call: Run Command {"command": "ls schemas schemas/examples | head -60", "run_in_background": false}
- tool_result: Run Command -> completed: {"output": "schemas:\nbuild_ideas.schema.json\ncategory_template.schema.json\ncheck.py\nchosen_build.schema.json\ncommon.schema.json\ndetection_result.schema.json\ndisposal_handoff.schema.json\nexamples\nmodel_manifest.schema.json\nparts_list.schema.json\nsafety_report.schema.json\nscene_plan.schema.json\nstep_graph.schema.json\nuser_identification.schema.json\nuser_inventory.schema.json\nverified
- hook: guard-secrets-shell [guard-secrets.json] completed
- tool_call: Run Command {"command": "ls schemas/examples/*/parts_list.json; uv run --with jsonschema python schemas/check.py 2>&1 | tail -30", "run_in_background": false}
- tool_result: Run Command -> completed: {"output": "schemas/examples/bluetooth_speaker/parts_list.json\nschemas/examples/hdd_demo/parts_list.json\nschemas/examples/pc_fan/parts_list.json\nschemas/examples/swollen_power_bank/parts_list.json\n14 schemas, 46 data files, 0 errors\n", "exitCode": 0, "message": "Output:\nschemas/examples/bluetooth_speaker/parts_list.json\nschemas/examples/hdd_demo/parts_list.json\nschemas/examples/pc_fan/part
- hook: usage-log [usage-log.json] completed

## Agent reply

I ran `uv run --with jsonschema python schemas/check.py` from the repo root. It printed `14 schemas, 46 data files, 0 errors`, so the PartsList schema and its examples agree.

- **Schema:** `schemas/parts_list.schema.json` passes the 2020-12 metaschema check, and all its `$ref`s resolve.
- **Examples:** the four `parts_list.json` files validate against it. They are in `bluetooth_speaker`, `hdd_demo`, `pc_fan` and `swollen_power_bank` under `schemas/examples/`.

The checker only tests shape. It doesn't test the eight invariants in the contract-workflow steering, such as whether every part has a source or an `inference` mark. The property tests in `backend/` cover those. I edited nothing.
