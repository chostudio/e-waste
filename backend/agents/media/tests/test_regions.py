"""Label regions and crops over random boxes and frame sizes (media spec, requirements 5, 6.5)."""

from hypothesis import given
from hypothesis import strategies as st

from agents.media.index import (
    LABEL_REGIONS,
    LITTLE_TEXT_CHARS,
    MAX_IMAGES,
    TextBox,
    label_regions,
    plan_crops,
)
from agents.media.tests.test_index import index_of, processed_clips


@st.composite
def frames_of_text(draw):
    """Up to 4 kept frames of different sizes, each with text boxes that lie inside it."""
    sizes, ocr = {}, {}
    for frame in draw(st.sets(st.integers(0, 39), min_size=1, max_size=4)):
        width, height = draw(st.integers(8, 500)), draw(st.integers(8, 500))
        boxes = []
        for _ in range(draw(st.integers(0, 14))):
            x, y = draw(st.integers(0, width - 1)), draw(st.integers(0, height - 1))
            w, h = draw(st.integers(1, width - x)), draw(st.integers(1, height - y))
            boxes.append(TextBox((x, y, w, h), draw(st.text(alphabet="WD40 ", max_size=20)), 0.9))
        sizes[frame], ocr[frame] = (width, height), boxes
    return sizes, ocr


def inside(box, size) -> bool:
    x, y, w, h = box
    return 0 <= x and 0 <= y and w >= 1 and h >= 1 and x + w <= size[0] and y + h <= size[1]


@given(frames_of_text())
def test_at_most_four_regions_with_text_each_inside_its_frame_and_the_largest_first__media_5_1_5_2_5_3(case):
    sizes, ocr = case
    regions = label_regions(ocr, sizes)
    assert len(regions) <= LABEL_REGIONS == 4
    assert [region.chars for region in regions] == sorted((r.chars for r in regions), reverse=True)
    for region in regions:
        assert region.chars > 0
        assert inside(region.box, sizes[region.frame])
        assert region.chars <= sum(len("".join(b.text.split())) for b in ocr[region.frame])
        # The padded region holds at least one of the boxes it was merged from.
        assert any(
            region.box[0] <= x
            and region.box[1] <= y
            and x + w <= region.box[0] + region.box[2]
            and y + h <= region.box[1] + region.box[3]
            for (x, y, w, h) in (b.box for b in ocr[region.frame] if b.text.strip())
        )


@given(frames_of_text(), st.integers(0, 8))
def test_a_region_with_little_text_has_one_turned_copy_of_the_same_box_and_no_other_has__media_5_4(
    case, kept
):
    sizes, ocr = case
    regions = label_regions(ocr, sizes)
    crops = plan_crops(regions, kept)
    assert kept + len(crops) <= MAX_IMAGES
    assert len([crop for crop in crops if not crop.rotated_180]) == len(regions)
    for rank, region in enumerate(regions):
        mine = [crop for crop in crops if crop.rank == rank]
        assert [crop.rotated_180 for crop in mine] == (
            [False, True] if region.chars < LITTLE_TEXT_CHARS else [False]
        )
        assert all(crop.box == region.box and crop.frame == region.frame for crop in mine)


@given(processed_clips())
def test_the_stored_index_names_each_image_once_and_every_crop_lies_inside_its_frame__media_5_3_6_5(clip):
    index = index_of(*clip)
    keys = [item["key"] for item in (*index["frames"], *index["crops"])]
    assert len(set(keys)) == len(keys)
    assert all(key.startswith("media/") and ".." not in key for key in keys)
    for crop in index["crops"]:
        assert inside(crop["box"], (640, 480))
    frames = {frame["index"] for frame in index["frames"]}
    assert all(row["frame"] in frames for row in index["ocr"])
