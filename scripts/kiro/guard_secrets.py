"""PreToolUse guard: block agent writes to files that hold secrets or decide what git ignores.

Kiro passes the tool call as JSON on stdin. The exact shape differs per tool, so this walks every
string value and treats anything that looks like a path to a guarded file as a hit. Exit code 2
blocks the tool call; stderr tells the agent why.
"""

import json
import re
import sys

GUARDED = re.compile(
    r"(^|/)(\.env(\.[\w-]+)?|kubeconfig|credentials(\.json)?|\.gitignore|id_[a-z0-9_]+|[\w-]+\.pem|[\w-]+\.key)$"
)
ALLOWED = re.compile(r"(^|/)\.env\.example$")


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        # Fail closed: a guard that cannot read the event must not silently allow the write.
        print("Blocked: guard-secrets could not parse the tool event; check the hook's stdin format.", file=sys.stderr)
        return 2
    for value in strings(event):
        candidate = value.strip()
        if "\n" in candidate or len(candidate) > 300:
            continue
        if GUARDED.search(candidate) and not ALLOWED.search(candidate):
            print(
                f"Blocked: '{candidate}' holds secrets or git ignore rules. "
                "Put secrets in SSM Parameter Store (/app/e-waste/*) and ask a human to edit ignore files.",
                file=sys.stderr,
            )
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
