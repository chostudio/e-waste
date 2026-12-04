---
name: check-contracts
description: Check that the JSON Schemas in schemas/, their examples and the category templates agree. Use when a schema, an example in schemas/examples/ or a template in templates/categories/ changed, or when asked whether a schema (PartsList, ScenePlan, StepGraph, SafetyReport and so on) and its example match.
---

# Check the contracts

Run from the repository root:

```bash
uv run --with jsonschema python schemas/check.py
```

It validates each `schemas/*.schema.json` against the 2020-12 metaschema, resolves every `$ref`, validates each
`schemas/examples/<scenario>/<schema_name>.json` against `<schema_name>.schema.json`, and validates each file in
`templates/categories/` against `category_template.schema.json` (its `category` must equal the file stem).

## Steps

1. Read the schema the user names (`schemas/<name>.schema.json`) and its example(s) under `schemas/examples/*/<name>.json`.
2. Run the command above and read the last line: `N schemas, M data files, E errors`. Exit code 0 means E is 0.
3. For each `SCHEMA ...` or `DATA ...` line, report `file at /json/path: message`. Do not edit anything.
4. If E is 0, say so, and give the counts. Do not claim more than the checker proves: it checks shape, not the eight
   invariants in `dev.kiro/steering/contract-workflow.md`, which the property tests in `backend/` cover.
