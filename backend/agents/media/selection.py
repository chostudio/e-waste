"""Which decoded frames become overview frames (media spec input, requirement 3; label-aware-frames spec).

The clip is split into 8 equal time buckets. Up to 3 label frames come first: the frames with the highest
label score, each a different view from the ones before it. Each bucket without a label frame then keeps its
sharpest frame, unless that frame is a near-duplicate of a frame already kept; then it takes its next-sharpest
frame, and so on. A bucket whose frames are all near-duplicates keeps none. At most 8 frames are kept. A clip
with fewer than 8 decoded frames keeps them all. With no label scores the result is the sharpest frame per
bucket.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

BUCKETS = 8
# Label-aware-frames 2.2 and 2.4.
MAX_LABEL_FRAMES = 3
MAX_FRAMES = BUCKETS
# Two frames are near-duplicates when their 64-bit difference hashes differ in at most this many bits.
NEAR_DUPLICATE_BITS = 5


def bucket_of(index: int, count: int) -> int:
    """The time bucket of decoded frame `index` out of `count`: frame i spans [i, i+1) of `count` slots."""
    return index * BUCKETS // count


def near_duplicate(hash_a: int, hash_b: int) -> bool:
    return (hash_a ^ hash_b).bit_count() <= NEAR_DUPLICATE_BITS


@dataclass(frozen=True)
class Selection:
    kept: tuple[int, ...]
    """Kept frame indices in time order: at most 8, and one per bucket unless a bucket holds label frames."""
    ranked: dict[int, tuple[int, ...]]
    """For each bucket, its other frames, sharpest first: what a Detector rerun may ask for next."""
    labelled: tuple[int, ...] = ()
    """The kept frames chosen for their label score, best first."""


def label_frames(
    sharpness: Sequence[float], hashes: Sequence[int], label_scores: Mapping[int, int]
) -> tuple[int, ...]:
    """Up to MAX_LABEL_FRAMES frames by falling label score, then sharpness, then time; a score of 0 or a
    near-duplicate of a frame already taken is skipped."""
    count = len(sharpness)
    scored = [index for index, score in label_scores.items() if 0 <= index < count and score > 0]
    scored.sort(key=lambda index: (-label_scores[index], -sharpness[index], index))
    chosen: list[int] = []
    for index in scored:
        if len(chosen) == MAX_LABEL_FRAMES:
            break
        if not any(near_duplicate(hashes[index], hashes[k]) for k in chosen):
            chosen.append(index)
    return tuple(chosen)


def select_frames(
    sharpness: Sequence[float], hashes: Sequence[int], label_scores: Mapping[int, int] | None = None
) -> Selection:
    count = len(sharpness)
    if len(hashes) != count:
        raise ValueError("one hash per frame")
    members: dict[int, list[int]] = {bucket: [] for bucket in range(BUCKETS)}
    for index in range(count):
        members[bucket_of(index, count)].append(index)
    # A clip with fewer than 8 frames keeps them all, so there is nothing to choose among.
    labelled = label_frames(sharpness, hashes, label_scores or {}) if count >= BUCKETS else ()
    fill: list[int] = []
    held = {bucket_of(index, count) for index in labelled}
    orders: dict[int, list[int]] = {}
    for bucket in range(BUCKETS):
        # Sharpest first; an equal score goes to the earlier frame, so the choice never depends on luck.
        order = sorted(members[bucket], key=lambda index: (-sharpness[index], index))
        orders[bucket] = order
        if count < BUCKETS:
            choice = order[0] if order else None
        elif bucket in held:
            choice = None
        else:
            taken = [*labelled, *fill]
            choice = next(
                (i for i in order if not any(near_duplicate(hashes[i], hashes[k]) for k in taken)), None
            )
        if choice is not None:
            fill.append(choice)
    # Label frames can share a bucket, which leaves more empty buckets than slots: the fill frames that are
    # least sharp give way (the later frame first on a tie), so the spread over time loses its weakest views.
    while len(labelled) + len(fill) > MAX_FRAMES:
        fill.remove(min(fill, key=lambda index: (sharpness[index], -index)))
    kept = [*labelled, *fill]
    ranked = {bucket: tuple(i for i in order if i not in kept) for bucket, order in orders.items()}
    return Selection(tuple(sorted(kept)), ranked, labelled)
