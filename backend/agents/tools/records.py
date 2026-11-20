"""Tool and lookup records for replay: fixtures/tools/<tool>/<key>.json (llm-replay requirement 12).

The key is the SHA-256 of (tool name, canonical arguments): the same identity a tool's result has in a
model request (agents/llm/blocks.py). In replay mode a tool returns its record and opens no connection, and a
missing record is an error that names the tool and the key. A live tool writes its record under
LLM_RECORD=1; the writer refuses a record that would store text from an iFixit response the call received
(requirement 8).
"""

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from django.conf import settings

from agents.llm import tool_identity
from agents.llm.guard import refuse_ifixit_text
from agents.llm.store import write_json


class MissingToolRecord(LookupError):
    """Replay found no record for a tool call. The message names the tool and the key."""

    def __init__(self, tool: str, key: str) -> None:
        super().__init__(f"no record for tool {tool}, key {key} (fixtures/tools/{tool}/{key}.json)")
        self.tool = tool
        self.key = key


def record_path(tool: str, key: str) -> Path:
    return Path(settings.FIXTURES_ROOT) / "tools" / tool / f"{key}.json"


def read_record(tool: str, arguments: Mapping[str, Any]) -> Any:
    key = tool_identity(tool, arguments)
    path = record_path(tool, key)
    if not path.is_file():
        raise MissingToolRecord(tool, key)
    return json.loads(path.read_text(encoding="utf-8"))


def write_record(
    tool: str, arguments: Mapping[str, Any], record: Any, *, ifixit_texts: Iterable[str] = ()
) -> Path:
    key = tool_identity(tool, arguments)
    refuse_ifixit_text(record, ifixit_texts, what=f"the record of tool {tool}, key {key}")
    return write_json(record_path(tool, key), record)
