"""Fixtures for every job test: a mocked bucket and empty rate-limit counters."""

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
