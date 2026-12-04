# e-waste contracts

This power is for work on the typed hand-offs between the e-waste pipeline stages. The JSON Schemas in `schemas/` are
the single source of truth; the Pydantic models, the TypeScript types, the examples and the Kiro specs follow them.

## What it covers

- Running the schema check (`schemas/check.py`): every schema against the 2020-12 metaschema, every `$ref`, every file in
  `schemas/examples/` and every category template in `templates/categories/`.
- Running the spec traceability check (`scripts/kiro/traceability.py`): every acceptance criterion in a spec's
  `requirements.md` must be named by its `tasks.md` or `design.md`.
- The pipeline stage order and the eight invariants, in `dev.kiro/steering/contract-workflow.md`.

## Where to start

- "Check that a schema and its example agree" -> the `check-contracts` skill.
- "Is every requirement covered by a task?" -> the `check-traceability` skill.

Both skills only read. They never edit a schema, an example or a spec; they report which file and which path disagree.
Run them from the repository root.
