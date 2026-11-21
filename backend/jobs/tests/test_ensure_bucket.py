"""`manage.py ensure_bucket` (the upload path needs its bucket to exist)."""

from io import StringIO

import pytest
from django.core.management import call_command
from moto import mock_aws

from jobs import storage


@pytest.fixture
def empty_store(settings):
    """A mocked object store with no bucket at all (the shared fixture already made one, in its own mock)."""
    settings.S3_BUCKET = "e-waste-new"
    with mock_aws():
        yield


def run() -> str:
    out = StringIO()
    call_command("ensure_bucket", stdout=out)
    return out.getvalue().strip()


def test_a_missing_bucket_is_created_and_then_takes_objects(empty_store):
    assert run() == "bucket e-waste-new created"
    storage.put("jobs/x/video", b"clip", "video/mp4")
    assert storage.get("jobs/x/video") == b"clip"


def test_an_existing_bucket_and_its_objects_are_left_alone(empty_store):
    run()
    storage.put("jobs/x/video", b"clip", "video/mp4")
    assert run() == "bucket e-waste-new exists"
    assert storage.get("jobs/x/video") == b"clip"
