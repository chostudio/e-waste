"""The Researcher's tools: search, fetch_page, fetch_image and the FCC and UPC lookups (researcher spec).

They run in our code, because Bedrock has no server-side web tools (tech.md). Every network read goes through
ssrf.get. Each tool takes `replay`: with it (or with LLM_PROVIDER=replay) the tool returns the record in
fixtures/tools/<tool>/ and opens no connection, and a missing record is `MissingToolRecord`. A live tool
writes its record only under LLM_RECORD=1 inside llm.recording() (records.write_record).

A tool never raises for a page that is gone, refused or too big: its result is `{"error": "..."}`, recorded
like any other result, so replay gives the same answer. The records hold search results, a page's readable
text cut to MAX_TEXT characters, and for an image its type, size and SHA-256, never its bytes. iFixit
pages are refused here: iFixit content has its own client and its own rules (tech.md).

Search: SEARCH_PROVIDER "duckduckgo" (the default) needs no key. It reads DuckDuckGo's lite results page and,
when that answers with a challenge (it does after a few quick searches from one address), Bing's results page.
Neither is an API, so their markup may change and both may refuse a busy address; the tool then returns an
error and the stage works from what the other searches and the lookups found. "brave" uses the Brave
Search API with BRAVE_API_KEY. Tavily is not built.
"""

import base64
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from html import unescape
from typing import Any
from urllib.parse import parse_qs, parse_qsl, quote, urlencode, urlsplit, urlunsplit

from django.conf import settings
from django.core.cache import cache

from . import htmltext, ssrf
from .records import read_record, write_record

SEARCH, FETCH_PAGE, FETCH_IMAGE, FCC, UPC = "search", "fetch_page", "fetch_image", "fcc_lookup", "upc_lookup"
TOOLS = (SEARCH, FETCH_PAGE, FETCH_IMAGE, FCC, UPC)
MAX_RESULTS = 8
MAX_PAGE_BYTES = 1_000_000
MAX_TEXT = 8000
MAX_PAGE_IMAGES = 12
MAX_IMAGE_BYTES = 3 * 1024 * 1024
MIN_IMAGE_BYTES = 4 * 1024
SEARCH_CACHE_SECONDS = 7 * 24 * 3600
TIMEOUT = 10.0
PAGE_TYPES = ("text/html", "application/xhtml+xml", "text/plain")
IMAGE_MAGIC = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}  # and WebP, below
# Hosts whose content the Researcher does not read or keep (iFixit's terms: tech.md).
REFUSED_SUFFIXES = ("ifixit.com", "ifixit.org")

LINK = re.compile(r"""<a[^>]*href=["']([^"']+)["'][^>]*class=['"]result-link['"][^>]*>(.*?)</a>""", re.S)
SNIPPET = re.compile(r"""class=['"]result-snippet['"]>(.*?)</td>""", re.S)
TAG = re.compile(r"<[^>]+>")
BING_RESULT = re.compile(r'<li class="b_algo"[^>]*>(.*?)</li>', re.S)
BING_LINK = re.compile(r'<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)
BING_SNIPPET = re.compile(r"<p[^>]*>(.*?)</p>", re.S)


@dataclass(frozen=True)
class Fetched:
    """A tool's record, and in a live call the bytes behind it (an image), which a record never holds."""

    record: dict[str, Any]
    data: bytes | None = None


def replaying(replay: bool) -> bool:
    return replay or settings.LLM_PROVIDER == "replay"


def _call(tool: str, arguments: dict[str, Any], replay: bool, live: Callable[[], Fetched]) -> Fetched:
    if replaying(replay):
        return Fetched(read_record(tool, arguments))
    try:
        fetched = live()
    except (ssrf.Refused, ssrf.FetchFailed, ValueError) as error:
        fetched = Fetched({"error": str(error)})
    write_record(tool, arguments, fetched.record)
    return fetched


def _text(html: str) -> str:
    return " ".join(unescape(TAG.sub("", html)).split())


def _refused_host(url: str) -> None:
    host = (urlsplit(url).hostname or "").lower()
    if any(host == suffix or host.endswith("." + suffix) for suffix in REFUSED_SUFFIXES):
        raise ssrf.Refused(f"{host} is not read: iFixit content is not fetched by this tool")


def _real_url(href: str) -> str:
    """DuckDuckGo sometimes wraps a result in its redirect, //duckduckgo.com/l/?uddg=<url>."""
    href = unescape(href)
    if "duckduckgo.com/l/" in href:
        target = parse_qs(urlsplit(href).query).get("uddg")
        return target[0] if target else ""
    return href


def parse_duckduckgo(html: str) -> list[dict[str, str]]:
    links, snippets = LINK.findall(html), SNIPPET.findall(html)
    results = []
    for index, (href, title) in enumerate(links):
        url = _real_url(href)
        if urlsplit(url).scheme in ("http", "https") and "duckduckgo.com" not in url:
            snippet = _text(snippets[index]) if index < len(snippets) else ""
            results.append({"title": _text(title), "url": url, "snippet": snippet})
    return results[:MAX_RESULTS]


def _bing_url(href: str) -> str:
    """Bing wraps each result in bing.com/ck/a?...&u=a1<base64url of the page's URL>."""
    href = unescape(href)
    if "bing.com/ck/" not in href:
        return href
    wrapped = parse_qs(urlsplit(href).query).get("u", [""])[0]
    if not wrapped.startswith("a1"):
        return ""
    body = wrapped[2:]
    try:
        url = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode("utf-8")
    except ValueError:
        return ""
    parts = urlsplit(url)  # drop Bing's per-search tracking id
    query = urlencode([(name, value) for name, value in parse_qsl(parts.query) if name != "msockid"])
    return urlunsplit(parts._replace(query=query))


def parse_bing(html: str) -> list[dict[str, str]]:
    results = []
    for block in BING_RESULT.findall(html):
        link = BING_LINK.search(block)
        if link is None:
            continue
        url = _bing_url(link.group(1))
        if urlsplit(url).scheme in ("http", "https") and "bing.com" not in url:
            snippet = BING_SNIPPET.search(block)
            results.append(
                {
                    "title": _text(link.group(2)),
                    "url": url,
                    "snippet": _text(snippet.group(1)) if snippet else "",
                }
            )
    return results[:MAX_RESULTS]


def _search_bing(query: str) -> list[dict[str, str]]:
    response = ssrf.get(
        f"https://www.bing.com/search?q={quote(query)}&setlang=en&cc=us",
        max_bytes=2 * MAX_PAGE_BYTES,
        timeout=TIMEOUT,
        headers={"Accept-Language": "en-US,en;q=0.9"},
    )
    results = parse_bing(response.body.decode("utf-8", "replace"))
    if not results:
        raise ssrf.FetchFailed("Bing gave no results (a challenge page, or no match)")
    return results


def _search_keyless(query: str) -> list[dict[str, str]]:
    """DuckDuckGo first. It answers 202 (a challenge) after a few quick searches, and then Bing is asked."""
    try:
        return _search_duckduckgo(query)
    except ssrf.FetchFailed as first:
        try:
            return _search_bing(query)
        except ssrf.FetchFailed as second:
            raise ssrf.FetchFailed(f"{first}; {second}") from second


def _search_duckduckgo(query: str) -> list[dict[str, str]]:
    response = ssrf.get(
        f"https://lite.duckduckgo.com/lite/?q={quote(query)}", max_bytes=MAX_PAGE_BYTES, timeout=TIMEOUT
    )
    results = parse_duckduckgo(response.body.decode("utf-8", "replace"))
    if not results:
        raise ssrf.FetchFailed("DuckDuckGo gave no results (a captcha page, or no match)")
    return results


def _search_brave(query: str) -> list[dict[str, str]]:
    if not settings.BRAVE_API_KEY:
        raise ssrf.FetchFailed("SEARCH_PROVIDER is brave but BRAVE_API_KEY is empty")
    response = ssrf.get(
        f"https://api.search.brave.com/res/v1/web/search?count={MAX_RESULTS}&q={quote(query)}",
        max_bytes=MAX_PAGE_BYTES,
        timeout=TIMEOUT,
        accept="application/json",
        headers={"X-Subscription-Token": settings.BRAVE_API_KEY},
    )
    found = json.loads(response.body).get("web", {}).get("results", [])
    return [
        {
            "title": _text(item.get("title", "")),
            "url": item["url"],
            "snippet": _text(item.get("description", "")),
        }
        for item in found[:MAX_RESULTS]
        if "url" in item
    ]


def search(query: str, *, replay: bool = False) -> dict[str, Any]:
    """{"results": [{"title", "url", "snippet"}]} or {"error"}. Live answers are cached for 7 days."""
    arguments = {"query": query}

    def live() -> Fetched:
        key = "search:" + hashlib.sha256(f"{settings.SEARCH_PROVIDER}|{query}".encode()).hexdigest()
        results = cache.get(key)
        if results is None:
            provider = _search_brave if settings.SEARCH_PROVIDER == "brave" else _search_keyless
            results = provider(query)
            cache.set(key, results, SEARCH_CACHE_SECONDS)
        return Fetched({"results": results})

    return _call(SEARCH, arguments, replay, live).record


def fetch_page(url: str, *, replay: bool = False) -> dict[str, Any]:
    """{"url", "final_url", "title", "text", "images": [{"url", "alt"}]} or {"error"}."""

    def live() -> Fetched:
        _refused_host(url)
        response = ssrf.get(url, max_bytes=MAX_PAGE_BYTES, timeout=TIMEOUT, accept="text/html,text/plain")
        _refused_host(response.url)
        if response.content_type not in PAGE_TYPES:
            raise ssrf.FetchFailed(f"the page is {response.content_type or 'of no known type'}, not text")
        page = htmltext.read(response.body.decode("utf-8", "replace"), response.url)
        images = [{"url": link, "alt": alt} for link, alt in page.images[:MAX_PAGE_IMAGES]]
        record = {
            "url": url,
            "final_url": response.url,
            "title": page.title,
            "text": page.text[:MAX_TEXT],
            "images": images,
        }
        return Fetched(record)

    return _call(FETCH_PAGE, {"url": url}, replay, live).record


def fetch_image(url: str, *, replay: bool = False) -> Fetched:
    """The record {"url", "media_type", "sha256", "bytes"} (or {"error"}); a live call adds the bytes."""

    def live() -> Fetched:
        _refused_host(url)
        response = ssrf.get(
            url, max_bytes=MAX_IMAGE_BYTES, timeout=TIMEOUT, accept="image/jpeg,image/png,image/webp"
        )
        data = response.body
        media_type = next((kind for magic, kind in IMAGE_MAGIC.items() if data.startswith(magic)), None)
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            media_type = "image/webp"
        if response.truncated:
            raise ssrf.FetchFailed(f"the image is larger than {MAX_IMAGE_BYTES} bytes")
        if media_type is None:
            raise ssrf.FetchFailed("the file is not a JPEG, PNG or WebP image")
        if len(data) < MIN_IMAGE_BYTES:
            raise ssrf.FetchFailed("the image is too small to be a product photo")
        record = {
            "url": url,
            "media_type": media_type,
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
        return Fetched(record, data)

    return _call(FETCH_IMAGE, {"url": url}, replay, live)


def fcc_lookup(fcc_id: str, *, replay: bool = False) -> dict[str, Any]:
    """{"id", "found", "title"} from fccid.io, or {"error"}. `found` needs the ID in the page's title."""
    fcc_id = re.sub(r"[^A-Z0-9]", "", fcc_id.upper())

    def live() -> Fetched:
        if not 3 <= len(fcc_id) <= 20:
            return Fetched({"id": fcc_id, "found": False, "title": ""})
        try:
            response = ssrf.get(f"https://fccid.io/{fcc_id}", max_bytes=MAX_PAGE_BYTES, timeout=TIMEOUT)
        except ssrf.FetchFailed as error:
            if "answered 404" in str(error):
                return Fetched({"id": fcc_id, "found": False, "title": ""})
            raise
        page = htmltext.read(response.body.decode("utf-8", "replace"), response.url)
        return Fetched(
            {"id": fcc_id, "found": fcc_id in page.title.upper().replace(" ", ""), "title": page.title}
        )

    return _call(FCC, {"id": fcc_id}, replay, live).record


def upc_lookup(code: str, *, replay: bool = False) -> dict[str, Any]:
    """{"code", "found", "brand", "title", "model"} from UPCitemdb's trial endpoint, or {"error"}."""
    code = re.sub(r"\D", "", code)

    def live() -> Fetched:
        if len(code) not in (8, 12, 13):
            return Fetched({"code": code, "found": False, "brand": "", "title": "", "model": ""})
        try:
            response = ssrf.get(
                f"https://api.upcitemdb.com/prod/trial/lookup?upc={code}",
                max_bytes=MAX_PAGE_BYTES,
                timeout=TIMEOUT,
                accept="application/json",
            )
        except ssrf.FetchFailed as error:
            if "answered 404" in str(error):
                return Fetched({"code": code, "found": False, "brand": "", "title": "", "model": ""})
            raise
        items = json.loads(response.body).get("items") or []
        item = items[0] if items else {}
        return Fetched(
            {
                "code": code,
                "found": bool(item),
                "brand": str(item.get("brand", "")),
                "title": str(item.get("title", "")),
                "model": str(item.get("model", "")),
            }
        )

    return _call(UPC, {"code": code}, replay, live).record
