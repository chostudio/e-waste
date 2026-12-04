# Headless run: contract-reviewer

Command (run in the repo root, kiro-cli 3.7.1):

```
kiro-cli chat --agent-engine v3 --no-interactive --trust-workspace --output-format stream-json --model claude-haiku-5.5 --trust-tools=read --agent contract-reviewer "Reply with one line: your agent name. Edit nothing."
```

Exit code: 0

## Agents Kiro listed for this workspace

Workspace (.kiro/agents/): blender-dev, contract-reviewer, e-waste-dev. Bundled and global agents not listed: 22.

## Context files Kiro loaded for the agent

- .kiro/steering/product.md
- .kiro/steering/structure.md
- .kiro/steering/tech.md
- .kiro/steering/product.md
- .kiro/steering/tech.md
- .kiro/steering/structure.md
- .kiro/steering/contracts.md
- .kiro/steering/safety-policy.md
- .kiro/steering/testing.md
- schemas/verified_product.schema.json
- schemas/user_inventory.schema.json
- schemas/user_identification.schema.json
- schemas/step_graph.schema.json
- schemas/scene_plan.schema.json
- schemas/safety_report.schema.json
- schemas/parts_list.schema.json
- schemas/model_manifest.schema.json
- schemas/disposal_handoff.schema.json
- schemas/detection_result.schema.json
- schemas/common.schema.json
- schemas/chosen_build.schema.json
- schemas/category_template.schema.json
- schemas/build_ideas.schema.json

## Events, in order

- hook: usage-log [usage-log.json] completed

## Agent reply

Kiro, the contract reviewer for the e-waste pipeline.
