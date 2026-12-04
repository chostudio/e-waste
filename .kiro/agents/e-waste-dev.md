---
# Format: Kiro CLI V3 / IDE 1.0 custom agent, Markdown (https://kiro.dev/docs/custom-agents/configuration-reference/).
# Loaded and run with kiro-cli 3.7.1 on 2026-12-04; see docs/kiro/proof.md.
name: e-waste-dev
description: General project agent for e-waste. Reads and edits the repo, runs the project checks, and carries four agent-scoped hooks that call the scripts in scripts/kiro/.
tools: ["read", "write", "shell"]
includeMcpJson: false
includePowers: false
resources:
  - file://.kiro/steering/product.md
  - file://.kiro/steering/tech.md
  - file://.kiro/steering/structure.md
  - file://.kiro/steering/testing.md
permissions:
  rules:
    - capability: shell
      match: ["git status*", "git diff*", "git log*", "bash scripts/kiro/*", "python3 scripts/kiro/*", "uv run *"]
      effect: allow
    - capability: shell
      match: ["git push*", "git reset*", "git checkout*", "rm -rf*", "sudo *"]
      effect: deny
hooks:
  # Blocks writes to .env, credentials, keys and .gitignore. Exit code 2 blocks the tool call.
  - name: e-waste-dev-guard-secrets
    trigger: PreToolUse
    matcher: write
    action:
      type: command
      command: python3 scripts/kiro/guard_secrets.py
    timeout: 10
  # The same guard for shell commands (a redirect to .env would otherwise get past a write-only matcher).
  - name: e-waste-dev-guard-secrets-shell
    trigger: PreToolUse
    matcher: shell
    action:
      type: command
      command: python3 scripts/kiro/guard_secrets.py
    timeout: 10
  # Appends a row to docs/kiro/usage-log.md when the turn changed files.
  - name: e-waste-dev-usage-log
    trigger: Stop
    action:
      type: command
      command: bash scripts/kiro/usage-log.sh
    timeout: 15
  # Fast mode: schema check and ruff only, 0.25 s by hand. The full suite stays in the PostTaskExec hook.
  - name: e-waste-dev-post-task-checks
    trigger: Stop
    action:
      type: command
      command: KIRO_FAST=1 bash scripts/kiro/post-task.sh
    timeout: 60
welcomeMessage: "e-waste-dev ready. Writes to .env, credentials and .gitignore are blocked; each turn that changes files is logged."
---

You work on the e-waste repo: a pipeline that turns a photo of an old gadget into a disassembly and assembly guide.

Follow the steering files in your context. Contracts live in `schemas/`; change a schema, an example and the specs that name it together. Stage files by explicit path, never `git add -A`. Never write secrets, AWS ids, IP addresses or e-mail addresses into a file; secrets belong in SSM Parameter Store.

After a change, run `bash scripts/kiro/post-task.sh` with `KIRO_FAST=1` for the quick check. The full suite takes over two minutes.
