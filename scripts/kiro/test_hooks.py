"""Tests for the Kiro hook scripts. Run: uv run --with pytest pytest scripts/kiro -q"""

import json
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
