"""OCR at four rotations (media spec input, requirement 4).

An engine is any callable from an image to text boxes in that image's own coordinates, so tests can pass a
fake. The real one is RapidOCR on onnxruntime, on CPU, with the models its wheel ships: it downloads nothing.
"""

import math
from collections.abc import Callable
from functools import cache
from typing import Any

from .geometry import unrotate_box
from .index import TextBox
from .video import Image, rotate

ROTATIONS = (0, 90, 180, 270)

type OcrEngine = Callable[[Image], list[TextBox]]


@cache
def rapid_ocr() -> OcrEngine:
    """RapidOCR, loaded once per process. Its direction classifier is off: read_upright turns the frame."""
    from rapidocr import RapidOCR

    engine = RapidOCR(params={"Global.use_cls": False, "Global.log_level": "error"})

    def read(image: Image) -> list[TextBox]:
        result: Any = engine(image)
        if result.boxes is None:
            return []
        height, width = image.shape[:2]
        found = []
        for points, text, score in zip(result.boxes, result.txts, result.scores, strict=True):
            xs = [float(point[0]) for point in points]
            ys = [float(point[1]) for point in points]
            x0, y0 = max(0, math.floor(min(xs))), max(0, math.floor(min(ys)))
            x1, y1 = min(width, math.ceil(max(xs))), min(height, math.ceil(max(ys)))
            if x1 > x0 and y1 > y0 and text.strip():
                found.append(TextBox((x0, y0, x1 - x0, y1 - y0), text, float(score)))
        return found

    return read


def read_upright(image: Image, engine: OcrEngine) -> tuple[int, list[TextBox]]:
    """Read the frame at 0, 90, 180 and 270 degrees and keep the rotation with the highest mean confidence.

    Returns that rotation and its boxes in the upright frame's coordinates. A tie goes to the smaller turn;
    a frame with no text anywhere gives (0, []).
    """
    height, width = image.shape[:2]
    best_rotation, best_score = 0, 0.0
    best_boxes: list[TextBox] = []
    for rotation in ROTATIONS:
        boxes = engine(rotate(image, rotation))
        score = sum(box.confidence for box in boxes) / len(boxes) if boxes else 0.0
        if score > best_score:
            best_rotation, best_boxes, best_score = rotation, boxes, score
    upright = [
        TextBox(unrotate_box(box.box, best_rotation, width, height), box.text, box.confidence)
        for box in best_boxes
    ]
    return best_rotation, upright
