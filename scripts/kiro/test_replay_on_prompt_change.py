"""Tests for the replay-on-prompt-change hook script. Run: uv run --with pytest pytest scripts/kiro -q"""

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import replay_on_prompt_change as hook


class FakeRun:
    """Stands in for subprocess.run: records each call and returns a set exit code."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.returncode = 0

    def __call__(self, cmd, **kwargs):
        self.calls.append({"cmd": cmd, **kwargs})
        return subprocess.CompletedProcess(cmd, self.returncode, stdout="collected 3 items\n", stderr="")


@pytest.fixture
def backend(tmp_path, monkeypatch):
    """A workspace whose backend/ exists, with subprocess.run recorded instead of executed."""
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "pyproject.toml").write_text("[project]\nname = 'backend'\n")
    monkeypatch.chdir(tmp_path)
    fake_run = FakeRun()
    monkeypatch.setattr(hook.subprocess, "run", fake_run)
    return fake_run


def send(monkeypatch, event) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(event if isinstance(event, str) else json.dumps(event)))


@pytest.mark.parametrize(
    "event, expected",
    [
        ({"filePath": "backend/agents/ideator/prompt.md"}, {"ideator"}),
        ({"event": {"paths": ["/home/dev/e-waste/backend/agents/safety/prompt.md"]}}, {"safety"}),
        ({"a": "backend/agents/manual/prompt.md", "b": "backend/agents/detector/prompt.md"}, {"manual", "detector"}),
        ({"filePath": "backend/agents/llm/run.py"}, set()),
        ({"filePath": "backend/agents/ideator/prompt.md.bak"}, set()),
        ({"filePath": "backend/agents/../prompt.md"}, set()),
    ],
)
def test_stages_found_in_any_event_shape(event, expected):
    assert hook.stages(event) == expected


def test_skips_quietly_before_backend_exists(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    send(monkeypatch, {"filePath": "backend/agents/ideator/prompt.md"})
    assert hook.main([]) == 0
    assert "not built yet" in capsys.readouterr().out


def test_runs_the_stage_tests_in_replay_mode(backend, monkeypatch):
    calls = backend.calls
    monkeypatch.setenv("LLM_PROVIDER", "bedrock")
    send(monkeypatch, {"filePath": "backend/agents/ideator/prompt.md"})
    assert hook.main([]) == 0
    assert [c["cmd"] for c in calls] == [["uv", "run", "-q", "pytest", "-q", "agents/ideator"]]
    assert calls[0]["cwd"] == Path("backend")
    assert calls[0]["env"]["LLM_PROVIDER"] == "replay"


def test_paths_as_arguments_skip_stdin(backend, monkeypatch):
    calls = backend.calls
    send(monkeypatch, "this would not parse")
    assert hook.main(["backend/agents/teardown/prompt.md"]) == 0
    assert calls[0]["cmd"][-1] == "agents/teardown"


def test_arguments_without_a_prompt_path_are_rejected(backend, monkeypatch, capsys):
    calls = backend.calls
    assert hook.main(["agents/detector/prompt.md"]) == 2
    assert calls == []
    assert "no argument is a backend/agents/<stage>/prompt.md path" in capsys.readouterr().err


def test_unreadable_event_runs_every_stage(backend, monkeypatch):
    calls = backend.calls
    send(monkeypatch, "{truncated")
    assert hook.main([]) == 0
    assert calls[0]["cmd"][-1] == "agents"


def test_failure_reaches_the_agent_on_stderr(backend, monkeypatch, capsys):
    fake_run = backend
    fake_run.returncode = 1
    send(monkeypatch, {"filePath": "backend/agents/manual/prompt.md"})
    assert hook.main([]) == 1
    err = capsys.readouterr().err
    assert "stage 'manual'" in err
    assert "never the test" in err


def test_stage_without_tests_is_reported(backend, monkeypatch, capsys):
    fake_run = backend
    fake_run.returncode = hook.NO_TESTS_COLLECTED
    send(monkeypatch, {"filePath": "backend/agents/modeler/prompt.md"})
    assert hook.main([]) == 1
    assert "backend/agents/modeler/tests/" in capsys.readouterr().err


def test_missing_uv_is_an_error_not_a_crash(backend, monkeypatch, capsys):
    def no_uv(cmd, **kwargs):
        raise FileNotFoundError(cmd[0])

    monkeypatch.setattr(hook.subprocess, "run", no_uv)
    send(monkeypatch, {"filePath": "backend/agents/ideator/prompt.md"})
    assert hook.main([]) == 1
    assert "uv is not installed" in capsys.readouterr().err
