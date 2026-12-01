"""`manage.py ensure_bucket` (the upload path needs its bucket to exist)."""

from io import StringIO
from typing import Any

import pytest
from botocore.exceptions import ClientError
from django.core.management import call_command
from moto import mock_aws

from jobs import storage


@pytest.fixture
def empty_store(settings):
    """A mocked object store with no bucket at all (the shared fixture already made one, in its own mock)."""
    settings.S3_BUCKET = "e-waste-new"
    with mock_aws():
        yield


def run_all() -> tuple[str, str]:
    out, err = StringIO(), StringIO()
    call_command("ensure_bucket", stdout=out, stderr=err)
    return out.getvalue().strip(), err.getvalue().strip()


def run() -> str:
    """The first line of the command's output: what it did to the bucket itself."""
    return run_all()[0].splitlines()[0]


def cors_rules() -> list[Any]:
    return list(storage.client().get_bucket_cors(Bucket="e-waste-new")["CORSRules"])


def test_the_bucket_allows_a_browser_put_with_a_content_type_from_the_upload_origins(empty_store, settings):
    settings.UPLOAD_CORS_ORIGINS = ["https://app.example.org"]
    run()
    (rule,) = cors_rules()
    assert "PUT" in rule["AllowedMethods"]
    assert rule["AllowedHeaders"] == ["Content-Type"]
    assert rule["AllowedOrigins"] == ["https://app.example.org"]


def test_the_bucket_lets_the_viewer_fetch_a_model_file_from_the_same_origins(empty_store, settings):
    """The viewer loads the GLB with fetch(), from the site's origin to the bucket's: a GET under CORS."""
    settings.UPLOAD_CORS_ORIGINS = ["https://app.example.org"]
    out, _ = run_all()
    (rule,) = cors_rules()
    assert rule["AllowedMethods"] == ["GET", "PUT"]
    assert out.splitlines()[-1] == "CORS: GET, and PUT with Content-Type, from https://app.example.org"


def test_an_existing_bucket_gets_the_cors_rule_too(empty_store, settings):
    run()
    settings.UPLOAD_CORS_ORIGINS = ["https://changed.example.org"]
    assert run() == "bucket e-waste-new exists"
    assert [rule["AllowedOrigins"] for rule in cors_rules()] == [["https://changed.example.org"]]


def test_a_store_that_refuses_the_cors_call_gets_a_warning_and_exit_zero(empty_store, monkeypatch):
    real = storage.client

    class RefusesCors:
        def __init__(self) -> None:
            self.inner = real()

        def __getattr__(self, name):
            return getattr(self.inner, name)

        def put_bucket_cors(self, **params):
            raise ClientError({"Error": {"Code": "NotImplemented", "Message": "no CORS"}}, "PutBucketCors")

    monkeypatch.setattr(storage, "client", RefusesCors)
    out, err = run_all()  # raises on a non-zero exit
    assert out == "bucket e-waste-new created"
    assert "warning" in err and "CORS" in err


@pytest.mark.parametrize(
    ("site_host", "explicit", "expected"),
    [
        ("example.org", "", ["https://example.org"]),
        ("", "", ["http://localhost:5173", "http://127.0.0.1:5173"]),
        ("example.org", "https://a.test, https://b.test", ["https://a.test", "https://b.test"]),
    ],
)
def test_the_upload_origins_default_to_the_site_then_the_dev_server(
    monkeypatch, site_host, explicit, expected
):
    import importlib

    from config import settings as module

    monkeypatch.setenv("SITE_HOST", site_host)
    monkeypatch.setenv("UPLOAD_CORS_ORIGINS", explicit)
    assert importlib.reload(module).UPLOAD_CORS_ORIGINS == expected
    monkeypatch.undo()
    importlib.reload(module)


def test_a_missing_bucket_is_created_and_then_takes_objects(empty_store):
    assert run() == "bucket e-waste-new created"
    storage.put("jobs/x/video", b"clip", "video/mp4")
    assert storage.get("jobs/x/video") == b"clip"


def test_an_existing_bucket_and_its_objects_are_left_alone(empty_store):
    run()
    storage.put("jobs/x/video", b"clip", "video/mp4")
    assert run() == "bucket e-waste-new exists"
    assert storage.get("jobs/x/video") == b"clip"
