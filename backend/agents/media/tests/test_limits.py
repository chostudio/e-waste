"""Duration and size limits and their messages (media spec, requirements 1 and 2)."""

import re

from hypothesis import example, given
from hypothesis import strategies as st

from agents.media import run as media

LIMIT = media.MAX_SECONDS + media.TOLERANCE_SECONDS
lengths = st.one_of(st.floats(0, 3600, allow_nan=False), st.sampled_from([30.0, 30.03, LIMIT, LIMIT + 1e-6]))


@given(lengths, lengths)
@example(LIMIT, LIMIT + 1e-6)
def test_the_length_check_is_one_threshold_and_never_lets_a_longer_clip_pass__media_1_1_1_2(a, b):
    short, long = sorted((a, b))
    assert (media.duration_error(short) is not None) == (short > LIMIT)
    if media.duration_error(short) is not None:
        assert media.duration_error(long) is not None


@given(st.floats(LIMIT, 3600, exclude_min=True, allow_nan=False))
@example(31.04)
@example(31.05)
def test_the_length_in_the_message_is_rounded_to_a_tenth_and_is_over_the_limit__media_1_1(seconds):
    message = media.duration_error(seconds)
    assert message is not None
    shown = float(re.search(r"is (\d+\.\d) seconds long; the limit is 30 seconds", message).group(1))
    assert abs(shown - seconds) <= 0.05 + 1e-9
    assert shown > media.MAX_SECONDS


@given(st.integers(100_000, 10_000_000_000))
@example(2_500_000)
@example(1_500_000)
@example(300_000_000)
def test_the_size_in_the_message_never_states_more_than_the_limit__media_1_4(limit):
    """A file over `limit` bytes is refused, so the megabytes shown must not exceed `limit`, or a user could
    read "over the 3 MB limit" under a 2.5 MB file that was refused."""
    shown = float(media.megabytes(limit))
    assert shown * 1e6 <= limit < (shown + 0.1) * 1e6 + 1e-3


def test_the_size_limit_is_named_in_whole_megabytes_when_it_is_whole__media_1_4():
    assert media.megabytes(300 * 1000 * 1000) == "300"
    assert media.megabytes(2_500_000) == "2.5"
