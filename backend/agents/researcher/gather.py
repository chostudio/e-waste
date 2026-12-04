"""Run the research plan with the tools (researcher requirements 1, 2).

For every candidate: the planned searches, the best pages from their results, and a few product images from
those pages. Then the lookups of the identifiers that have one (an FCC ID, a UPC or EAN). With `replay` every
tool reads its record and nothing touches the network. Images that a live run fetched are stored under the
job's prefix, named by the hash of their URL; a replay job stores nothing.
"""

import hashlib
import logging
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from agents.tools import web
from jobs import storage

from . import label, plan
from .evidence import CandidateEvidence, Evidence, Image, Lookup, Page
from .rules import Offered

logger = logging.getLogger(__name__)
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _store(job_id: Any, url: str, data: bytes, media_type: str) -> str | None:
    """Keep a copy of a reference image under the job's prefix; None when storage is not there to take it."""
    name = hashlib.sha256(url.encode()).hexdigest()
    key = f"{storage.job_prefix(job_id)}reference/{name}.{EXTENSIONS[media_type]}"
    try:
        storage.put(key, data, media_type)
    except storage.ERRORS:
        logger.warning("job %s: could not store a reference image; continuing without a copy", job_id)
        return None
    return key


def _images(
    pages: list[Page],
    candidate: Mapping[str, Any],
    raw_pages: list[dict[str, Any]],
    job_id: Any,
    replay: bool,
) -> tuple[list[Page], list[tuple[str, str]]]:
    kept: dict[int, list[Image]] = {}
    failed: list[tuple[str, str]] = []
    total = 0
    for page_number, url in plan.pick_images(raw_pages, candidate):
        if total >= plan.MAX_IMAGES:
            break
        fetched = web.fetch_image(url, replay=replay)
        record = fetched.record
        if "error" in record:
            failed.append((url, record["error"]))
            continue
        number = len(kept.setdefault(page_number, [])) + 1
        data = fetched.data
        key = None if replay or data is None else _store(job_id, url, data, record["media_type"])
        pointer = f"{pages[page_number].source_id}#photo{number}"
        kept[page_number].append(
            Image(pointer, url, record["sha256"], record["media_type"], key, (lambda raw=data: raw or b""))
        )
        total += 1
    done = [replace(page, images=tuple(kept.get(number, ()))) for number, page in enumerate(pages)]
    return done, failed


def research_candidate(
    index: int,
    candidate: Mapping[str, Any],
    *,
    first_source: int,
    taken: set[str],
    job_id: Any,
    replay: bool,
) -> CandidateEvidence:
    budget = plan.Budget()
    searches: list[tuple[str, dict[str, Any]]] = []
    results: dict[str, dict[str, Any]] = {}
    for query in plan.queries(candidate, exact=not web.replaying(replay)):
        if not budget.take("search"):
            break
        record = web.search(query, replay=replay)
        searches.append((query, record))
        for result in record.get("results", [])[: plan.RESULTS_PER_QUERY]:
            results.setdefault(result["url"], result)
    fetches: list[tuple[str, dict[str, Any]]] = []
    pages: list[Page] = []
    raw: list[dict[str, Any]] = []
    for url in plan.pick_pages(results.values(), candidate, plan.MAX_FETCHES, taken):
        if not budget.take("fetch_page"):
            break
        record = web.fetch_page(url, replay=replay)
        fetches.append((url, record))
        taken.add(url)
        if "error" in record or plan.unsafe(record["final_url"], record["title"]):
            continue  # a page that redirected somewhere unsafe is neither a source nor a source of images
        final = record["final_url"]
        kind = "manufacturer_page" if plan.is_brand_host(final, candidate.get("brand")) else "web"
        pages.append(Page(f"S{first_source + len(pages)}", kind, url, final, record["title"], record["text"]))
        raw.append(record)
    pages, failed = _images(pages, candidate, raw, job_id, replay)
    return CandidateEvidence(index, tuple(searches), tuple(fetches), tuple(pages), tuple(failed))


def lookups(
    identifiers: Sequence[Mapping[str, Any]], brands: Sequence[str], *, first_source: int, replay: bool
) -> list[Lookup]:
    """The FCC and UPC lookups of the identifiers with no unreadable character, each at most once."""
    found: list[Lookup] = []
    seen: set[tuple[str, str]] = set()
    for identifier in identifiers:
        kind, value = identifier["type"], identifier["value"]
        if "?" in value or (kind, value) in seen or kind not in ("fcc_id", "upc", "ean"):
            continue
        seen.add((kind, value))
        if kind == "fcc_id":
            record = web.fcc_lookup(value, replay=replay)
            arguments = {"id": record.get("id", value)}
            validated = bool(record.get("found"))
            source = f"S{first_source + len(found)}" if validated else None
            found.append(Lookup(web.FCC, arguments, record, validated, False, source))
        else:
            record = web.upc_lookup(value, replay=replay)
            arguments = {"code": record.get("code", value)}
            brand = plan.norm(record.get("brand", ""))
            known = [plan.norm(name) for name in brands if name]
            clash = (
                bool(record.get("found"))
                and bool(brand)
                and bool(known)
                and not any(brand in name or name in brand for name in known)
            )
            found.append(Lookup(web.UPC, arguments, record, bool(record.get("found")) and not clash, clash))
    return found


def gather(
    detection: Mapping[str, Any], *, job_id: Any, replay: bool, ocr: Sequence[Mapping[str, Any]] = ()
) -> Evidence:
    """All the evidence for a DetectionResult, and the `Offered` the answer is checked against."""
    candidates = detection["candidates"][: plan.MAX_CANDIDATES]
    taken: set[str] = set()
    next_source = 1
    found: list[CandidateEvidence] = []
    for index, candidate in enumerate(candidates):
        evidence = research_candidate(
            index, candidate, first_source=next_source, taken=taken, job_id=job_id, replay=replay
        )
        next_source += len(evidence.pages)
        found.append(evidence)
    identifiers = detection.get("identifiers") or []
    looked = lookups(
        identifiers, [c.get("brand") or "" for c in candidates], first_source=next_source, replay=replay
    )

    sources: dict[str, dict[str, Any]] = {}
    images: dict[str, dict[str, Any]] = {}
    for evidence in found:
        for page in evidence.pages:
            sources[page.source_id] = {"kind": page.kind, "url": page.final_url, "title": page.title}
            for image in page.images:
                images[image.pointer] = {"s3_key": image.s3_key}
    for lookup in looked:
        if lookup.source_id:
            sources[lookup.source_id] = {
                "kind": "fcc_link",
                "url": f"https://fccid.io/{lookup.arguments['id']}",
                "title": lookup.record.get("title", ""),
            }
    offered = Offered(
        candidates=candidates,
        identifiers=identifiers,
        sources=sources,
        images=images,
        lookups=[{"validated": item.validated, "conflict": item.conflict} for item in looked],
        ocr=ocr,
        typed_index=label.typed_index(candidates),
    )
    return Evidence(tuple(found), tuple(looked), offered)
