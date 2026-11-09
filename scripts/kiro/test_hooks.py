"""Tests for the Kiro hook scripts. Run: uv run --with pytest pytest scripts/kiro -q"""

import json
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
# does not quote these lists yet, and no Kiro run has loaded the files yet.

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
