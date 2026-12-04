"""Readable text, a title and image links out of an HTML page, with the standard library only.

Pure: no Django, no network. `fetch_page` (web.py) uses it on what the guarded fetch returned.
"""

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

SKIP = {"script", "style", "noscript", "template", "svg", "head", "iframe", "nav", "footer", "form"}
BREAKS = {
    "p",
    "br",
    "div",
    "li",
    "tr",
    "h1",
    "h2",
    "h3",
    "h4",
    "table",
    "section",
    "article",
    "td",
    "dt",
    "dd",
}
# Image URLs that are page furniture, not a picture of the product.
FURNITURE = re.compile(
    r"(sprite|icon|logo|pixel|spacer|badge|banner|avatar|placeholder|blank|\.svg|\.gif|data:)", re.I
)
SPACES = re.compile(r"[ \t\r\f\v\u00a0]+")
BLANK_LINES = re.compile(r"\n\s*\n+")


@dataclass
class Page:
    title: str = ""
    text: str = ""
    # (absolute URL, alt text), in page order; the page's og:image first.
    images: list[tuple[str, str]] = field(default_factory=list)


class _Reader(HTMLParser):
    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.skipping = 0
        self.in_title = False
        self.title: list[str] = []
        self.chunks: list[str] = []
        self.images: list[tuple[str, str]] = []
        self.og: str = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag == "meta" and values.get("property") == "og:image" and values.get("content"):
            self.og = urljoin(self.base, values["content"])
        if tag == "title":
            self.in_title = True
        if tag in SKIP and tag != "head":
            self.skipping += 1
        if tag == "img":
            source = values.get("src") or values.get("data-src") or ""
            if source:
                self.images.append((urljoin(self.base, source), values.get("alt", "")))
        if tag in BREAKS:
            self.chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        if tag in SKIP and tag != "head" and self.skipping:
            self.skipping -= 1
        if tag in BREAKS:
            self.chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title.append(data)
        elif not self.skipping:
            self.chunks.append(data)


def read(html: str, base_url: str) -> Page:
    """Parse `html`. Text keeps line breaks between blocks, with runs of blanks squeezed."""
    reader = _Reader(base_url)
    reader.feed(html)
    reader.close()
    lines = (SPACES.sub(" ", line).strip() for line in "".join(reader.chunks).splitlines())
    text = BLANK_LINES.sub("\n", "\n".join(lines)).strip()
    images = ([(reader.og, "og:image")] if reader.og else []) + reader.images
    seen: set[str] = set()
    kept = []
    for url, alt in images:
        if urlsplit(url).scheme in ("http", "https") and url not in seen and not FURNITURE.search(url):
            seen.add(url)
            kept.append((url, alt))
    return Page(title=SPACES.sub(" ", " ".join(reader.title)).strip(), text=text, images=kept)
