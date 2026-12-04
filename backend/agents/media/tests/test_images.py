"""Buckets, sharpness, hashes and image sizes (media spec, requirements 3 and 6)."""

import cv2
import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from agents.media import video
from agents.media.selection import BUCKETS, bucket_of, near_duplicate

seeds = st.integers(0, 2**32 - 1)


def noise(seed: int, height: int, width: int) -> video.Image:
    return np.random.default_rng(seed).integers(0, 256, (height, width, 3), dtype=np.uint8)


@given(st.integers(1, 130))
@example(120)
@example(125)
def test_the_clip_is_eight_equal_time_buckets_in_frame_order__media_3_2(count):
    buckets = [bucket_of(index, count) for index in range(count)]
    assert buckets == sorted(buckets)
    assert all(0 <= bucket < BUCKETS for bucket in buckets)
    sizes = [buckets.count(bucket) for bucket in range(BUCKETS)]
    if count >= BUCKETS:
        assert min(sizes) >= 1
        assert max(sizes) - min(sizes) <= 1


@given(seeds, st.integers(8, 48), st.integers(8, 48), st.floats(0.5, 3))
def test_blurring_a_frame_never_makes_it_sharper__media_3_1(seed, height, width, sigma):
    image = noise(seed, height, width)
    blurred = cv2.GaussianBlur(image, (0, 0), sigma)
    assert video.sharpness(image) >= 0
    assert video.sharpness(blurred) <= video.sharpness(image)


@given(seeds, st.integers(0, 40))
def test_a_flat_frame_scores_zero_and_a_brighter_copy_has_the_same_hash__media_3_1_3_3(seed, lift):
    assert video.sharpness(np.full((32, 32, 3), 90, np.uint8)) == 0
    image = noise(seed, 32, 48) // 2 + 60  # values 60..187, so a lift of up to 40 never clips
    assert 0 <= video.dhash(image) < 2**64
    assert near_duplicate(video.dhash(image), video.dhash(image + np.uint8(lift)))


@given(st.integers(1, 300), st.integers(1, 300), st.integers(1, 64))
@example(1, 300, 20)
@example(300, 1, 20)
def test_an_image_is_scaled_down_to_the_limit_and_never_enlarged__media_6_1_6_2(height, width, limit):
    image = np.zeros((height, width, 3), np.uint8)
    out = video.fit_long_edge(image, limit)
    out_height, out_width = out.shape[:2]
    assert max(out_height, out_width) <= max(limit, max(height, width)) and min(out_height, out_width) >= 1
    if max(height, width) <= limit:
        assert out.shape == image.shape
    else:
        assert max(out_height, out_width) == limit
        # The aspect ratio holds to the rounding of one pixel on the short edge.
        assert abs(out_height * width - out_width * height) <= max(height, width)


@settings(max_examples=6, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(seeds, st.sampled_from([(1080, 1920), (1448, 2576), (1920, 1080), (2576, 1449)]))
def test_a_stored_image_is_under_5_megabytes_even_when_it_is_all_noise__media_6_3(seed, size):
    """The worst case for JPEG: no two pixels alike, at the largest size a crop may have."""
    data = video.jpeg(noise(seed, *size))
    assert len(data) < video.MAX_IMAGE_BYTES
    decoded = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    assert decoded is not None and decoded.shape[:2] == size
