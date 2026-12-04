"""Run one kiro-cli prompt headless and save a scrubbed, readable transcript.

    python3 scripts/kiro/run_headless.py --agent e-waste-dev --out docs/kiro/runs/x.md \
        --trust-tools read,write -- "the prompt"

Runs `kiro-cli chat --agent-engine v3 --no-interactive --output-format stream-json` in the repo root and folds the
event stream into: the exact command, the agent roster Kiro reports, each hook event (name, source file, status),
each tool call with its status and output, and the agent's reply. Private ids are replaced before anything is
written, so the transcript can be committed. Thinking chunks are left out.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Twelve-digit account ids, instance, security group and AMI ids, e-mail and IPv4 addresses. A name that no shape
# matches (an IAM user, a key name) goes in the SCRUB_EXTRA environment variable as a regex, never in this file.
PRIVATE = re.compile(
    r"\b\d{12}\b|i-0[0-9a-f]{16}|sg-0[0-9a-f]+|ami-0[0-9a-f]+|[\w.+-]+@[\w-]+\.[\w.]+|\b\d{1,3}(?:\.\d{1,3}){3}\b"
)


def scrub(text: str) -> str:
    text = text.replace(str(ROOT), "<repo>").replace(str(Path.home()), "~")
    text = PRIVATE.sub("<scrubbed>", text)
    extra = os.environ.get("SCRUB_EXTRA")
    return re.sub(extra, "<scrubbed>", text) if extra else text


def fold(lines):
    """Turn stream-json lines into (roster, events, reply). events keep their order."""
    roster, events, reply, context = [], [], [], []
    for line in lines:
        try:
            update = json.loads(line).get("data", {}).get("update", {})
        except json.JSONDecodeError:
            continue
        kind = update.get("sessionUpdate")
        meta = update.get("_meta", {}).get("kiro", {})
        if kind == "config_option_update" and not roster:
            for option in update.get("configOptions", []):
                if option.get("id") == "mode":
                    for item in option.get("options", []):
                        source = item.get("_meta", {}).get("kiro", {}).get("source", "?")
                        roster.append((item.get("value"), source))
        elif kind == "session_info_update" and "breakdown" in meta:
            items = meta["breakdown"].get("contextFiles", {}).get("items", [])
            context = [item.get("name", "?") for item in items] or context
        elif kind == "agent_message_chunk":
            reply.append(update.get("content", {}).get("text", ""))
        elif kind == "tool_call":
            events.append(f"tool_call: {update.get('title')} {json.dumps(update.get('rawInput', {}))[:200]}")
        elif kind == "tool_call_update" and update.get("status") in ("completed", "failed"):
            out = json.dumps(update.get("rawOutput", ""))[:400]
            events.append(f"tool_result: {update.get('title')} -> {update['status']}: {out}")
        elif kind == "session_info_update" and "hook" in meta:
            hook = meta["hook"]
            events.append(f"hook: {hook.get('name')} [{Path(hook['hookId'].split('#')[0]).name}] {hook.get('status')}")
    deduped = [e for i, e in enumerate(events) if i == 0 or e != events[i - 1]]
    return roster, deduped, "".join(reply), context


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent")
    parser.add_argument("--model", default="claude-haiku-5.5")
    parser.add_argument("--trust-tools", default="read")
    parser.add_argument("--out", required=True)
    parser.add_argument("prompt", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    prompt = " ".join(a for a in args.prompt if a != "--")
    cmd = ["kiro-cli", "chat", "--agent-engine", "v3", "--no-interactive", "--trust-workspace",
           "--output-format", "stream-json", "--model", args.model, f"--trust-tools={args.trust_tools}"]
    if args.agent:
        cmd += ["--agent", args.agent]
    proc = subprocess.run(cmd + [prompt], cwd=ROOT, capture_output=True, text=True, check=False)
    roster, events, reply, context = fold(proc.stdout.splitlines())
    shown = " ".join(cmd) + ' "' + prompt + '"'
    workspace = [name for name, source in roster if source == "workspace"]
    body = [
        f"# Headless run: {args.agent or 'default agent'}", "",
        "Command (run in the repo root, kiro-cli 3.7.1):", "", "```", shown, "```", "",
        f"Exit code: {proc.returncode}", "",
        "## Agents Kiro listed for this workspace", "",
        f"Workspace (.kiro/agents/): {', '.join(workspace) or 'none'}. "
        f"Bundled and global agents not listed: {len(roster) - len(workspace)}.", "",
        "## Context files Kiro loaded for the agent", "", *[f"- {name}" for name in context], "",
        "## Events, in order", "", *[f"- {e}" for e in events], "",
        "## Agent reply", "", reply.strip(), "",
    ]
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(scrub("\n".join(body)))
    print(f"wrote {args.out}; exit {proc.returncode}; {len(events)} events")
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
