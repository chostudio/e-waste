"""What a failed run of the bpy worker stage leaves behind, and what its error may say.

The text of every error here becomes Job.error, which the client shows: it names no path of the server, no
value of an operator's setting and no text the stage did not write itself or check. A run that fails after it
began to store files takes them out again. Blender is the fake worker (conftest.py).
"""

from typing import Any

import pytest
from botocore.exceptions import EndpointConnectionError
from celery.exceptions import SoftTimeLimitExceeded

from agents.bpy_worker.run import run
from agents.bpy_worker.tests.conftest import Fake, demo_inputs
from jobs import storage
from jobs.models import Job
from jobs.tests.s3 import keys_under

pytestmark = pytest.mark.django_db

UNREACHABLE = EndpointConnectionError(endpoint_url="http://s3.internal.example:9000")


def own_job() -> Job:
    return Job.objects.create()


def stored(job: Job) -> list[str]:
    return keys_under(storage.job_prefix(job.id))


def failing_put(monkeypatch: pytest.MonkeyPatch, at: int, error: BaseException) -> list[str]:
    """Make the `at`-th storage.put of the test raise `error`; the list fills with the keys it was given."""
    real, tried = storage.put, []

    def put(key: str, body: bytes, content_type: str) -> None:
        tried.append(key)
        if len(tried) == at:
            raise error
        real(key, body, content_type)

    monkeypatch.setattr(storage, "put", put)
    return tried


# Files stored before the run failed


def test_an_upload_that_fails_part_way_takes_back_what_the_run_stored__orchestrator_7(
    fake: Fake, monkeypatch
):
    tried = failing_put(monkeypatch, 3, UNREACHABLE)
    job = own_job()
    with pytest.raises(storage.StorageError) as raised:
        run(job, demo_inputs())
    assert str(raised.value) == "The 3D model files could not be stored. Try again."
    assert len(tried) == 3
    assert stored(job) == []


def test_the_soft_time_limit_between_two_uploads_takes_back_the_first__orchestrator_7(
    fake: Fake, monkeypatch
):
    failing_put(monkeypatch, 2, SoftTimeLimitExceeded())
    job = own_job()
    with pytest.raises(SoftTimeLimitExceeded):
        run(job, demo_inputs())
    assert stored(job) == []
    assert fake.left_behind() == []


def test_a_removal_that_fails_too_is_logged_and_the_first_error_stands__orchestrator_7(
    fake: Fake, monkeypatch, caplog
):
    tried = failing_put(monkeypatch, 2, UNREACHABLE)

    def delete(key: str) -> Any:
        raise EndpointConnectionError(endpoint_url="http://s3.internal.example:9000")

    monkeypatch.setattr(storage, "delete", delete)
    job = own_job()
    with pytest.raises(storage.StorageError) as raised:
        run(job, demo_inputs())
    assert str(raised.value) == "The 3D model files could not be stored. Try again."
    assert stored(job) == tried[:1]
    assert f"could not remove {tried[0]} after the failed upload" in caplog.text
