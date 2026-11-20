#!/usr/bin/env bash
# Regenerate backend/contracts/ (Pydantic v2 models) from schemas/*.schema.json.
# Run from the repo root after any schema change: bash scripts/gen_contracts.sh
# The output is never edited by hand (.kiro/steering/structure.md, "Generated code stays generated").
set -euo pipefail
cd "$(dirname "$0")/.."
work="$(mktemp -d)"
trap 'rm -r "$work"' EXIT
# Only the schemas: schemas/ also holds check.py and the examples, which are data, not schemas.
mkdir "$work/in"
cp schemas/*.schema.json "$work/in/"
(cd backend && uv run -q datamodel-codegen \
  --input "$work/in" --input-file-type jsonschema \
  --output "$work/out" --output-model-type pydantic_v2.BaseModel \
  --target-python-version 3.12 --use-annotated --disable-timestamp --formatters ruff-format)
find backend/contracts -maxdepth 1 -name '*.py' -delete 2>/dev/null || true
mkdir -p backend/contracts
cp "$work"/out/*.py backend/contracts/
echo "backend/contracts: $(ls backend/contracts/*.py | wc -l | tr -d ' ') modules"
