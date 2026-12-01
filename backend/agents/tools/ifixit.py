"""The iFixit client, replay side only (llm-replay requirement 12; tech.md, "iFixit content is transient").

Two calls, each with its own record in fixtures/tools/<tool>/:

- `find_guides(brand, model, category)`: which guides cover a device, and at which level (the Teardown's
  source priorities 1 and 2). The live client will search for the model and walk the `ancestors` and
  `children` of what it finds. The record holds the level and the guide ids, best first:

      {"match": "family", "guideids": [159818, 168938]}

  `match` is "exact", "family", "category", or "none" with no guide ids.
- `guide(guideid)`: one guide's references, never its text: the guide and revision ids, the guide's URL, its
  authors and license, the names in its tools list, and per step the step id and its line ids, each with
  whether the line carries iFixit's caution icon. For example:

      {"guideid": 1234, "revisionid": 56789, "url": "https://www.ifixit.com/Guide/...", "authors": ["..."],
       "license": "CC BY-NC-SA", "tools": ["TR8 Torx Security Screwdriver"],
       "steps": [{"stepid": 1, "lines": [{"lineid": 11, "caution": false}]}]}

A record written by hand from what the repository knows carries `"seeded": true`, as a seeded fixture does,
and is not an iFixit answer. A seeded guide record may leave out the revision id, the tools list and the
steps, and a seeded step its step id and lines, when they are not known; a live record leaves nothing out.

The live HTTP client is not built yet, so only replay mode can read a record.
"""

from typing import Any

from django.conf import settings

from .records import read_record

TOOL = "ifixit"
FIND_TOOL = "ifixit_find"
GUIDE_FIELDS = {"guideid": int, "revisionid": int, "url": str, "authors": list, "license": str, "tools": list}
STEP_FIELDS = {"stepid": int, "lines": list}
LINE_FIELDS = {"lineid": int, "caution": bool}
FIND_FIELDS = {"match": str, "guideids": list}
MATCHES = ("exact", "family", "category", "none")
SEEDED = "seeded"
# What a seeded record may leave out when the repository does not know it.
SEEDED_GUIDE_GAPS = frozenset({"revisionid", "tools", "steps"})
SEEDED_STEP_GAPS = frozenset({"stepid", "lines"})


class IfixitRecordError(ValueError):
    """A guide record that holds something other than references."""


class LiveIfixitNotBuilt(RuntimeError):
    """A live guide request: only replay records can be read so far."""


def _check(value: Any, fields: dict[str, type], where: str, gaps: frozenset[str] = frozenset()) -> None:
    """`value` holds the names in `fields`, each of its type, and leaves out none but those in `gaps`."""
    if not isinstance(value, dict) or not set(fields) - gaps <= set(value) <= set(fields):
        found = sorted(value) if isinstance(value, dict) else type(value).__name__
        may = f", and may leave out {sorted(gaps)}" if gaps else ""
        raise IfixitRecordError(f"{where} holds {found}; a record holds {sorted(fields)}{may}")
    for name, kind in fields.items():
        # bool is an int in Python; an id must not be one.
        if name in value and (
            not isinstance(value[name], kind) or (kind is int and isinstance(value[name], bool))
        ):
            raise IfixitRecordError(f"{where}: {name} must be a {kind.__name__}")


def _seeded(record: Any, where: str) -> bool:
    """Whether a record is marked as written by hand. The mark is `"seeded": true` or nothing."""
    if not isinstance(record, dict) or SEEDED not in record:
        return False
    if record[SEEDED] is not True:
        raise IfixitRecordError(f"{where}: seeded is true or left out")
    return True


def check_guide_record(record: Any) -> None:
    """Raise IfixitRecordError unless `record` holds only the references a guide record may hold."""
    seeded = _seeded(record, "the guide record")
    fields = GUIDE_FIELDS | {"steps": list} | ({SEEDED: bool} if seeded else {})
    _check(record, fields, "the guide record", SEEDED_GUIDE_GAPS if seeded else frozenset())
    for name in ("authors", "tools"):
        if not all(isinstance(item, str) for item in record.get(name, [])):
            raise IfixitRecordError(f"the guide record: {name} must be a list of names")
    for number, step in enumerate(record.get("steps", []), start=1):
        _check(step, STEP_FIELDS, f"step {number}", SEEDED_STEP_GAPS if seeded else frozenset())
        for line in step.get("lines", []):
            _check(line, LINE_FIELDS, f"a line of step {number}")


def check_find_record(record: Any) -> None:
    """Raise IfixitRecordError unless `record` is a level and guide ids, with no guide for "none"."""
    seeded = _seeded(record, "the guide search record")
    _check(record, FIND_FIELDS | ({SEEDED: bool} if seeded else {}), "the guide search record")
    if record["match"] not in MATCHES:
        raise IfixitRecordError(f"the guide search record: match is one of {', '.join(MATCHES)}")
    guideids = record["guideids"]
    if not all(type(guideid) is int for guideid in guideids) or len(set(guideids)) != len(guideids):
        raise IfixitRecordError("the guide search record: guideids must be distinct guide ids")
    if (record["match"] == "none") != (not guideids):
        raise IfixitRecordError("the guide search record: match is none exactly when it holds no guide")


def _replay_only(replay: bool) -> None:
    if not (replay or settings.LLM_PROVIDER == "replay"):
        raise LiveIfixitNotBuilt("the live iFixit client is not built yet; only replay can read a guide")


def find_guides(brand: str, model: str, category: str, *, replay: bool = False) -> dict[str, Any]:
    """The guides that cover a device and the level they were found at; in replay mode from
    fixtures/tools/ifixit_find/, with no network call."""
    _replay_only(replay)
    record = read_record(FIND_TOOL, {"brand": brand, "model": model, "category": category})
    check_find_record(record)
    return record


def guide(guideid: int, *, replay: bool = False) -> dict[str, Any]:
    """The references of one guide; in replay mode from fixtures/tools/ifixit/, with no network call."""
    _replay_only(replay)
    record = read_record(TOOL, {"guideid": guideid})
    check_guide_record(record)
    return record
