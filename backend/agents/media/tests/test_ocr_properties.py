"""Which rotation OCR keeps (media spec, requirement 4)."""

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from agents.media.index import TextBox
from agents.media.ocr import ROTATIONS, read_upright

confidences = st.lists(st.sampled_from([0.0, 0.25, 0.5, 0.75, 1.0]), max_size=3)


@given(st.lists(confidences, min_size=4, max_size=4), st.integers(2, 9), st.integers(2, 9))
def test_the_rotation_with_the_highest_mean_confidence_wins_a_tie_the_smaller_turn__media_4_1_4_2(
    reads, height, width
):
    """The engine answers the four turns in order, each time with the confidences drawn for that turn."""
    answers = iter(reads)

    def engine(image):
        return [TextBox((0, 0, 1, 1), "WD40", confidence) for confidence in next(answers)]

    means = [sum(read) / len(read) if read else 0.0 for read in reads]
    expected = means.index(max(means)) if max(means) > 0 else 0
    rotation, boxes = read_upright(np.zeros((height, width, 3), np.uint8), engine)
    assert rotation == ROTATIONS[expected]
    assert [box.confidence for box in boxes] == (reads[expected] if max(means) > 0 else [])
    for x, y, w, h in (box.box for box in boxes):
        assert 0 <= x and 0 <= y and x + w <= width and y + h <= height
