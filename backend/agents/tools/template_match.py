"""Match a Detector candidate's category text to one category template (teardown spec input, requirement 9).

A template matches when one of its aliases is a substring of the category in lower case. The template with the
longest matching alias wins. A tie on length, or no match at all, is not guessed: the user picks at the
product-confirm pause.
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal


@dataclass(frozen=True)
class TemplateMatch:
    """`options` lists the categories the user picks from: the tied ones, or all of them when none matched."""

    match: Literal["unique", "tie", "none"]
    template_category: str | None
    options: tuple[str, ...]


def match_template(category: str, templates: Iterable[Mapping[str, Any]]) -> TemplateMatch:
    templates = list(templates)
    text = category.lower()
    longest: dict[str, int] = {}
    for template in templates:
        lengths = [len(alias) for alias in template["aliases"] if alias in text]
        if lengths:
            longest[template["category"]] = max(lengths)
    if not longest:
        return TemplateMatch("none", None, tuple(sorted(t["category"] for t in templates)))
    top = max(longest.values())
    winners = tuple(sorted(name for name, length in longest.items() if length == top))
    if len(winners) == 1:
        return TemplateMatch("unique", winners[0], ())
    return TemplateMatch("tie", None, winners)


def load_templates(directory: Path) -> list[dict[str, Any]]:
    """Every category template in `directory` (templates/categories/), in file-name order."""
    return [json.loads(path.read_text()) for path in sorted(directory.glob("*.json"))]
