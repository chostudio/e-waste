"""Test setup shared by every backend test."""

import pytest

from config.celery import app


@pytest.fixture(autouse=True, scope="session")
def eager_celery() -> None:
    """Run every Celery chain inside the calling test: no broker, no worker, and errors surface."""
    app.conf.task_always_eager = True
    app.conf.task_eager_propagates = True
