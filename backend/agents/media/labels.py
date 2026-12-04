"""Label-aware frame choice: scores, candidates and the second read (label-aware-frames spec). Pure code.

A frame's label score is the number of distinct readable tokens OCR found on it. The stage reads the sharpest
candidates, scores them, and `selection.select_frames` keeps the best label frames among them.
"""

import math
import os
import re
from collections.abc import Sequence

from .index import TextBox

# Requirement 1.1 and 1.3: how many of the sharpest decoded frames are read for their label text.
LABEL_CANDIDATES = 24
MAX_LABEL_CANDIDATES = 120
CANDIDATES_ENV = "MEDIA_LABEL_CANDIDATES"
# Requirement 1.2: a readable token is at least this long, in a box at least this sure.
MIN_TOKEN_CHARS = 3
HIGH_CONFIDENCE = 0.8
# Requirement 3.1: the best label region is read again at this many times its size.
SECOND_READ_SCALE = 2

_TOKEN = re.compile(r"[^\W_]+")


def _tokens(text: str) -> set[str]:
    return {token.casefold() for token in _TOKEN.findall(text) if len(token) >= MIN_TOKEN_CHARS}


def label_score(boxes: Sequence[TextBox]) -> int:
    """The number of distinct readable tokens, ignoring case, in the boxes sure enough to trust."""
    found: set[str] = set()
    for box in boxes:
        if box.confidence >= HIGH_CONFIDENCE:
            found |= _tokens(box.text)
    return len(found)


def candidate_limit(raw: str | None = None) -> int:
    """`MEDIA_LABEL_CANDIDATES` as a whole number from 0 to 120; anything else gives LABEL_CANDIDATES."""
    text = os.environ.get(CANDIDATES_ENV) if raw is None else raw
    if text is None or not text.strip().isdecimal():
        return LABEL_CANDIDATES
    value = int(text)
    return value if value <= MAX_LABEL_CANDIDATES else LABEL_CANDIDATES


def candidate_frames(sharpness: Sequence[float], limit: int) -> list[int]:
    """The `limit` sharpest frames, an equal score going to the earlier frame, in frame order."""
    order = sorted(range(len(sharpness)), key=lambda index: (-sharpness[index], index))
    return sorted(order[: max(0, limit)])


def _text_key(text: str) -> str:
    return "".join(text.split()).casefold()


def add_new_boxes(
    existing: Sequence[TextBox],
    found: Sequence[TextBox],
    origin: tuple[int, int],
    scale: int,
    size: tuple[int, int],
) -> list[TextBox]:
    """Add the boxes of an enlarged re-read whose text the frame's own boxes do not have.

    `found` is in the enlarged crop's coordinates; `origin` is the crop's top-left corner in the frame and
    `scale` the enlargement. Each added box is mapped back, rounded outward and clipped to `size` (width,
    height); one with nothing left inside the frame is dropped. The existing boxes are kept as they are.
    """
    known = {_text_key(box.text) for box in existing}
    added = []
    for box in found:
        key = _text_key(box.text)
        if not key or key in known:
            continue
        x, y, w, h = box.box
        x0 = max(0, origin[0] + x // scale)
        y0 = max(0, origin[1] + y // scale)
        x1 = min(size[0], origin[0] + math.ceil((x + w) / scale))
        y1 = min(size[1], origin[1] + math.ceil((y + h) / scale))
        if x1 > x0 and y1 > y0:
            added.append(TextBox((x0, y0, x1 - x0, y1 - y0), box.text, box.confidence))
    return [*existing, *added]
