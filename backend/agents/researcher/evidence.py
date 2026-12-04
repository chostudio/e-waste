"""What the tools found, as plain data. Pure: no Django, no network."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .rules import Offered


@dataclass(frozen=True)
class Image:
    pointer: str  # "S2#photo1": the source it came from, and its number on that page
    url: str
    sha256: str
    media_type: str
    s3_key: str | None
    # The bytes, read only by a live call. In replay the record holds no bytes, so this raises.
    load: Callable[[], bytes] = field(compare=False, repr=False, default=lambda: b"")


@dataclass(frozen=True)
class Page:
    source_id: str
    kind: str  # manufacturer_page or web
    url: str  # the URL that was asked for
    final_url: str
    title: str
    text: str
    images: tuple[Image, ...] = ()


@dataclass(frozen=True)
class Lookup:
    tool: str  # fcc_lookup or upc_lookup
    arguments: dict[str, Any]
    record: dict[str, Any]
    validated: bool
    conflict: bool
    source_id: str | None = None


@dataclass(frozen=True)
class CandidateEvidence:
    index: int
    searches: tuple[tuple[str, dict[str, Any]], ...]  # (query, record)
    fetches: tuple[tuple[str, dict[str, Any]], ...]  # (url, record), failures included
    pages: tuple[Page, ...]
    image_failures: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Evidence:
    candidates: tuple[CandidateEvidence, ...]
    lookups: tuple[Lookup, ...]
    offered: Offered
