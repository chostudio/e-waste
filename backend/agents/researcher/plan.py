"""What the Researcher looks up for each candidate, and which pages and images it reads (requirements 1, 2).

Code plans the research, so every query, fetch and its cap is a number a test can check. The model never picks
a URL: it reads what code fetched. Pure: no Django, no network; `gather.py` runs the plan with the tools.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

# Requirement 2: per candidate.
MAX_SEARCHES = 6
MAX_FETCHES = 4
# Images: at most this many kept per candidate, from at most this many download attempts.
MAX_IMAGES = 3
MAX_IMAGE_TRIES = 5
# The candidates the Detector may give (its schema allows 3).
MAX_CANDIDATES = 3
# Search results considered per query.
RESULTS_PER_QUERY = 6

# Hosts that mostly answer a bot with a wall, or hold no specification, so they rank below the rest.
LOW_VALUE = (
    "amazon.",
    "ebay.",
    "pinterest.",
    "facebook.",
    "youtube.",
    "instagram.",
    "tiktok.",
    "aliexpress.",
)
# Brands whose site is not their name. Anything else is matched by the brand's letters in the host.
BRAND_HOSTS = {
    "western digital": ("westerndigital.com", "wdc.com"),
    "wd": ("westerndigital.com", "wdc.com"),
    "hewlett-packard": ("hp.com",),
    "hp": ("hp.com",),
    "samsung": ("samsung.com",),
    "seagate": ("seagate.com",),
    "toshiba": ("toshiba.com", "toshiba-storage.com"),
}


def norm(text: str) -> str:
    """Lowercase letters and digits only: how a model string is compared across spellings."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def is_brand_host(url: str, brand: str | None) -> bool:
    """Whether the URL is on the manufacturer's own site."""
    host, name = host_of(url), (brand or "").lower().strip()
    if not host or not name:
        return False
    if any(host == site or host.endswith("." + site) for site in BRAND_HOSTS.get(name, ())):
        return True
    squeezed = norm(name)
    return len(squeezed) >= 4 and squeezed in norm(host.removeprefix("www."))


def queries(candidate: Mapping[str, Any]) -> list[str]:
    """The searches for one candidate, best first: at most MAX_SEARCHES, no repeats."""
    brand, model, category = (
        (candidate.get("brand") or "").strip(),
        (candidate.get("model") or "").strip(),
        candidate["category"].strip(),
    )
    if model and "?" not in model:
        found = [
            f"{brand} {model}".strip(),
            f"{model} specifications datasheet",
            f"{brand} {model} {category} photos".strip(),
        ]
        sites = BRAND_HOSTS.get(brand.lower())
        if sites:
            found.insert(1, f"{model} site:{sites[0]}")
    elif model:
        # An unreadable character: the exact string would match nothing, so look for the family instead.
        found = [
            f"{brand} {category} {model.replace('?', ' ').strip()}".strip(),
            f"{brand} {category} photos".strip(),
        ]
    else:
        found = [f"{brand} {category}".strip(), f"{category} identification label photos"]
    unique = list(dict.fromkeys(" ".join(query.split()) for query in found if query.strip()))
    return unique[:MAX_SEARCHES]


def score(result: Mapping[str, Any], candidate: Mapping[str, Any]) -> int:
    """How likely a search result is a page about this product: the maker, the model string, a snippet."""
    url, title, snippet = result["url"], result.get("title", ""), result.get("snippet", "")
    model = norm(candidate.get("model") or "")
    value = 0
    if is_brand_host(url, candidate.get("brand")):
        value += 5
    if len(model) >= 4 and model in norm(f"{title} {snippet} {url}"):
        value += 3
    if snippet:
        value += 1
    if any(part in host_of(url) for part in LOW_VALUE):
        value -= 3
    return value


def pick_pages(
    results: Iterable[Mapping[str, Any]], candidate: Mapping[str, Any], limit: int, taken: Iterable[str] = ()
) -> list[str]:
    """The URLs to fetch for a candidate: the best `limit`, one per host first, never one in `taken`."""
    seen = set(taken)
    ranked = sorted(
        enumerate(r for r in results if r["url"] not in seen),
        key=lambda item: (-score(item[1], candidate), item[0]),
    )
    picked: list[str] = []
    hosts: set[str] = set()
    for _, result in ranked:  # the first pass keeps the hosts apart
        if len(picked) < limit and host_of(result["url"]) not in hosts and result["url"] not in picked:
            picked.append(result["url"])
            hosts.add(host_of(result["url"]))
    for _, result in ranked:
        if len(picked) < limit and result["url"] not in picked:
            picked.append(result["url"])
    return picked


def image_rank(image: Mapping[str, str], candidate: Mapping[str, Any]) -> int:
    model = norm(candidate.get("model") or "")
    value = 0
    if image.get("alt") == "og:image":
        value += 2
    if len(model) >= 4 and model in norm(image["url"] + image.get("alt", "")):
        value += 3
    return value


def pick_images(pages: Sequence[Mapping[str, Any]], candidate: Mapping[str, Any]) -> list[tuple[int, str]]:
    """(page index, image URL) to try, best first, at most MAX_IMAGE_TRIES, one URL once."""
    options = [
        (-image_rank(image, candidate), page_number, order, image["url"])
        for page_number, page in enumerate(pages)
        for order, image in enumerate(page.get("images", []))
    ]
    seen: set[str] = set()
    tries = []
    for _, page_number, _, url in sorted(options):
        if url not in seen:
            seen.add(url)
            tries.append((page_number, url))
    return tries[:MAX_IMAGE_TRIES]


@dataclass
class Budget:
    """What one candidate may still spend. `take` says whether the call may go ahead, and counts it."""

    searches: int = MAX_SEARCHES
    fetches: int = MAX_FETCHES
    spent: dict[str, int] = field(default_factory=lambda: {"search": 0, "fetch_page": 0})

    def take(self, kind: str) -> bool:
        left = self.searches if kind == "search" else self.fetches
        if left <= 0:
            return False
        if kind == "search":
            self.searches -= 1
        else:
            self.fetches -= 1
        self.spent[kind] += 1
        return True
