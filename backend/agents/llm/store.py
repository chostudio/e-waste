"""Fixture files: fixtures/<stage>/<key>.json, one stored answer per canonical request (requirements 5, 6, 8).

A fixture holds the stage, the key, the prompt version, the canonical request, the response (the output in
its contract's JSON form), the provider's model id, the token usage and when it was recorded. A seeded
fixture (SLICE.md, S2) holds a hand-written example as its response, `"seeded": true`, and no model id or
usage. A recorded fixture replaces a seeded one for the same key, and the mark goes with it; a seeded fixture
never replaces a recorded one.
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from django.conf import settings


class MissingFixture(LookupError):
    """Replay found no fixture for a request. The message names the stage and the key."""

    def __init__(self, stage: str, key: str) -> None:
        # The message becomes the failed job's error, which users see: no server paths in it.
        super().__init__(
            f"no fixture for stage {stage}, key {key} (fixtures/{stage}/{key}.json). Recording one is a "
            f"deliberate step: `manage.py record_stage <job id> {stage}` with LLM_RECORD=1 and a live "
            f"provider, or `manage.py seed_fixture {stage}`"
        )
        self.stage = stage
        self.key = key


class FixtureExists(FileExistsError):
    """A seeded fixture was about to replace one recorded from a live call."""


def fixture_path(stage: str, key: str) -> Path:
    return Path(settings.FIXTURES_ROOT) / stage / f"{key}.json"


def find_fixture(stage: str, key: str) -> dict[str, Any] | None:
    path = fixture_path(stage, key)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def read_fixture(stage: str, key: str) -> dict[str, Any]:
    fixture = find_fixture(stage, key)
    if fixture is None:
        raise MissingFixture(stage, key)
    return fixture


def is_seeded(stage: str, key: str) -> bool:
    fixture = find_fixture(stage, key)
    return fixture is not None and fixture.get("seeded") is True


def write_json(path: Path, value: Any) -> Path:
    """Write `value` as indented JSON with sorted keys, so the same value always gives the same bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    # Write a temporary file and rename it: a reader never sees half a fixture.
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        # mkstemp makes the file 0600 and the rename keeps that, so a fixture written by root would be
        # unreadable to the app user. Fixtures hold our own wording only (requirement 8): 0644 is fine.
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return path


def write_fixture(stage: str, key: str, fixture: dict[str, Any]) -> Path:
    existing = find_fixture(stage, key)
    if fixture.get("seeded") and existing is not None and existing.get("seeded") is not True:
        raise FixtureExists(
            f"{fixture_path(stage, key)} holds an answer recorded from a live call; a seeded one never "
            "replaces it"
        )
    return write_json(fixture_path(stage, key), fixture)
