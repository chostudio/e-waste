"""Boxes: OCR boxes in the upright frame, label regions and padded crops (media spec input, 4 and 5)."""

import cv2
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from agents.media.geometry import PAD, group_boxes, pad_and_clip, unrotate_box


@st.composite
def frame_and_box(draw):
    """A frame size and a box that lies inside it."""
    width, height = draw(st.integers(1, 400)), draw(st.integers(1, 400))
    x, y = draw(st.integers(0, width - 1)), draw(st.integers(0, height - 1))
    w, h = draw(st.integers(1, width - x)), draw(st.integers(1, height - y))
    return width, height, (x, y, w, h)


def lit_box(image: np.ndarray) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(image)
    return (int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


@given(st.integers(1, 60), st.integers(1, 60), st.data(), st.sampled_from([0, 90, 180, 270]))
def test_a_box_read_in_a_turned_frame_maps_back_onto_the_same_pixels__media_4(width, height, data, rotation):
    """OpenCV turns a frame with one lit rectangle; the rectangle found there maps back to where it was."""
    x, y = data.draw(st.integers(0, width - 1)), data.draw(st.integers(0, height - 1))
    w, h = data.draw(st.integers(1, width - x)), data.draw(st.integers(1, height - y))
    frame = np.zeros((height, width), np.uint8)
    frame[y : y + h, x : x + w] = 255
    turns = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
    turned = frame if rotation == 0 else cv2.rotate(frame, turns[rotation])
    assert unrotate_box(lit_box(turned), rotation, width, height) == (x, y, w, h)


@given(frame_and_box(), st.floats(0, 1))
def test_every_padded_crop_lies_inside_its_frame__media_5(case, pad):
    width, height, box = case
    x, y, w, h = pad_and_clip(box, width, height, pad)
    assert 0 <= x and 0 <= y and w >= 1 and h >= 1
    assert x + w <= width and y + h <= height
    # It still holds the whole region.
    bx, by, bw, bh = box
    assert x <= bx and y <= by and bx + bw <= x + w and by + bh <= y + h


@given(st.integers(-1000, 1000), st.integers(-1000, 1000), st.integers(0, 500), st.integers(0, 500))
def test_a_box_partly_outside_the_frame_is_still_clipped_into_it__media_5(x, y, w, h):
    cx, cy, cw, ch = pad_and_clip((x, y, w, h), 640, 480)
    assert 0 <= cx and 0 <= cy and cw >= 1 and ch >= 1 and cx + cw <= 640 and cy + ch <= 480


def test_padding_is_about_fifteen_percent_on_each_side_when_there_is_room__media_5():
    assert PAD == 0.15
    assert pad_and_clip((100, 100, 200, 40), 1000, 1000) == (70, 94, 260, 52)


def test_padding_stops_at_the_frame_edge__media_5():
    assert pad_and_clip((0, 0, 200, 40), 250, 45) == (0, 0, 230, 45)


def test_text_boxes_that_overlap_or_touch_make_one_region__media_5():
    overlapping = [(10, 10, 50, 20), (40, 15, 50, 20)]
    touching = [(10, 10, 50, 20), (60, 10, 30, 20)]
    assert group_boxes(overlapping) == [[0, 1]]
    assert group_boxes(touching) == [[0, 1]]


def test_the_lines_of_one_label_make_one_region_and_a_far_box_its_own__media_5():
    lines = [(10, 10, 120, 20), (10, 36, 90, 20), (10, 62, 100, 20)]  # 6 px apart, line height 20
    far = (400, 300, 60, 20)
    assert group_boxes([*lines, far]) == [[0, 1, 2], [3]]
