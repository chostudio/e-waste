"""Keep iFixit text out of what is stored (llm-replay requirement 8; tech.md, "iFixit content is transient").

A live request may carry iFixit text to the model: a guide's text, or the content of an iFixit tool result.
Before a fixture or a tool record is written, the recorder looks for that text in every string the record
would store, and refuses to write when a run of MIN_RUN_WORDS or more consecutive words of it appears in one
of them. The comparison ignores case and squeezes whitespace, so a partial copy of a line, a copy with other
words around it, and a guide passed as one long line are all caught. Runs shorter than MIN_RUN_WORDS are not
checked: a tool name or a step title is also our own wording by accident.

The error message never holds iFixit text. It is stored as Job.error, logged and shown in the status
document. It gives the number of leaked runs and where each starts: the index of the carried text and of the
word in it. This module is pure: no Django, no SDK.
"""

from collections.abc import Iterable, Iterator
from typing import Any

MIN_RUN_WORDS = 8
# The tools whose results are iFixit content (agents/tools/ifixit.py): their ToolOutput text is carried text.
IFIXIT_TOOLS = frozenset({"ifixit", "ifixit_find"})


class IfixitTextError(ValueError):
    """A fixture or tool record would store text from an iFixit response."""


def _words(text: str) -> list[str]:
    return text.casefold().split()


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _strings(item)


def _runs(words: list[str]) -> Iterator[tuple[str, ...]]:
    for start in range(len(words) - MIN_RUN_WORDS + 1):
        yield tuple(words[start : start + MIN_RUN_WORDS])


def leaked_runs(stored: Any, texts: Iterable[str]) -> list[tuple[int, int]]:
    """Where carried text appears in some string of `stored`.

    Each entry is (index of the carried text, index of the word) at which a run of MIN_RUN_WORDS words that
    the record also holds begins; a longer copy gives one entry per word it covers, minus the last few.
    """
    stored_runs = {run for string in _strings(stored) for run in _runs(_words(string))}
    if not stored_runs:
        return []
    found = []
    for number, text in enumerate(texts):
        words = _words(text)
        found += [(number, start) for start, run in enumerate(_runs(words)) if run in stored_runs]
    return found


def refuse_ifixit_text(stored: Any, texts: Iterable[str], *, what: str) -> None:
    leaked = leaked_runs(stored, texts)
    if not leaked:
        return
    # Consecutive starts are one copy: count a run of them once.
    previous = {(number, start + 1) for number, start in leaked}
    copies = [entry for entry in leaked if entry not in previous]
    where = ", ".join(f"text {number} word {start}" for number, start in copies)
    raise IfixitTextError(
        f"{what} would store {len(copies)} run(s) of {MIN_RUN_WORDS} or more words of iFixit text "
        f"({where}); fixtures and records hold our own wording only"
    )
