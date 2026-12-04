"""The Detector's checks on a model answer (detector spec input). Pure: plain dicts, no Django, no SDK.

`problems` lists what breaks a rule; run.py turns a non-empty list into a validation error, so a live answer
gets the repair retry. `settle` then fills in what code knows better than the model.
"""

import re
from collections.abc import Iterable, Mapping
from typing import Any

# Separators between OCR tokens. A hyphen or a dot is part of an identifier, as in "WD5000AAKX-00ERMA0".
SEPARATORS = re.compile(r"[\s:;,/()\[\]]+")
# Optional fields that the generated model lets be null and the JSON Schema does not.
NOT_NULL = ("identifiers", "visible_condition")
# An FCC ID is a grantee code of 3 or 5 letters or digits and a product code of 1 to 14 letters, digits or
# hyphens: 4 to 19 characters once hyphens and spaces are taken out. '?' stands for an unreadable character.
FCC_ID = re.compile(r"[A-Z0-9?]{4,19}")
# A UL file number, "E" and digits, fits that shape as a grantee code and a product code. It is not an FCC ID.
UL_FILE_NUMBER = re.compile(r"E[0-9?]+")


def problems(result: Mapping[str, Any]) -> list[str]:
    """What in a DetectionResult breaks the Detector's rules; empty when nothing does."""
    found = []
    values = {identifier["value"] for identifier in result.get("identifiers") or []}
    for number, candidate in enumerate(result["candidates"]):
        if not candidate["category"].strip():
            found.append(f"candidate {number} has no category; give one even when the brand is unknown")
        model = candidate.get("model")
        if model is not None and model not in values:
            found.append(
                f"candidate {number} names the model {model!r}, which is not the value of any identifier; "
                "a model number comes from printed text, never from appearance alone"
            )
    if not result["label_found"] and not (result.get("refilm_hint") or "").strip():
        found.append("label_found is false, so refilm_hint must say how to refilm the label")
    return found


def fcc_id_shaped(value: str) -> bool:
    """Whether `value` has the shape of an FCC ID (requirement 8); a lookup of any other string is wasted."""
    compact = re.sub(r"[\s-]+", "", value.upper())
    return bool(FCC_ID.fullmatch(compact)) and not UL_FILE_NUMBER.fullmatch(compact)


def tokens(text: str) -> list[str]:
    return [token for token in SEPARATORS.split(text.upper()) if token]


def ocr_read(value: str, ocr_texts: Iterable[str]) -> bool:
    """Whether some OCR row holds `value` as whole tokens, ignoring case. A value with a '?' never matches."""
    wanted = tokens(value)
    if not wanted or "?" in value:
        return False
    size = len(wanted)
    for text in ocr_texts:
        read = tokens(text)
        if any(read[start : start + size] == wanted for start in range(len(read) - size + 1)):
            return True
    return False


def renumber(cited: set[int], known: list[int]) -> dict[int, int] | None:
    """How to turn cited positions into media frame numbers (requirement 9), or None when no change is needed.

    Nothing to do when some cited number is a real frame number. When none is, and all of them fit 1..N or
    0..N-1 for the N frames sent, they are positions in the order the frames were sent. Anything else is left
    as it is (None), so a model that cites numbers of no frame cannot fail a job. shortcut: a model that cites
    a mix of real and wrong numbers is not caught, upgrade with a per-frame check against the frames sent.
    """
    if not cited or not known or cited & set(known):
        return None
    ordered = sorted(known)
    low = min(cited)
    if low >= 1 and max(cited) <= len(ordered):
        return {position: ordered[position - 1] for position in cited}
    if low >= 0 and max(cited) < len(ordered):
        return {position: ordered[position] for position in cited}
    return None


def settle(
    result: Mapping[str, Any],
    ocr_texts: Iterable[str],
    *,
    replay: bool = False,
    known_frames: Iterable[int] = (),
) -> dict[str, Any]:
    """A copy of `result` with what code decides filled in.

    - `ocr_agrees` of every identifier comes from the OCR table, in both directions: true when OCR read the
      identifier too, false when it did not, whatever the model said (requirement 4). A live job whose OCR
      read nothing gets false everywhere. A replay job whose request carried no OCR rows keeps the model's
      value: the demo's seeded answer assumes an OCR pass that has not been recorded.
    - `frames_used` gains every frame an identifier was read in (requirement 7).
    - An identifier typed `fcc_id` whose value has no FCC ID shape (a UL file number such as E64383, say) is
      retyped `other`, so that the Researcher looks nothing up for it (requirement 8).
    - WHEN `known_frames` (the frame numbers sent to the model, given for a live job) holds none of the cited
      frames but all of them fit its positions, the cited numbers become the frame numbers at those positions,
      in `frames_used` too; cited numbers that fit nothing stay as they are (requirement 9).
    - A null `identifiers` or `visible_condition` is left out, which is what the JSON Schema allows.
    """
    texts = list(ocr_texts)
    settled = {name: value for name, value in result.items() if not (name in NOT_NULL and value is None)}
    if "identifiers" in settled and (texts or not replay):
        settled["identifiers"] = [
            dict(identifier) | {"ocr_agrees": ocr_read(identifier["value"], texts)}
            for identifier in settled["identifiers"]
        ]
    if "identifiers" in settled:
        settled["identifiers"] = [
            dict(identifier) | {"type": "other"}
            if identifier["type"] == "fcc_id" and not fcc_id_shaped(str(identifier["value"]))
            else identifier
            for identifier in settled["identifiers"]
        ]
    if "identifiers" in settled:
        identifiers: list[dict[str, Any]] = settled["identifiers"]
        cited_all = {f for i in identifiers for f in i["frames"]} | set(settled["frames_used"])
        mapping = renumber(cited_all, list(known_frames))
        if mapping:
            settled["identifiers"] = [
                dict(i) | {"frames": [mapping[f] for f in i["frames"]]} for i in identifiers
            ]
            settled["frames_used"] = [mapping[f] for f in settled["frames_used"]]
    used = list(settled["frames_used"])
    cited = {frame for identifier in settled.get("identifiers", []) for frame in identifier["frames"]}
    settled["frames_used"] = used + sorted(cited - set(used))
    return settled
