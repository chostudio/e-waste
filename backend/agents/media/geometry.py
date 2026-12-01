"""Boxes in frame pixels: OCR boxes back in the upright frame, label regions, padded crops. Pure code.

A box is (x, y, w, h) with (x, y) its top-left corner, in pixel-edge coordinates: the box covers columns
x .. x+w-1 and rows y .. y+h-1.
"""

import math
from collections.abc import Sequence

Box = tuple[int, int, int, int]

# Label crops get about this much padding on each side, as a share of the region's width and height.
PAD = 0.15
# Text boxes merge into one label region when they overlap, touch, or are closer than this share of the
# smaller box's height: OCR boxes of the lines of one label rarely touch exactly.
MERGE_GAP = 0.5


def unrotate_box(box: Box, rotation: int, width: int, height: int) -> Box:
    """Map `box`, found in the frame turned clockwise by `rotation` degrees, back to the upright frame.

    `width` and `height` are the upright frame's size.
    """
    x, y, w, h = box
    if rotation == 0:
        return box
    if rotation == 90:
        return (y, height - x - w, h, w)
    if rotation == 180:
        return (width - x - w, height - y - h, w, h)
    if rotation == 270:
        return (width - y - h, x, h, w)
    raise ValueError(f"rotation must be 0, 90, 180 or 270, not {rotation}")


def _close(a: Box, b: Box) -> bool:
    gap_x = max(a[0], b[0]) - min(a[0] + a[2], b[0] + b[2])
    gap_y = max(a[1], b[1]) - min(a[1] + a[3], b[1] + b[3])
    allowed = MERGE_GAP * min(a[3], b[3])
    return gap_x <= allowed and gap_y <= allowed


def group_boxes(boxes: Sequence[Box]) -> list[list[int]]:
    """Indices of `boxes` grouped into label regions: boxes chained by overlap or closeness share a group."""
    parent = list(range(len(boxes)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if _close(boxes[i], boxes[j]):
                parent[root(i)] = root(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(boxes)):
        groups.setdefault(root(i), []).append(i)
    return sorted(groups.values())


def bounding(boxes: Sequence[Box]) -> Box:
    x0 = min(box[0] for box in boxes)
    y0 = min(box[1] for box in boxes)
    x1 = max(box[0] + box[2] for box in boxes)
    y1 = max(box[1] + box[3] for box in boxes)
    return (x0, y0, x1 - x0, y1 - y0)


def pad_and_clip(box: Box, width: int, height: int, pad: float = PAD) -> Box:
    """`box` grown by `pad` of its size on each side, then clipped to the frame; never empty."""
    x, y, w, h = box
    x0 = min(max(0, math.floor(x - pad * w)), width - 1)
    y0 = min(max(0, math.floor(y - pad * h)), height - 1)
    x1 = max(min(width, math.ceil(x + w + pad * w)), x0 + 1)
    y1 = max(min(height, math.ceil(y + h + pad * h)), y0 + 1)
    return (x0, y0, x1 - x0, y1 - y0)
