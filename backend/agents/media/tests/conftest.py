"""Fixtures of the media stage tests: ffmpeg (or a skip) and a mocked bucket."""

from collections.abc import Iterator

import pytest

from agents.media.tests.clips import ffmpeg_exe
from jobs.tests.s3 import mocked_bucket


@pytest.fixture
def ffmpeg(settings) -> str:
    """The ffmpeg binary, also set as settings.FFMPEG_BIN. The test is skipped when there is none."""
    exe = ffmpeg_exe()
    if exe is None:
        pytest.skip("ffmpeg is not installed")
    settings.FFMPEG_BIN = exe
    return exe


@pytest.fixture
def s3(settings) -> Iterator[None]:
    with mocked_bucket(settings):
        yield
