"""Tests for the Kiro hook scripts. Run: uv run --with pytest pytest scripts/kiro -q"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import traceability


def run_guard(stdin: str) -> int:
    return subprocess.run(
        [sys.executable, str(HERE / "guard_secrets.py")], input=stdin, text=True, capture_output=True, check=False
    ).returncode


@pytest.mark.parametrize("path", ["backend/.env", ".env.production", "deploy/kubeconfig", ".gitignore", "certs/tls.key", "id_ed25519"])
def test_guard_blocks_secret_paths(path):
    assert run_guard(json.dumps({"tool": "fsWrite", "input": {"path": path, "text": "x"}})) == 2


@pytest.mark.parametrize("path", ["backend/app.py", ".env.example", "web/src/env.ts", "docs/keys.md"])
def test_guard_allows_ordinary_paths(path):
    assert run_guard(json.dumps({"input": {"path": path, "text": "line one\nline two"}})) == 0


@pytest.mark.parametrize(
    "command",
    ["printf 'X=1\\n' > .env.test-hook", "echo hi >> backend/.env", "cp .env.example .env", "tee deploy/kubeconfig < x", "rm .gitignore"],
)
def test_guard_blocks_shell_writes_to_secret_paths(command):
    assert run_guard(json.dumps({"tool_name": "execute_bash", "tool_input": {"command": command}})) == 2


@pytest.mark.parametrize("command", ["cat .env", "grep X .gitignore 2>&1", "echo hi > notes.txt", "cp .env.example .env.local.example"])
def test_guard_allows_shell_reads_and_ordinary_writes(command):
    assert run_guard(json.dumps({"tool_name": "execute_bash", "tool_input": {"command": command}})) == 0


@pytest.mark.parametrize("stdin", ["", "not json", "{truncated"])
def test_guard_fails_closed_on_unreadable_event(stdin):
    assert run_guard(stdin) == 2


REQUIREMENTS = """# Requirements

## Introduction
1. Context item, not a criterion.

### Requirement 1
#### Acceptance Criteria
1. WHEN a THE system SHALL b
2. WHEN c THE system SHALL d

### Requirement 2
1. THE system SHALL e

## Non-Functional Requirements
1. Fast.
2. Cheap.
"""


def test_criteria_only_inside_requirement_sections():
    assert traceability.criteria(REQUIREMENTS) == {"1.1", "1.2", "2.1"}


def test_references_from_tasks_and_design():
    text = "- [ ] 1. Build it\n  - _Requirements: 1.1, 2.1_\n**Validates: Requirements 1.2**"
    assert traceability.references(text) == {"1.1", "1.2", "2.1"}


def test_main_reports_gap_and_exit_code(tmp_path, monkeypatch, capsys):
    spec = tmp_path / ".kiro" / "specs" / "demo"
    spec.mkdir(parents=True)
    (spec / "requirements.md").write_text(REQUIREMENTS)
    (spec / "tasks.md").write_text("- [ ] 1. x\n  - _Requirements: 1.1, 2.1_\n")
    monkeypatch.chdir(tmp_path)
    assert traceability.main() == 1
    assert "demo: no task or property covers 1.2" in capsys.readouterr().err
    (spec / "tasks.md").write_text("- [ ] 1. x\n  - _Requirements: 1.1, 1.2, 2.1_\n")
    assert traceability.main() == 0


GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]


def usage_rows(repo: Path) -> list[list[str]]:
    log = repo / "docs" / "kiro" / "usage-log.md"
    if not log.exists():
        return []
    return [[c.strip() for c in line.split("|")[1:-1]] for line in log.read_text().splitlines() if line.startswith("| 20")]


def test_usage_log_counts_only_what_each_turn_changed(tmp_path):
    def git(*args):
        subprocess.run([*GIT, *args], cwd=tmp_path, check=True, capture_output=True)

    def turn():
        subprocess.run(["bash", str(HERE / "usage-log.sh")], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    (tmp_path / "work.txt").write_text("v1\n")
    git("add", "work.txt")
    git("commit", "-q", "-m", "init")
    turn()
    assert usage_rows(tmp_path) == []  # a clean tree is not a change

    (tmp_path / "work.txt").write_text("v2\n")
    turn()
    assert [r[2] for r in usage_rows(tmp_path)] == ["1"]

    git("commit", "-q", "-am", "work")  # the log stays untracked and dirty
    turn()
    turn()
    assert len(usage_rows(tmp_path)) == 1  # empty turns append nothing, whatever git status shows

    (tmp_path / "work.txt").write_text("v3\n")
    turn()
    (tmp_path / "work.txt").write_text("v4\n")  # same file, still " M" in git status
    (tmp_path / ".kiro" / "specs" / "ideator").mkdir(parents=True)
    (tmp_path / ".kiro" / "specs" / "ideator" / "tasks.md").write_text("- [ ] 1. x\n")
    turn()
    assert [(r[2], r[3]) for r in usage_rows(tmp_path)] == [("1", "-"), ("1", "-"), ("2", "ideator")]


# The hook files themselves: the v1 schema from https://kiro.dev/docs/hooks.md, matchers that fire where they should.
# HOOK_FIELDS is that page's field reference (enabled and confirm included); TRIGGERS are the PascalCase names that
# https://kiro.dev/docs/ide/whats-new-v1/hooks/ maps the IDE triggers to, plus PreCompact and PostCompact from
# https://kiro.dev/docs/hooks/types/. Checked against those pages on 2026-11-09; docs/research/evidence/02-kiro.json
# does not quote these lists yet. kiro-cli 3.7.1 loaded and fired the hook files on 2026-12-04 (docs/kiro/proof.md).

ROOT = HERE.parent.parent
HOOK_FILES = sorted((ROOT / ".kiro" / "hooks").glob("*.json"))
HOOK_FIELDS = {"name", "description", "trigger", "matcher", "action", "timeout", "enabled", "confirm"}
TRIGGERS = {
    "SessionStart", "Stop", "UserPromptSubmit", "PreTaskExec", "PostTaskExec", "PreToolUse", "PostToolUse",
    "PostFileCreate", "PostFileSave", "PostFileDelete", "PreCompact", "PostCompact",
}


def hooks_by_name() -> dict[str, dict]:
    return {h["name"]: h for path in HOOK_FILES for h in json.loads(path.read_text())["hooks"]}


@pytest.mark.parametrize("path", HOOK_FILES, ids=lambda p: p.name)
def test_hook_files_follow_the_v1_schema(path):
    body = json.loads(path.read_text())
    assert set(body) == {"version", "hooks"} and body["version"] == "v1"
    for hook in body["hooks"]:
        assert set(hook) <= HOOK_FIELDS, set(hook) - HOOK_FIELDS
        assert hook["trigger"] in TRIGGERS
        assert hook["action"]["type"] == "command", "agent actions spend credits"
        assert set(hook["action"]) == {"type", "command"}
        if "matcher" in hook:
            re.compile(hook["matcher"])
        script = re.search(r"scripts/kiro/\S+|schemas/check\.py", hook["action"]["command"])
        assert script and (ROOT / script.group(0)).is_file(), hook["action"]["command"]


@pytest.mark.parametrize(
    "path, fires",
    [
        ("schemas/parts_list.schema.json", True),
        ("schemas/examples/hdd_demo/parts_list.json", True),
        ("templates/categories/hdd_35.json", True),
        ("/home/dev/e-waste/templates/categories/pc_fan.json", True),
        ("templates/dimensions/hdd_35.json", False),
        ("schemas/check.py", False),
    ],
)
def test_validate_contracts_covers_schemas_and_templates(path, fires):
    assert bool(re.search(hooks_by_name()["validate-contracts"]["matcher"], path)) is fires


@pytest.mark.parametrize(
    "path, fires",
    [
        ("backend/agents/ideator/prompt.md", True),
        ("/home/dev/e-waste/backend/agents/safety/prompt.md", True),
        ("backend/agents/ideator/run.py", False),
        ("backend/agents/llm/README.md", False),
    ],
)
def test_replay_hook_fires_only_on_stage_prompts(path, fires):
    assert bool(re.search(hooks_by_name()["replay-on-prompt-change"]["matcher"], path)) is fires


# Custom agents: Markdown with YAML front matter (Kiro's custom-agent docs); every resource must exist.

AGENT_FILES = sorted((ROOT / ".kiro" / "agents").glob("*.md"))


def front_matter(text: str) -> list[str]:
    assert text.startswith("---\n")
    return text.split("---\n", 2)[1].splitlines()


@pytest.mark.parametrize("path", AGENT_FILES, ids=lambda p: p.name)
def test_agent_resources_exist_and_name_matches_file(path):
    lines = front_matter(path.read_text())
    assert f"name: {path.stem}" in lines
    resources = [line.split("file://", 1)[1] for line in lines if line.strip().startswith("- file://")]
    assert any(r.startswith(".kiro/steering/") for r in resources), "an agent loads steering only through resources"
    for resource in resources:
        if any(ch in resource for ch in "*?["):
            assert any(p.is_file() for p in ROOT.glob(resource)), resource
        else:
            assert (ROOT / resource).is_file(), resource


def test_e_waste_dev_inline_hooks_call_existing_scripts():
    lines = front_matter((ROOT / ".kiro" / "agents" / "e-waste-dev.md").read_text())
    commands = [line.split("command:", 1)[1] for line in lines if line.strip().startswith("command:")]
    assert len(commands) == 4, "guard-secrets (write and shell), usage-log and post-task-checks"
    for command in commands:
        script = next(word for word in command.split() if word.startswith("scripts/kiro/"))
        assert (ROOT / script).is_file(), script


def test_post_task_fast_mode_skips_the_slow_suites():
    result = subprocess.run(
        ["bash", "scripts/kiro/post-task.sh"], cwd=ROOT, env={**os.environ, "KIRO_FAST": "1"},
        capture_output=True, text=True, timeout=60, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert " passed in " not in result.stdout, "fast mode must not run pytest"


def test_run_headless_scrub_replaces_private_shapes():
    import run_headless

    text = "acct 123456789012, i-0123456789abcdef0, sg-0abc123, ami-0abc123, a@b.com, 10.1.2.3"
    assert "<scrubbed>" in run_headless.scrub(text)
    assert not re.search(r"\d{12}|i-0|sg-0|ami-0|@|\d+\.\d+\.\d+\.\d+", run_headless.scrub(text))
