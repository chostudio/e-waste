"""The iFixit client, replay side only (llm-replay requirement 12; tech.md, "iFixit content is transient").

A guide record holds references, never guide text: the guide and revision ids, the guide's URL, its
authors and license, the names in its tools list, and per step the step id and its line ids, each with whether
the line carries iFixit's caution icon. For example:

    {"guideid": 1234, "revisionid": 56789, "url": "https://www.ifixit.com/Guide/...", "authors": ["..."],
     "license": "CC BY-NC-SA", "tools": ["TR8 Torx Security Screwdriver"],
     "steps": [{"stepid": 1, "lines": [{"lineid": 11, "caution": false}]}]}

The live HTTP client is not built yet, so only replay mode can read a guide.
"""

from typing import Any

from django.conf import settings

from .records import read_record

TOOL = "ifixit"
GUIDE_FIELDS = {"guideid": int, "revisionid": int, "url": str, "authors": list, "license": str, "tools": list}
STEP_FIELDS = {"stepid": int, "lines": list}
LINE_FIELDS = {"lineid": int, "caution": bool}


class IfixitRecordError(ValueError):
    """A guide record that holds something other than references."""


class LiveIfixitNotBuilt(RuntimeError):
    """A live guide request: only replay records can be read so far."""


def _check(value: Any, fields: dict[str, type], where: str) -> None:
    if not isinstance(value, dict) or set(value) != set(fields):
        found = sorted(value) if isinstance(value, dict) else type(value).__name__
        raise IfixitRecordError(f"{where} holds {found}; a record holds exactly {sorted(fields)}")
    for name, kind in fields.items():
        # bool is an int in Python; an id must not be one.
        if not isinstance(value[name], kind) or (kind is int and isinstance(value[name], bool)):
            raise IfixitRecordError(f"{where}: {name} must be a {kind.__name__}")


def check_guide_record(record: Any) -> None:
    """Raise IfixitRecordError unless `record` holds only the references a guide record may hold."""
    _check(record, GUIDE_FIELDS | {"steps": list}, "the guide record")
    for name in ("authors", "tools"):
        if not all(isinstance(item, str) for item in record[name]):
            raise IfixitRecordError(f"the guide record: {name} must be a list of names")
    for step in record["steps"]:
        _check(step, STEP_FIELDS, "a step")
        for line in step["lines"]:
            _check(line, LINE_FIELDS, f"a line of step {step['stepid']}")


def guide(guideid: int, *, replay: bool = False) -> dict[str, Any]:
    """The references of one guide; in replay mode from fixtures/tools/ifixit/, with no network call."""
    if not (replay or settings.LLM_PROVIDER == "replay"):
        raise LiveIfixitNotBuilt("the live iFixit client is not built yet; only replay can read a guide")
    record = read_record(TOOL, {"guideid": guideid})
    check_guide_record(record)
    return record
