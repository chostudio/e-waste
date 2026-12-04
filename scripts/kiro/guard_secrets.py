"""PreToolUse guard: block agent writes to files that hold secrets or decide what git ignores, through a write tool
or through a shell command.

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
# shortcut: a shell command is checked by words, not parsed. A script that builds the file name at run time gets
# through; the guard stops the plain redirect, tee, cp, mv, rm, sed -i and python open() cases. Upgrade to a
# sandbox or a filesystem permission rule if the agent must be kept out of these paths against intent.
WRITE_OP = re.compile(r">|\btee\b|\bsed\s+-i|\b(cp|mv|dd|truncate|touch|ln|install|rm)\b|\bopen\(|\bwrite_text\b")
FD_REDIRECT = re.compile(r"\d*>&\d")
WORDS = re.compile(r"[\s'\"`;|&()<>=,]+")


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)


def shell_hit(command: str) -> str | None:
    """The guarded file a shell command writes to, or None. Reads such as `cat .env` pass."""
    if not WRITE_OP.search(FD_REDIRECT.sub("", command)):
        return None
    return next((w for w in WORDS.split(command) if GUARDED.search(w) and not ALLOWED.search(w)), None)


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        # Fail closed: a guard that cannot read the event must not silently allow the write.
        print("Blocked: guard-secrets could not parse the tool event; check the hook's stdin format.", file=sys.stderr)
        return 2
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    hit = shell_hit(command) if isinstance(command, str) else None
    if hit:
        print(
            f"Blocked: this shell command writes '{hit}', which holds secrets or git ignore rules. "
            "Put secrets in SSM Parameter Store (/app/e-waste/*) and ask a human to edit ignore files.",
            file=sys.stderr,
        )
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
