"""Fixtures for every job test: a mocked bucket, empty rate-limit counters, and upload jobs allowed."""

from collections.abc import Iterator

import pytest
from django.core.cache import caches

from jobs.tests.s3 import mocked_bucket


@pytest.fixture(autouse=True)
def s3(settings) -> Iterator[None]:
    """Deleting a job and the media stage reach storage, so every test gets an empty mocked bucket."""
    with mocked_bucket(settings):
        yield


@pytest.fixture(autouse=True)
def fresh_rate_limits(settings) -> None:
    """Many tests create a demo job from the same test client address; each starts with no count.

    The counts live in memory here, so clearing them never empties a developer's Redis (REDIS_URL).
    """
    throttle = {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "throttle-tests"}
    settings.CACHES = {**settings.CACHES, "throttle": throttle}
    caches["throttle"].clear()


@pytest.fixture(autouse=True)
def live_uploads(settings) -> None:
    """These tests make upload jobs, which a host takes only with LIVE_UPLOADS=1 (config/settings.py)."""
    settings.LIVE_UPLOADS = True
