"""PostFileSave hook: after the agent edits backend/agents/<stage>/prompt.md, run that stage's tests in replay mode.

Kiro passes the event as JSON on stdin, and the saved path is one of its string values. For a manual run, pass the
prompt paths as arguments instead. The script runs `uv run -q pytest -q agents/<stage>` inside backend/ with
LLM_PROVIDER=replay, so it never calls a model.

A changed prompt changes the canonical request, so fixtures recorded with the old prompt no longer match: the
failure names the stage and the request hash. Recording a new fixture is a deliberate human step; never edit the
test to make it pass.

Exit 0 when the tests pass or backend/ does not exist yet. Exit 1 otherwise; stderr then reaches the agent.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

PROMPT = re.compile(r"(?:^|/)backend/agents/([a-z_]+)/prompt\.md$")
BACKEND = Path("backend")
NO_TESTS_COLLECTED = 5  # pytest's exit code when it finds no tests
TAIL_LINES = 60


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)


def stages(values) -> set[str]:
    found: set[str] = set()
    for value in strings(values):
        match = PROMPT.search(value.strip())
        if match:
            found.add(match.group(1))
    return found


def command(stage: str | None) -> list[str]:
    return ["uv", "run", "-q", "pytest", "-q", f"agents/{stage}" if stage else "agents"]


def tail(text: str) -> str:
    return "\n".join(text.strip().splitlines()[-TAIL_LINES:])


def run_stage(stage: str | None) -> int:
    label = f"stage '{stage}'" if stage else "every stage"
    env = {**os.environ, "LLM_PROVIDER": "replay"}
    try:
        result = subprocess.run(command(stage), cwd=BACKEND, env=env, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        print("replay-on-prompt-change: uv is not installed, so the replay tests could not run.", file=sys.stderr)
        return 1
    output = tail(result.stdout + result.stderr)
    if result.returncode == 0:
        print(f"replay-on-prompt-change: replay tests pass for {label}.")
        return 0
    if result.returncode == NO_TESTS_COLLECTED:
        print(
            f"replay-on-prompt-change: no tests found for {label}. "
            f"Add replay-mode tests under backend/agents/{stage or '<stage>'}/tests/.",
            file=sys.stderr,
        )
        return 1
    print(
        f"replay-on-prompt-change: replay tests fail for {label}.\n{output}\n"
        "A missing fixture after a prompt edit is expected: a human records it with `manage.py record_stage` (LLM_RECORD=1 and a live provider). "
        "Fix the code or the prompt, never the test.",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not (BACKEND / "pyproject.toml").is_file():
        print("replay-on-prompt-change: backend/ is not built yet; nothing to test.")
        return 0
    if args:
        found = stages(args)
        if not found:
            print(
                "replay-on-prompt-change: no argument is a backend/agents/<stage>/prompt.md path: " + ", ".join(args),
                file=sys.stderr,
            )
            return 2
    else:
        try:
            found = stages(json.loads(sys.stdin.read()))
        except json.JSONDecodeError:
            found = set()  # unknown event shape: fall back to every stage's tests
    status = 0
    for stage in sorted(found) or [None]:
        status |= run_stage(stage)
    return status


if __name__ == "__main__":
    sys.exit(main())
