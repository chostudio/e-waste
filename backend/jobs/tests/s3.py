"""A mocked S3 bucket for tests (moto): no network, and a fresh bucket for every test."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from moto import mock_aws

from jobs import storage

BUCKET = "e-waste-test"
REGION = "us-west-2"


@contextmanager
def mocked_bucket(settings: Any) -> Iterator[None]:
    """Point the storage settings at moto and create the bucket. `settings` is pytest-django's fixture."""
    # moto answers only for Amazon's own endpoints, so a SeaweedFS URL from the environment must not leak in.
    settings.S3_ENDPOINT_URL = None
    settings.S3_PUBLIC_ENDPOINT_URL = None
    settings.S3_BUCKET = BUCKET
    settings.AWS_REGION = REGION
    settings.AWS_ACCESS_KEY_ID = "testing"
    settings.AWS_SECRET_ACCESS_KEY = "testing"
    with mock_aws():
        storage.client().create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "us-west-2"}
        )
        yield


def keys_under(prefix: str) -> list[str]:
    return sorted(storage.list_keys(prefix))
