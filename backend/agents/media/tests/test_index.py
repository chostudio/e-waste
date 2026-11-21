"""Label regions, the image budget and the index (media spec input, 5 to 7, and the last three properties)."""

import json
import random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agents.media.index import (
    LABEL_REGIONS,
    LITTLE_TEXT_CHARS,
    MAX_IMAGES,
    Crop,
    Region,
    TextBox,
    build_index,
    label_regions,
    plan_crops,
)
from agents.media.selection import Selection, select_frames

SIZE = (640, 480)


@st.composite
def text_boxes(draw):
    x, y = draw(st.integers(0, SIZE[0] - 1)), draw(st.integers(0, SIZE[1] - 1))
    w, h = draw(st.integers(1, SIZE[0] - x)), draw(st.integers(1, SIZE[1] - y))
    text = draw(st.text(alphabet="WD40EZRZ -", max_size=30))
    return TextBox((x, y, w, h), text, draw(st.floats(0, 1)))


@st.composite
def processed_clips(draw):
    """What the stage knows before it writes the index: sharpness, the selection and the kept frames' OCR."""
    count = draw(st.integers(1, 40))
    sharpness = draw(st.lists(st.floats(0, 500), min_size=count, max_size=count))
    hashes = draw(st.lists(st.integers(0, 2**64 - 1), min_size=count, max_size=count))
    selection = select_frames(sharpness, hashes)
    ocr = {index: draw(st.lists(text_boxes(), max_size=8)) for index in selection.kept}
    return sharpness, selection, ocr


def index_of(sharpness, selection, ocr) -> dict:
    regions = label_regions(ocr, {index: SIZE for index in selection.kept})
    return build_index(
        video_sha256="0" * 64,
        ffmpeg_filter="fps=4,scale='min(1920,iw)':-2",
        sharpness=sharpness,
        selection=selection,
        ocr=ocr,
        crops=plan_crops(regions, len(selection.kept)),
    )


@given(processed_clips())
def test_every_crop_and_ocr_row_comes_from_a_kept_frame__media_4_5(clip):
    index = index_of(*clip)
    _, selection, _ = clip
    kept = {frame["index"] for frame in index["frames"]}
    assert kept == set(selection.kept)
    assert {crop["frame"] for crop in index["crops"]} <= kept
    assert {row["frame"] for row in index["ocr"]} <= kept


@given(processed_clips())
def test_frames_crops_and_turned_copies_never_number_more_than_20__media_6(clip):
    index = index_of(*clip)
    assert len(index["frames"]) + len(index["crops"]) <= MAX_IMAGES == 20
    assert len({crop["key"] for crop in index["crops"]}) == len(index["crops"])


@given(st.integers(0, MAX_IMAGES), st.lists(st.integers(1, 40), max_size=30))
def test_the_image_budget_holds_for_any_number_of_frames_and_regions__media_6(frames_kept, chars):
    regions = [Region(0, (0, 0, 10, 10), count) for count in chars]
    assert frames_kept + len(plan_crops(regions, frames_kept)) <= MAX_IMAGES


@given(processed_clips(), st.randoms(use_true_random=False))
def test_the_same_frames_and_settings_give_the_same_index__media_7(clip, rng: random.Random):
    """However the OCR engine orders its boxes, the stored index is the same file."""
    sharpness, selection, ocr = clip
    shuffled = {}
    for frame in rng.sample(list(ocr), len(ocr)):
        boxes = list(ocr[frame])
        rng.shuffle(boxes)
        shuffled[frame] = boxes
    first = json.dumps(index_of(sharpness, selection, ocr))
    assert json.dumps(index_of(sharpness, selection, shuffled)) == first


def test_at_most_four_regions_are_kept_those_with_the_most_text__media_5():
    words = ["A", "BB", "CCC", "DDDD", "EEEEE", "FFFFFF"]
    # Six labels far apart on one frame; the region with "A" has the least text.
    ocr = {0: [TextBox((10 + 100 * i, 10 + 70 * i, 40, 20), word, 0.9) for i, word in enumerate(words)]}
    regions = label_regions(ocr, {0: SIZE})
    assert len(regions) == LABEL_REGIONS == 4
    assert [region.chars for region in regions] == [6, 5, 4, 3]


def test_a_region_with_little_text_also_gets_a_turned_copy__media_5():
    short = Region(3, (0, 0, 50, 20), LITTLE_TEXT_CHARS - 1)
    long = Region(5, (0, 0, 50, 20), LITTLE_TEXT_CHARS)
    assert plan_crops([long, short], frames_kept=8) == [
        Crop(0, 5, (0, 0, 50, 20), False),
        Crop(1, 3, (0, 0, 50, 20), False),
        Crop(1, 3, (0, 0, 50, 20), True),
    ]


def test_the_index_refuses_ocr_rows_from_a_frame_that_was_not_kept__media_4():
    selection = Selection(kept=(0,), ranked={bucket: () for bucket in range(8)})
    with pytest.raises(ValueError, match="kept frames"):
        build_index(
            video_sha256="0" * 64,
            ffmpeg_filter="fps=4",
            sharpness=[1.0, 2.0],
            selection=selection,
            ocr={1: [TextBox((0, 0, 5, 5), "X", 0.5)]},
            crops=[],
        )
