"""Choosing the overview frames (media spec input, requirement 3, and its first property)."""

from hypothesis import example, given
from hypothesis import strategies as st

from agents.media.selection import BUCKETS, NEAR_DUPLICATE_BITS, select_frames

# A few unrelated 64-bit hashes; flipping a handful of bits makes near-duplicates of them.
BASES = [0, 0xFFFF_FFFF_0000_0000, 0x0F0F_0F0F_0F0F_0F0F, 0xAAAA_5555_AAAA_5555]
hashes = st.builds(
    lambda base, flips: base ^ sum(1 << bit for bit in flips),
    st.sampled_from(BASES),
    st.sets(st.integers(0, 63), max_size=NEAR_DUPLICATE_BITS + 3),
)
# Small whole numbers, so equal sharpness happens often.
clips = st.integers(1, 40).flatmap(
    lambda count: st.tuples(
        st.lists(st.integers(0, 12).map(float), min_size=count, max_size=count),
        st.lists(hashes, min_size=count, max_size=count),
    )
)


def same_view(a: int, b: int) -> bool:
    return bin(a ^ b).count("1") <= NEAR_DUPLICATE_BITS


def in_bucket(index: int, count: int, bucket: int) -> bool:
    """The clip is split into 8 equal time spans; frame `index` starts at index/count of the clip."""
    return bucket * count <= BUCKETS * index < (bucket + 1) * count


@given(clips)
@example(([5.0] * 16, [BASES[0]] * 16))  # one view all along: only the first bucket keeps a frame
def test_each_bucket_keeps_its_sharpest_frame_that_is_new__media_3(clip):
    sharpness, frame_hashes = clip
    count = len(sharpness)
    kept = select_frames(sharpness, frame_hashes).kept

    assert len(kept) <= BUCKETS
    buckets = [next(b for b in range(BUCKETS) if in_bucket(index, count, b)) for index in kept]
    assert len(set(buckets)) == len(kept), "two kept frames share a bucket"
    if count < BUCKETS:
        assert sorted(kept) == list(range(count))
        return
    earlier: list[int] = []
    for bucket in range(BUCKETS):
        members = [i for i in range(count) if in_bucket(i, count, bucket)]
        new = [i for i in members if not any(same_view(frame_hashes[i], frame_hashes[k]) for k in earlier)]
        chosen = [k for k in kept if k in members]
        if not new:
            assert chosen == [], f"bucket {bucket} kept a near-duplicate"
            continue
        assert len(chosen) == 1, f"bucket {bucket} has a new view but kept nothing"
        assert sharpness[chosen[0]] == max(sharpness[i] for i in new)
        earlier.append(chosen[0])


@given(clips)
def test_ranked_lists_every_other_frame_of_a_bucket_sharpest_first__media_3(clip):
    sharpness, frame_hashes = clip
    count = len(sharpness)
    selection = select_frames(sharpness, frame_hashes)
    assert sorted(selection.ranked) == list(range(BUCKETS))
    for bucket, others in selection.ranked.items():
        members = {i for i in range(count) if in_bucket(i, count, bucket)}
        assert set(others) == members - set(selection.kept)
        assert len(others) == len(set(others))
        scores = [sharpness[i] for i in others]
        assert scores == sorted(scores, reverse=True)


DISTINCT = [0xFF << (4 * i) for i in range(16)]  # any two differ in at least 8 bits


def test_a_clip_of_new_views_keeps_the_sharpest_frame_of_each_bucket__media_3():
    # 16 frames, 2 per bucket. In bucket 3 (frames 6 and 7) the later frame is the sharper one.
    sharpness = [10.0, 1.0] * 8
    sharpness[6], sharpness[7] = 2.0, 9.0
    assert select_frames(sharpness, DISTINCT).kept == (0, 2, 4, 7, 8, 10, 12, 14)


def test_a_near_duplicate_gives_way_to_the_next_sharpest_frame__media_3():
    # Frame 2, the sharpest of bucket 1, shows the view frame 0 already shows: frame 3 is kept instead.
    frame_hashes = list(DISTINCT)
    frame_hashes[2] = DISTINCT[0] ^ 0b111
    sharpness = [10.0, 1.0] * 8
    assert select_frames(sharpness, frame_hashes).kept == (0, 3, 4, 6, 8, 10, 12, 14)
