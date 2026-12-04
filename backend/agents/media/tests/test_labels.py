"""Label scores, candidates and the second read (label-aware-frames spec, requirements 1 and 3)."""

import random

from hypothesis import example, given
from hypothesis import strategies as st

from agents.media import labels
from agents.media.index import TextBox
from agents.media.labels import (
    HIGH_CONFIDENCE,
    LABEL_CANDIDATES,
    add_new_boxes,
    candidate_frames,
    candidate_limit,
    label_score,
)

texts = st.text(alphabet="ABCabc0123 -_./:?", max_size=14)
boxes = st.builds(
    TextBox,
    st.tuples(st.integers(0, 90), st.integers(0, 90), st.integers(1, 40), st.integers(1, 40)),
    texts,
    st.sampled_from([0.1, 0.5, 0.79, 0.8, 0.9, 1.0]),
)


def test_distinct_readable_tokens_are_counted_once_ignoring_case__label_1_2():
    read = [TextBox((0, 0, 9, 9), "AC28400-00RTT1", 0.95), TextBox((0, 0, 9, 9), "ac28400 DC 12V", 0.9)]
    assert label_score(read) == 3  # ac28400, 00rtt1 and 12v; "DC" is too short
    assert label_score([*read, TextBox((0, 0, 9, 9), "Western", 0.9)]) == 4


def test_a_box_under_the_confidence_floor_and_short_tokens_add_nothing__label_1_2():
    assert label_score([TextBox((0, 0, 9, 9), "WD5000AAKX", HIGH_CONFIDENCE - 0.01)]) == 0
    assert label_score([TextBox((0, 0, 9, 9), "WD5000AAKX", HIGH_CONFIDENCE)]) == 1
    assert label_score([TextBox((0, 0, 9, 9), "DC 5 V - ? a1", 0.99)]) == 0


@given(st.lists(boxes, max_size=8), st.integers(0, 2**16))
def test_the_score_is_a_set_count_that_ignores_order_and_repeats__label_1_2(found, seed):
    shuffled = list(found) + list(found)
    random.Random(seed).shuffle(shuffled)
    assert label_score(shuffled) == label_score(found)
    assert label_score(found) <= sum(len(box.text) // labels.MIN_TOKEN_CHARS for box in found)


@given(st.lists(boxes, max_size=8), st.integers(0, 7))
def test_lowering_a_box_under_the_floor_never_raises_the_score__label_1_2(found, which):
    if which < len(found):
        lowered = list(found)
        lowered[which] = TextBox(found[which].box, found[which].text, HIGH_CONFIDENCE - 0.1)
        assert label_score(lowered) <= label_score(found)


@given(st.lists(st.integers(0, 12).map(float), max_size=60), st.integers(-3, 130))
@example([2.0, 2.0, 2.0, 1.0], 2)  # a tie at the cut goes to the earlier frame
def test_candidates_are_the_sharpest_frames_in_frame_order__label_1_1(sharpness, limit):
    chosen = candidate_frames(sharpness, limit)
    assert chosen == sorted(set(chosen))
    assert len(chosen) == min(max(limit, 0), len(sharpness))
    outside = set(range(len(sharpness))) - set(chosen)
    for left in outside:
        for taken in chosen:
            assert sharpness[left] < sharpness[taken] or (
                sharpness[left] == sharpness[taken] and left > taken
            )


@given(st.one_of(st.none(), st.text(max_size=6), st.integers(-5, 300).map(str)))
def test_a_bad_limit_means_the_default_and_a_good_one_is_used__label_1_3(raw):
    value = candidate_limit(raw)
    if raw is not None and raw.strip().isdecimal() and int(raw) <= labels.MAX_LABEL_CANDIDATES:
        assert value == int(raw)
    else:
        assert value == LABEL_CANDIDATES


def test_the_limit_comes_from_the_environment_and_zero_turns_the_pass_off__label_1_3(monkeypatch):
    monkeypatch.delenv(labels.CANDIDATES_ENV, raising=False)
    assert candidate_limit() == 24
    monkeypatch.setenv(labels.CANDIDATES_ENV, "0")
    assert candidate_limit() == 0
    assert candidate_frames([1.0, 2.0], candidate_limit()) == []
    monkeypatch.setenv(labels.CANDIDATES_ENV, "twelve")
    assert candidate_limit() == 24


FRAME = (100, 100)
crop_boxes = st.builds(
    TextBox,
    st.tuples(st.integers(0, 150), st.integers(0, 150), st.integers(1, 80), st.integers(1, 80)),
    st.text(alphabet="ABC012 ", min_size=0, max_size=6),
    st.sampled_from([0.4, 0.9]),
)


@given(
    st.lists(boxes, max_size=5),
    st.lists(crop_boxes, max_size=6),
    st.tuples(st.integers(0, 90), st.integers(0, 90)),
)
@example([TextBox((0, 0, 5, 5), "WD40", 0.9)], [TextBox((10, 10, 20, 20), "WD40", 0.9)], (0, 0))
def test_the_second_read_only_adds_boxes_with_new_text_inside_the_frame__label_3_1_3_2(old, found, origin):
    merged = add_new_boxes(old, found, origin, 2, FRAME)
    assert merged[: len(old)] == old
    known = {"".join(box.text.split()).casefold() for box in old}
    for box in merged[len(old) :]:
        x, y, w, h = box.box
        assert "".join(box.text.split()).casefold() not in known
        assert 0 <= x < x + w <= FRAME[0] and 0 <= y < y + h <= FRAME[1]
    assert add_new_boxes(merged, found, origin, 2, FRAME) == merged


def test_an_added_box_maps_back_by_the_scale_and_the_crop_origin__label_3_2():
    old = [TextBox((0, 0, 5, 5), "WD40", 0.9)]
    found = [TextBox((20, 10, 31, 11), "MODEL 77", 0.9), TextBox((0, 0, 4, 4), " wd40 ", 0.9)]
    merged = add_new_boxes(old, found, (50, 60), 2, (200, 200))
    assert merged == [*old, TextBox((60, 65, 16, 6), "MODEL 77", 0.9)]
    # Rounded outward: x 20//2=10, right edge ceil(51/2)=26, so width 16; y 10//2=5, bottom ceil(21/2)=11.


def test_a_box_that_falls_outside_the_frame_is_clipped_or_dropped__label_3_2():
    found = [TextBox((0, 0, 60, 60), "EDGE", 0.9), TextBox((300, 300, 20, 20), "GONE", 0.9)]
    merged = add_new_boxes([], found, (80, 80), 2, (100, 100))
    assert merged == [TextBox((80, 80, 20, 20), "EDGE", 0.9)]
