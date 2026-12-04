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
# Words that make a page unsafe to fetch, show or store. A keyword check, not a classifier: a net for the
# obvious cases that keyless search returns for part-number queries. Stems match inside a word ("pornhub");
# WORDS match only a whole word or its start ("sex", "sexcams", but not "Essex").
UNSAFE_STEMS = (
    "porn", "xxx", "nsfw", "escort", "casino", "hentai", "xvideos", "xnxx", "xhamster", "onlyfans",
)  # fmt: skip
UNSAFE_WORDS = ("sex",)
# Words that carry no product meaning, and corporate suffixes that no page repeats.
STOPWORDS = frozenset(
    "the and for with from you your are not all new buy used sale free best price shop store online home "
    "page com www http https html inc ltd llc corp corporation company electronics technologies group".split()
)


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


def tokens(text: str) -> list[str]:
    """Meaningful lowercase words: letters and digits, at least 3 long, not a stopword."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [word for word in words if len(word) >= 3 and word not in STOPWORDS]


def unsafe(*texts: str) -> bool:
    """Whether a URL, title, snippet or image description holds an adult or junk keyword."""
    words = re.findall(r"[a-z0-9]+", " ".join(texts).lower())
    return any(
        any(stem in word for stem in UNSAFE_STEMS) or any(word.startswith(bad) for bad in UNSAFE_WORDS)
        for word in words
    )


# Titles and paths of pages that cannot describe a product: sign-in, dictionary and disambiguation pages.
JUNK_PAGE = re.compile(
    r"\b(sign[ -]?in|log[ -]?in|dictionary|disambiguation|definition|acronym)\b|/(login|signin)\b", re.I
)


def _brand_names(brand: str) -> list[str]:
    """The brand and its known short names ("Western Digital" is also "WD"), each as a lowercase string."""
    sites = BRAND_HOSTS.get(brand.lower())
    return [brand.lower()] + [name for name, other in BRAND_HOSTS.items() if sites and other == sites]


def relevant(result: Mapping[str, Any], candidate: Mapping[str, Any]) -> bool:
    """Whether a search result can be about this product: its title, snippet or URL names the maker or model.

    The model counts by its alphanumeric core or by any of its parts ("AC28400-00RTT1" or "ac28400"). The
    maker counts when all its words appear (one word of "Western Digital" is a film genre) or by a short
    name. A candidate with neither is judged by its category words.
    """
    text = f"{result.get('title', '')} {result.get('snippet', '')} {result['url']}"
    squeezed, words = norm(text), set(tokens(text))
    if JUNK_PAGE.search(f"{result.get('title', '')} {urlsplit(result['url']).path}"):
        return False
    model = candidate.get("model") or ""
    readable = bool(model) and "?" not in model
    if readable and (
        (len(norm(model)) >= 4 and norm(model) in squeezed) or any(part in words for part in tokens(model))
    ):
        return True
    if readable:
        return False  # researcher 1.6: a brand's home page says nothing about this model
    brand = (candidate.get("brand") or "").strip()
    if brand:
        for name in _brand_names(brand):
            parts = tokens(name) or [name]
            if all(part in words for part in parts) or (len(norm(name)) >= 4 and norm(name) in squeezed):
                return True
        return False
    if model:
        return False
    return any(word in words for word in tokens(candidate["category"]))


def queries(candidate: Mapping[str, Any], *, exact: bool = False) -> list[str]:
    """The searches for one candidate, best first: at most MAX_SEARCHES, no repeats.

    `exact` (live runs only: a replay job has recorded answers for the plain queries) adds the quoted model,
    which keyless search answers with the maker's product page where "brand model" gets the brand's home page.
    """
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
        if exact:
            found.insert(1, f'"{model}"')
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
    """The URLs to fetch for a candidate: the best `limit`, one per host first, never one in `taken`.

    A result that is unsafe or does not name the maker or the model is never picked.
    """
    seen = set(taken)
    first: dict[str, Mapping[str, Any]] = {}
    for r in results:  # a URL is judged by its first result, as `gather` keeps it
        first.setdefault(r["url"], r)
    ranked = sorted(
        enumerate(
            r
            for r in first.values()
            if r["url"] not in seen
            and not unsafe(r["url"], r.get("title", ""), r.get("snippet", ""))
            and relevant(r, candidate)
        ),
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
        if not unsafe(image["url"], image.get("alt", ""))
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
