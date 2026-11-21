"""OCR at four rotations, boxes in the upright frame (media spec input, requirement 4)."""

import cv2
import numpy as np
import pytest

from agents.media.index import TextBox
from agents.media.ocr import rapid_ocr, read_upright
from agents.media.video import rotate


def lit_box(mask: np.ndarray) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(mask)
    return (int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


def corner_reader(image: np.ndarray) -> list[TextBox]:
    """A fake engine: it reads the one bright square well only when the square is in the top-left quarter."""
    box = lit_box(image[:, :, 0] > 128)
    height, width = image.shape[:2]
    readable = box[0] + box[2] / 2 < width / 2 and box[1] + box[3] / 2 < height / 2
    return [TextBox(box, "WD40EZRZ" if readable else "?", 0.95 if readable else 0.2)]


@pytest.mark.parametrize("turned_by", [0, 90, 180, 270])
def test_the_rotation_with_the_best_mean_confidence_wins_and_boxes_come_back_upright__media_4(turned_by):
    readable = np.zeros((60, 100, 3), np.uint8)
    readable[5:15, 5:15] = 255
    frame = rotate(readable, turned_by)  # the label as it appears in the decoded frame
    rotation, boxes = read_upright(frame, corner_reader)
    assert rotation == (360 - turned_by) % 360
    assert boxes == [TextBox(lit_box(frame[:, :, 0] > 128), "WD40EZRZ", 0.95)]


def test_a_frame_with_no_text_gives_no_boxes__media_4():
    assert read_upright(np.zeros((40, 40, 3), np.uint8), lambda image: []) == (0, [])


def test_rapidocr_reads_an_upside_down_label_and_places_it_in_the_frame__media_4():
    """Read as it is, the label comes out garbled, so another rotation wins. RapidOCR also reads vertical
    text, so 90 or 270 may tie with 180; any of them must put the box on the ink of the frame as stored."""
    pytest.importorskip("rapidocr")
    label = np.full((240, 640, 3), 255, np.uint8)
    cv2.putText(label, "WD40EZRZ 4TB", (20, 140), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 0, 0), 4)
    frame = rotate(label, 180)
    rotation, boxes = read_upright(frame, rapid_ocr())
    assert rotation != 0
    assert any("WD40EZRZ" in box.text for box in boxes), boxes
    ink = lit_box(frame[:, :, 0] < 128)
    for box in boxes:
        centre = (box.box[0] + box.box[2] / 2, box.box[1] + box.box[3] / 2)
        assert ink[0] <= centre[0] <= ink[0] + ink[2] and ink[1] <= centre[1] <= ink[1] + ink[3]
