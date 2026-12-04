"""What the label says: the OCR table read against the Detector's answer, and the user's typed model
(spec: .kiro/specs/identify-by-label/).

Pure: plain dicts, no Django, no network. `rows` are the OCR rows of the media index:
`{"frame", "text", ...}`.
"""

import copy
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from agents.detector.rules import SEPARATORS, ocr_read

from .plan import _brand_names, norm

# The line that marks the candidate the identify endpoint added (identify requirement 3.5).
TYPED_EVIDENCE = "typed by the user from the device label"
MIN_FRAMES = 2
# A word of a typed text that can name a model: it holds a digit and is at least this long.
MIN_KEY = 3


def _tokens(text: str) -> list[str]:
    return [token for token in SEPARATORS.split(text.upper()) if token]


def _by_frame(rows: Iterable[Mapping[str, Any]]) -> dict[int, list[str]]:
    frames: dict[int, list[str]] = defaultdict(list)
    for row in rows:
        frames[row["frame"]].append(row["text"])
    return frames


def _key_words(text: str) -> list[str]:
    return [word for word in _tokens(text) if len(word) >= MIN_KEY and any(c.isdigit() for c in word)]


def _read_loosely(text: str, texts: Sequence[str]) -> bool:
    """Whether every word of `text` that holds a digit is a word of the label, or the start of one that a
    hyphen continues: a user types `AC28400` and the label prints `AC28400-00RTT1`. A user types what they
    see, so the order and the other words are not compared (requirement 4.2)."""
    wanted = _key_words(text)
    if not wanted:
        return False
    read = {token for line in texts for token in _tokens(line)}
    return all(any(token == word or token.startswith(word + "-") for token in read) for word in wanted)


def _read(value: str, texts: Sequence[str], loose: bool) -> bool:
    if "?" in value:
        return False
    return _read_loosely(value, texts) if loose else ocr_read(value, texts)


def frames_read(value: str, rows: Iterable[Mapping[str, Any]], *, loose: bool = False) -> set[int]:
    """The distinct frames whose OCR rows read `value` as whole tokens (requirement 1.1, 1.3)."""
    return {frame for frame, texts in _by_frame(rows).items() if _read(value, texts, loose)}


def _brand_read(brand: str, texts: Sequence[str]) -> bool:
    words = {token for line in texts for token in _tokens(line)}
    squeezed = norm(" ".join(texts))
    for name in _brand_names(brand):
        parts = _tokens(name)
        if parts and all(part in words for part in parts):
            return True
        if len(norm(name)) >= 4 and norm(name) in squeezed:
            return True
    return False


def label_read_consistent(
    candidate: Mapping[str, Any] | None, rows: Sequence[Mapping[str, Any]], *, loose: bool = False
) -> bool:
    """Requirement 1.1: the model is read on 2 distinct frames, and the brand, if any, on one of them."""
    model = (candidate or {}).get("model") or ""
    if not model.strip():
        return False
    found = frames_read(model, rows, loose=loose)
    if len(found) < MIN_FRAMES:
        return False
    brand = ((candidate or {}).get("brand") or "").strip()
    if not brand:
        return True
    texts = _by_frame(rows)
    return any(_brand_read(brand, texts[frame]) for frame in found)


def typed_index(candidates: Sequence[Mapping[str, Any]]) -> int | None:
    """The index of the candidate the identify endpoint added, or None."""
    for index, candidate in enumerate(candidates):
        if TYPED_EVIDENCE in candidate.get("evidence", []):
            return index
    return None


def contested(identifier: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> bool:
    """Requirement 2: the Detector gave it, OCR did not read it, and OCR had text on a frame it cites."""
    if identifier["ocr_agrees"]:
        return False
    cited = set(identifier["frames"])
    return any(row["frame"] in cited and row["text"].strip() for row in rows)


def prepare(detection: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The DetectionResult the Researcher works from (requirements 2.1 to 2.4, 4.2).

    - A contested identifier is dropped, so no lookup runs for it and the model does not see it as read.
    - A candidate whose model rests only on contested identifiers loses its model.
    - The typed identifier gets `ocr_agrees` from the OCR table, as the Detector's `settle` does for its own.
    - When the user typed a model, it is the only candidate the Researcher works on (requirement 4.6): the
      user has already said which device it is, so the model may not pick a Detector guess instead.
    With no OCR rows nothing is contested, and the answer comes back as it was.
    """
    result = copy.deepcopy(dict(detection))
    typed_at = typed_index(result["candidates"])
    if typed_at is not None:
        result["candidates"] = [result["candidates"][typed_at]]
    if not rows:
        return result
    identifiers = result.get("identifiers") or []
    bad = [item for item in identifiers if contested(item, rows)]
    for candidate in result["candidates"]:
        model = norm(candidate.get("model") or "")
        backing = [item for item in identifiers if norm(item["value"]) == model]
        if model and backing and all(item in bad for item in backing):
            candidate["model"] = None
    texts = [row["text"] for row in rows]
    typed = typed_index(result["candidates"])
    typed_model = norm(result["candidates"][typed]["model"]) if typed is not None else None
    kept = []
    for item in identifiers:
        if item in bad:
            continue
        if typed_model and not item["frames"] and norm(item["value"]) == typed_model:
            item["ocr_agrees"] = _read_loosely(item["value"], texts)
        kept.append(item)
    if "identifiers" in result:
        result["identifiers"] = kept
    return result


def with_typed_candidate(detection: Mapping[str, Any], text: str) -> dict[str, Any]:
    """A copy of the DetectionResult in which the typed candidate is candidate 0 (requirements 3.5, 3.7).

    An earlier typed candidate and its identifier are replaced. The Detector's candidates follow in their
    order, and the third is dropped to keep the schema's limit of 3.
    """
    result = copy.deepcopy(dict(detection))
    before = typed_index(result["candidates"])
    old = norm(result["candidates"][before]["model"] or "") if before is not None else None
    rest = [c for c in result["candidates"] if TYPED_EVIDENCE not in c.get("evidence", [])]
    typed = {
        "brand": None,
        "model": text,
        "category": rest[0]["category"] if rest else "unknown device",
        "evidence": [TYPED_EVIDENCE],
    }
    result["candidates"] = [typed, *rest[:2]]
    identifiers = [
        item
        for item in result.get("identifiers") or []
        if not (old and not item["frames"] and norm(item["value"]) == old)
    ]
    identifiers.append({"type": "model_number", "value": text, "frames": [], "ocr_agrees": False})
    result["identifiers"] = identifiers
    return result
