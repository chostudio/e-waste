"""The Researcher's checks on a model answer, and the numbers code settles itself (researcher 1, 3, 4).

Pure: plain dicts, no Django, no SDK. `problems` lists what breaks a rule; run.py turns a non-empty list
into a validation error, so a live answer gets the repair retry. `settle` then fills in what code decides: the
confidence basis, the confidence, the source details and the stored keys of the reference images. The model
reports evidence (a verdict, four feature results, which sources and images it relied on); it never writes the
confidence (contracts.md, "Confidence").
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import label
from .plan import norm

WEIGHTS = {
    "ocr_model_agree": 0.5,
    "lookup_validated": 0.3,
    "label_read_consistent": 0.3,
    "user_typed": 0.3,
    "visual_features_match": 0.2,
    "conflicting_identifier": -0.4,
}
FEATURES = ("label_layout", "connectors", "logo_position", "shape")
MIN_REFERENCE_IMAGES = 2
# A match with this many mismatching features, out of four, is not a match.
MISMATCHES_THAT_BLOCK = 2
VISUAL_MATCHES_NEEDED = 3
# What `settle` takes from the model's own list of basis items: the one thing code cannot see.
MODEL_REPORTED = "conflicting_identifier"
# Optional fields that the generated model lets be null and the JSON Schema does not.
NOT_NULL = ("product", "hint", "reference_images", "confidence", "confidence_basis")


@dataclass(frozen=True)
class Offered:
    """What the model was shown, which is all it may cite."""

    candidates: Sequence[Mapping[str, Any]]
    identifiers: Sequence[Mapping[str, Any]] = ()
    # source id -> {"kind", "url", "title"}
    sources: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    # image pointer such as "S2#photo1" -> {"s3_key": str}
    images: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    # one per identifier that a lookup read: {"value": str, "validated": bool, "conflict": bool}
    lookups: Sequence[Mapping[str, Any]] = ()
    # How many of the user's frames the model was shown. With none, no feature can be compared.
    frames_sent: int = 0
    # The media index's OCR rows, `{"frame", "text", ...}`: what `label_read_consistent` is worked out from.
    ocr: Sequence[Mapping[str, Any]] = ()
    # The candidate the identify endpoint added from the user's typed model, if there is one.
    typed_index: int | None = None


def confidence(basis: Sequence[str]) -> float:
    """The sum of the weights of the distinct basis items, kept inside [0, 1] (requirement 4)."""
    total = sum(WEIGHTS[item] for item in set(basis))
    return round(min(1.0, max(0.0, total)), 2)


def _candidate(result: Mapping[str, Any], offered: Offered) -> Mapping[str, Any] | None:
    index = result["candidate_index"]
    return offered.candidates[index] if 0 <= index < len(offered.candidates) else None


def basis_of(result: Mapping[str, Any], offered: Offered) -> list[str]:
    """The basis items that hold, worked out from evidence code can check (requirement 4)."""
    found = []
    candidate = _candidate(result, offered)
    model = norm((candidate or {}).get("model") or "")
    if model and any(norm(item["value"]) == model and item.get("ocr_agrees") for item in offered.identifiers):
        found.append("ocr_model_agree")
    if any(lookup["validated"] and not lookup["conflict"] for lookup in offered.lookups):
        found.append("lookup_validated")
    typed = offered.typed_index is not None and offered.typed_index == result["candidate_index"]
    if label.label_read_consistent(candidate, offered.ocr, loose=typed):
        found.append("label_read_consistent")
    if typed:
        found.append("user_typed")
    matches = sum(check["result"] == "match" for check in result["feature_checks"])
    if matches >= VISUAL_MATCHES_NEEDED:
        found.append("visual_features_match")
    reported = MODEL_REPORTED in (result.get("confidence_basis") or [])
    if reported or any(lookup["conflict"] for lookup in offered.lookups):
        found.append("conflicting_identifier")
    return found


def problems(result: Mapping[str, Any], offered: Offered | None = None) -> list[str]:
    """What in a VerifiedProduct breaks the Researcher's rules; empty when nothing does.

    Without `offered` only the rules that need no outside facts run, as when the demo's example is seeded.
    """
    found = []
    features = [check["feature"] for check in result["feature_checks"]]
    if sorted(features) != sorted(FEATURES):
        found.append(f"feature_checks must score each of {', '.join(FEATURES)} exactly once")
    verdict = result["verdict"]
    if verdict != "match" and not (result.get("hint") or "").strip():
        found.append(f"verdict {verdict} needs a hint that tells the Detector what to look at")
    source_ids = [source["id"] for source in result["sources"]]
    if len(set(source_ids)) != len(source_ids):
        found.append("sources has the same id twice")
    pointers = [image["source"] for image in result.get("reference_images") or []]
    for pointer in pointers:
        if pointer.partition("#")[0] not in source_ids:
            found.append(f"reference image {pointer} points at a source that sources does not list")
    if verdict == "match":
        if not result.get("product"):
            found.append("verdict match needs a product")
        if len(set(pointers)) < MIN_REFERENCE_IMAGES:
            found.append(f"verdict match needs at least {MIN_REFERENCE_IMAGES} different reference images")
        mismatches = sum(check["result"] == "mismatch" for check in result["feature_checks"])
        if mismatches >= MISMATCHES_THAT_BLOCK:
            found.append(f"{mismatches} of the 4 features mismatch, so the verdict cannot be match")
    if offered is None:
        return found
    candidate = _candidate(result, offered)
    if candidate is None:
        return [
            *found,
            f"candidate_index {result['candidate_index']} is not one of the "
            f"{len(offered.candidates)} candidates",
        ]
    if not offered.frames_sent and any(check["result"] != "unclear" for check in result["feature_checks"]):
        found.append(
            "no frame of the user's device was shown to you, so no feature can be compared: "
            "score all four unclear"
        )
    for source in result["sources"]:
        known = offered.sources.get(source["id"])
        if known is None:
            found.append(f"source {source['id']} is not one of the sources you were given")
        elif source.get("url") and source["url"] != known.get("url"):
            found.append(f"source {source['id']} has a url that is not the one fetched for it")
    for pointer in pointers:
        if pointer not in offered.images:
            found.append(f"reference image {pointer} is not one of the images you were shown")
    model = norm(candidate.get("model") or "")
    product = result.get("product") or {}
    shown = norm(product.get("model") or "")
    # The user typed one string, maybe "Caviar AC28400" for the printed "AC28400": either may hold the other.
    typed = offered.typed_index == result["candidate_index"]
    same = shown == model or (typed and bool(shown) and (shown in model or model in shown))
    if verdict == "match" and model and not same:
        found.append(f"the product's model must be the candidate's model {candidate['model']!r}")
    return found


def settle(result: Mapping[str, Any], offered: Offered) -> dict[str, Any]:
    """A copy of `result` with what code decides filled in (requirement 4).

    - `confidence_basis` and `confidence` come from `basis_of`, never from the model's number.
    - Each source takes its kind and url from the page that was fetched; the model's title stays when it wrote
      one, and otherwise the page's title is used.
    - Each reference image gets the key it was stored under, when it was stored.
    - A null optional field is left out, which is what the JSON Schema allows.
    """
    settled = {name: value for name, value in result.items() if not (name in NOT_NULL and value is None)}
    basis = basis_of(result, offered)
    settled["confidence_basis"] = basis
    settled["confidence"] = confidence(basis)
    sources = []
    for source in result["sources"]:
        known = offered.sources[source["id"]]
        entry: dict[str, Any] = {"id": source["id"], "kind": known["kind"]}
        if known.get("url"):
            entry["url"] = known["url"]
        title = source.get("title") or known.get("title")
        if title:
            entry["title"] = title
        sources.append(entry)
    settled["sources"] = sources
    images = []
    for image in result.get("reference_images") or []:
        entry = {"source": image["source"]}
        key = offered.images[image["source"]].get("s3_key")
        if key:
            entry["s3_key"] = key
        images.append(entry)
    if images:
        settled["reference_images"] = images
    return settled
