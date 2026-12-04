"""Label-aware choice of overview frames (label-aware-frames spec, requirement 2 and properties 1 to 8)."""

import random

from hypothesis import example, given
from hypothesis import strategies as st

from agents.media.selection import (
    BUCKETS,
    MAX_FRAMES,
    MAX_LABEL_FRAMES,
    bucket_of,
    near_duplicate,
    select_frames,
)
from agents.media.tests.test_selection import DISTINCT, clips, hashes

# A clip of 8 to 40 frames, and a label score for some of them (a missing frame has no score).
long_clips = st.integers(BUCKETS, 40).flatmap(
    lambda count: st.tuples(
        st.lists(st.integers(0, 12).map(float), min_size=count, max_size=count),
        st.lists(hashes, min_size=count, max_size=count),
        st.dictionaries(st.integers(0, count - 1), st.integers(0, 6), max_size=count),
    )
)


def today(sharpness: list[float], frame_hashes: list[int]) -> tuple[int, ...]:
    """The choice before this feature, written out again as an oracle: the sharpest frame of each bucket that
    is not a near-duplicate of an earlier one (all frames of a clip under 8)."""
    count = len(sharpness)
    kept: list[int] = []
    for bucket in range(BUCKETS):
        order = sorted(
            (i for i in range(count) if bucket_of(i, count) == bucket), key=lambda i: (-sharpness[i], i)
        )
        if count < BUCKETS:
            choice = order[0] if order else None
        else:
            choice = next(
                (i for i in order if not any(near_duplicate(frame_hashes[i], frame_hashes[k]) for k in kept)),
                None,
            )
        if choice is not None:
            kept.append(choice)
    return tuple(kept)


def best_label_frame(sharpness: list[float], scores: dict[int, int]) -> int:
    return min((i for i, s in scores.items() if s > 0), key=lambda i: (-scores[i], -sharpness[i], i))


@given(long_clips)
def test_the_choice_is_bounded_sorted_and_distinct__label_2_4(clip):
    sharpness, frame_hashes, scores = clip
    kept = select_frames(sharpness, frame_hashes, scores).kept
    assert len(kept) <= min(MAX_FRAMES, len(sharpness))
    assert list(kept) == sorted(set(kept))
    assert all(0 <= index < len(sharpness) for index in kept)


@given(clips, st.dictionaries(st.integers(0, 39), st.integers(0, 6)))
def test_a_short_clip_keeps_every_frame__label_2_6(clip, scores):
    sharpness, frame_hashes = clip
    if len(sharpness) < BUCKETS:
        kept = select_frames(sharpness, frame_hashes, scores).kept
        assert kept == tuple(range(len(sharpness)))


@given(long_clips)
@example(([5.0] * 16, [0] * 16, {9: 2}))  # one view all along, the label on a frame in the middle
def test_the_frame_with_the_best_label_score_is_kept__label_2_1(clip):
    sharpness, frame_hashes, scores = clip
    if any(score > 0 for score in scores.values()):
        selection = select_frames(sharpness, frame_hashes, scores)
        assert best_label_frame(sharpness, scores) in selection.kept
        assert selection.labelled[0] == best_label_frame(sharpness, scores)


@given(long_clips)
def test_label_frames_are_few_ordered_and_different_views__label_2_2(clip):
    sharpness, frame_hashes, scores = clip
    selection = select_frames(sharpness, frame_hashes, scores)
    labelled = selection.labelled
    assert len(labelled) <= MAX_LABEL_FRAMES
    assert set(labelled) <= set(selection.kept)
    assert all(scores.get(index, 0) > 0 for index in labelled)
    ranks = [(-scores[i], -sharpness[i], i) for i in labelled]
    assert ranks == sorted(ranks)
    assert not any(
        near_duplicate(frame_hashes[a], frame_hashes[b]) for a in labelled for b in labelled if a < b
    )


@given(long_clips)
def test_a_frame_with_a_score_that_is_skipped_has_a_label_frame_of_the_same_view_or_a_better_rank__label_2_2(
    clip,
):
    """A candidate with a score that is not a label frame is a near-duplicate of one, or came after 3."""
    sharpness, frame_hashes, scores = clip
    labelled = select_frames(sharpness, frame_hashes, scores).labelled
    for index, score in scores.items():
        if score > 0 and index not in labelled and len(labelled) < MAX_LABEL_FRAMES:
            assert any(near_duplicate(frame_hashes[index], frame_hashes[k]) for k in labelled)


@given(long_clips)
def test_the_same_input_gives_the_same_choice_in_any_insertion_order__label_2_7(clip):
    sharpness, frame_hashes, scores = clip
    items = list(scores.items())
    random.Random(len(items)).shuffle(items)
    first = select_frames(sharpness, frame_hashes, scores)
    assert first == select_frames(sharpness, frame_hashes, scores)
    assert first == select_frames(sharpness, frame_hashes, dict(items))


@given(long_clips | clips.map(lambda clip: (*clip, {})))
def test_with_no_label_text_the_choice_is_what_it_was_before__label_2_5(clip):
    sharpness, frame_hashes, _ = clip
    zeros = dict.fromkeys(range(len(sharpness)), 0)
    expected = today(sharpness, frame_hashes)
    for scores in (None, {}, zeros):
        selection = select_frames(sharpness, frame_hashes, scores)
        assert selection.kept == expected
        assert selection.labelled == ()
    assert select_frames(sharpness, frame_hashes, zeros) == select_frames(sharpness, frame_hashes)


@given(long_clips)
def test_no_two_kept_frames_show_the_same_view__label_2_4(clip):
    sharpness, frame_hashes, scores = clip
    kept = select_frames(sharpness, frame_hashes, scores).kept
    assert not any(near_duplicate(frame_hashes[a], frame_hashes[b]) for a in kept for b in kept if a < b)


@given(long_clips)
def test_fill_frames_spread_over_the_buckets_the_label_frames_leave__label_2_3(clip):
    sharpness, frame_hashes, scores = clip
    selection = select_frames(sharpness, frame_hashes, scores)
    count = len(sharpness)
    label_buckets = {bucket_of(i, count) for i in selection.labelled}
    fill = [i for i in selection.kept if i not in selection.labelled]
    fill_buckets = [bucket_of(i, count) for i in fill]
    assert len(set(fill_buckets)) == len(fill), "two fill frames share a bucket"
    assert not set(fill_buckets) & label_buckets, "a fill frame in a bucket that holds a label frame"
    assert len(fill) <= MAX_FRAMES - len(selection.labelled)


@given(long_clips)
def test_ranked_lists_what_the_kept_frames_leave_in_each_bucket__label_2_3(clip):
    sharpness, frame_hashes, scores = clip
    selection = select_frames(sharpness, frame_hashes, scores)
    count = len(sharpness)
    for bucket, others in selection.ranked.items():
        members = {i for i in range(count) if bucket_of(i, count) == bucket}
        assert set(others) == members - set(selection.kept)
        assert [sharpness[i] for i in others] == sorted((sharpness[i] for i in others), reverse=True)


def test_a_label_in_one_frame_is_kept_though_a_sharper_frame_of_its_bucket_shows_none__label_2_1():
    # 16 frames, 2 per bucket. Frame 7 is the sharper of bucket 3, but frame 6 shows the label.
    sharpness = [10.0, 1.0] * 8
    sharpness[6], sharpness[7] = 2.0, 9.0
    selection = select_frames(sharpness, DISTINCT, {6: 4})
    assert selection.kept == (0, 2, 4, 6, 8, 10, 12, 14)
    assert selection.labelled == (6,)


def test_three_label_frames_leave_five_slots_for_the_other_buckets__label_2_2_2_3():
    sharpness = [10.0, 1.0] * 8
    selection = select_frames(sharpness, DISTINCT, {1: 3, 5: 2, 9: 1, 13: 1})
    assert selection.labelled == (1, 5, 9)
    assert selection.kept == (1, 2, 5, 6, 9, 10, 12, 14)


def test_a_second_view_of_one_label_is_a_near_duplicate_and_gives_way__label_2_2():
    frame_hashes = list(DISTINCT)
    frame_hashes[3] = DISTINCT[2] ^ 0b11
    selection = select_frames([1.0] * 16, frame_hashes, {2: 5, 3: 4, 9: 1})
    assert selection.labelled == (2, 9)


def test_a_tie_in_label_score_goes_to_the_sharper_frame_then_the_earlier__label_2_1():
    sharpness = [1.0] * 16
    sharpness[11] = 3.0
    assert select_frames(sharpness, DISTINCT, {4: 2, 11: 2}).labelled == (11, 4)
    assert select_frames([1.0] * 16, DISTINCT, {4: 2, 11: 2}).labelled == (4, 11)


def test_label_frames_that_share_a_bucket_make_the_least_sharp_fill_frame_give_way__label_2_3_2_4():
    # Label frames 0, 1 and 2 hold buckets 0 and 1; six empty buckets compete for five slots. Bucket 4's
    # sharpest frame (8) is the least sharp of the six, so it goes, not the last bucket.
    sharpness = [2.0] * 16
    sharpness[8] = sharpness[9] = 1.0
    selection = select_frames(sharpness, DISTINCT, {0: 3, 1: 2, 2: 1})
    assert selection.labelled == (0, 1, 2)
    assert selection.kept == (0, 1, 2, 4, 6, 10, 12, 14)


def test_on_a_tie_in_sharpness_the_later_fill_frame_gives_way__label_2_3_2_4():
    selection = select_frames([1.0] * 16, DISTINCT, {0: 3, 1: 2, 2: 1})
    assert selection.kept == (0, 1, 2, 4, 6, 8, 10, 12)
