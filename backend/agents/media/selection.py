"""Which decoded frames become overview frames (media spec input, requirement 3). Pure code.

The clip is split into 8 equal time buckets. Each bucket keeps its sharpest frame, unless that frame is a
near-duplicate of a frame an earlier bucket kept; then it takes its next-sharpest frame, and so on. A bucket
whose frames are all near-duplicates keeps none. A clip with fewer than 8 decoded frames keeps them all.
"""

from collections.abc import Sequence
from dataclasses import dataclass

BUCKETS = 8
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
    """Kept frame indices, in bucket order: at most one per bucket."""
    ranked: dict[int, tuple[int, ...]]
    """For each bucket, its other frames, sharpest first: what a Detector rerun may ask for next."""


def select_frames(sharpness: Sequence[float], hashes: Sequence[int]) -> Selection:
    count = len(sharpness)
    if len(hashes) != count:
        raise ValueError("one hash per frame")
    members: dict[int, list[int]] = {bucket: [] for bucket in range(BUCKETS)}
    for index in range(count):
        members[bucket_of(index, count)].append(index)
    kept: list[int] = []
    ranked: dict[int, tuple[int, ...]] = {}
    for bucket in range(BUCKETS):
        # Sharpest first; an equal score goes to the earlier frame, so the choice never depends on luck.
        order = sorted(members[bucket], key=lambda index: (-sharpness[index], index))
        if count < BUCKETS:
            choice = order[0] if order else None
        else:
            choice = next(
                (i for i in order if not any(near_duplicate(hashes[i], hashes[k]) for k in kept)), None
            )
        if choice is not None:
            kept.append(choice)
        ranked[bucket] = tuple(index for index in order if index != choice)
    return Selection(tuple(kept), ranked)
