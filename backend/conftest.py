"""Test setup shared by every backend test."""

import os

# On macOS a forked child that asks the system for proxy settings (urllib's _scproxy, which requests calls
# before every HTTP request) is killed with SIGSEGV: 28 "Python quit unexpectedly" dialogs on 2026-11-22
# under mutmut. With NO_PROXY set to "*" urllib answers from the environment and never asks macOS.
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "*"

import pytest  # noqa: E402
from hypothesis import settings as hypothesis_settings

from config.celery import app

# A property's first example pays for imports and cold caches, so Hypothesis' default 200 ms deadline fails a
# correct test now and then (it did, in agents/llm/tests/test_canonical.py). The properties here are about
# results, not speed.
hypothesis_settings.register_profile("project", deadline=None)
hypothesis_settings.load_profile("project")


@pytest.fixture(autouse=True, scope="session")
def eager_celery() -> None:
    """Run every Celery chain inside the calling test: no broker, no worker, and errors surface."""
    app.conf.task_always_eager = True
    app.conf.task_eager_propagates = True
