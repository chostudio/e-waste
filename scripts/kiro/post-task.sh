#!/usr/bin/env bash
# Checks run by the post-task-checks Kiro hook. Each block runs only once that part of the repo exists,
# so the hook is useful from the first spec task. Everything runs with LLM_PROVIDER=replay: no model spend.
set -uo pipefail
export LLM_PROVIDER=replay
status=0
# KIRO_FAST=1 (set by the e-waste-dev agent's Stop hook): lint and schema checks only, about 2 s. The backend
# suite alone takes over 2 minutes, which is longer than a Stop hook may run. Without it, every check runs.
fast=${KIRO_FAST:-0}

uv run -q --with jsonschema python schemas/check.py || status=1

if [ -f backend/pyproject.toml ]; then
  (cd backend && uv run -q ruff check . && { [ "$fast" = 1 ] || uv run -q pytest -q; }) || status=1
fi

# The worker's rules that need no Blender. The bake tests in the same folder skip themselves without bpy.
if [ -f blender/worker.py ]; then
  (cd blender && uv run -q --no-project --with ruff ruff check . \
    && { [ "$fast" = 1 ] || uv run -q --no-project --with pytest --with hypothesis pytest -q tests; }) || status=1
fi

if [ "$fast" != 1 ] && [ -f web/package.json ]; then
  (cd web && npx --no-install tsc --noEmit && npm test --silent --if-present) || status=1
fi

exit "$status"
