"""Keep iFixit text out of what is stored (llm-replay requirement 8; tech.md, "iFixit content is transient").

A live request may carry guide text to the model. Before a fixture or a tool record is written, the recorder
looks for each line of that text in every string the record would store, and refuses to write on a match.
Whitespace is collapsed on both sides first. Lines shorter than MIN_LINE characters are not checked: a step
title such as "Step 3" would match our own wording by accident. This module is pure: no Django, no SDK.
"""

from collections.abc import Iterable
from typing import Any

MIN_LINE = 12


class IfixitTextError(ValueError):
    """A fixture or tool record would store text from an iFixit response."""


def _squeeze(text: str) -> str:
    return " ".join(text.split())


def carried_lines(texts: Iterable[str]) -> set[str]:
    """The lines of the given iFixit texts that the guard looks for."""
    lines = (_squeeze(line) for text in texts for line in text.splitlines())
    return {line for line in lines if len(line) >= MIN_LINE}


def _strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _strings(item)


def leaked_lines(stored: Any, texts: Iterable[str]) -> list[str]:
    """The carried lines that appear in some string of `stored`."""
    lines = carried_lines(texts)
    if not lines:
        return []
    strings = [_squeeze(string) for string in _strings(stored)]
    return sorted(line for line in lines if any(line in string for string in strings))


def refuse_ifixit_text(stored: Any, texts: Iterable[str], *, what: str) -> None:
    leaked = leaked_lines(stored, texts)
    if leaked:
        raise IfixitTextError(
            f"{what} would store {len(leaked)} line(s) of iFixit text, starting with {leaked[0]!r}; "
            "fixtures and records hold our own wording only"
        )
