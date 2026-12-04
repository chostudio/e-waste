"""Object storage for job files, over the S3 API (Amazon S3, or SeaweedFS in compose.yaml).

Every object of a job lives under its prefix, `jobs/<job id>/`, so deleting a job's files is one prefix delete
(orchestrator spec input, requirement 7). The raw video is `jobs/<job id>/video`. A client is made per call:
it is cheap next to a stage, and it keeps no state between tests.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    IncompleteReadError,
    ReadTimeoutError,
    ResponseStreamingError,
)
from django.conf import settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

ROOT = "jobs/"
# S3 deletes at most this many keys in one DeleteObjects call.
DELETE_BATCH = 1000


class NotFound(LookupError):
    """No object has this key."""


class StorageError(RuntimeError):
    """The object store answered, but did not do what was asked."""


class ObjectChanged(RuntimeError):
    """The object is not the one that was checked: its ETag differs."""


class ObjectTooLarge(RuntimeError):
    """The object is larger than the caller allows."""


# A download that breaks mid-stream is read again, this many times in all.
DOWNLOAD_ATTEMPTS = 3
STREAM_ERRORS = (ResponseStreamingError, IncompleteReadError, ReadTimeoutError)

# What a caller catches to tell the user that storage is unavailable right now.
ERRORS = (BotoCoreError, ClientError, StorageError)


def megabytes(limit: int) -> str:
    """A byte limit in megabytes, cut down to a tenth: a file over `limit` is then over the figure shown too.
    Rounding to the nearest whole megabyte named 2 MB as the limit of 2.5 MB. The media stage and /uploaded
    both use it."""
    return f"{limit // 100_000 / 10:g}"


def job_prefix(job_id: UUID | str) -> str:
    return f"{ROOT}{job_id}/"


def video_key(job_id: UUID | str) -> str:
    return f"{job_prefix(job_id)}video"


def client(*, public: bool = False) -> "S3Client":
    """An S3 client; `public` signs URLs for the endpoint the user's browser reaches."""
    endpoint = settings.S3_PUBLIC_ENDPOINT_URL if public else settings.S3_ENDPOINT_URL
    config = Config(
        signature_version="s3v4",
        # SeaweedFS and other self-hosted endpoints serve buckets by path, not by host name.
        s3={"addressing_style": "path" if endpoint else "auto"},
        # A request handler waits on storage: an unreachable endpoint must fail in seconds, not minutes.
        connect_timeout=5,
        read_timeout=60,
        retries={"max_attempts": 3, "mode": "standard"},
    )
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=settings.AWS_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        config=config,
    )


def upload_url(key: str, seconds: int) -> str:
    """A presigned URL that accepts one PUT of the object `key` for `seconds`. Making it calls no server."""
    return client(public=True).generate_presigned_url(
        "put_object", Params={"Bucket": settings.S3_BUCKET, "Key": key}, ExpiresIn=seconds
    )


def download_url(key: str, seconds: int) -> str:
    """A presigned URL that serves the object `key` to a GET for `seconds`, with the content type it was
    stored with. Like the upload URL it is signed for the endpoint the browser reaches, and making it calls
    no server."""
    return client(public=True).generate_presigned_url(
        "get_object", Params={"Bucket": settings.S3_BUCKET, "Key": key}, ExpiresIn=seconds
    )


def _missing(error: ClientError) -> bool:
    return error.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}


@dataclass(frozen=True)
class ObjectInfo:
    size: int
    etag: str


def stat(key: str) -> ObjectInfo | None:
    """The object's size in bytes and ETag, or None when there is no such object."""
    try:
        head = client().head_object(Bucket=settings.S3_BUCKET, Key=key)
    except ClientError as error:
        if _missing(error):
            return None
        raise
    return ObjectInfo(size=head["ContentLength"], etag=head.get("ETag", ""))


def put(key: str, body: bytes, content_type: str) -> None:
    client().put_object(Bucket=settings.S3_BUCKET, Key=key, Body=body, ContentType=content_type)


def get(key: str) -> bytes:
    try:
        return client().get_object(Bucket=settings.S3_BUCKET, Key=key)["Body"].read()
    except ClientError as error:
        if _missing(error):
            raise NotFound(key) from error
        raise


def download(key: str, path: Path, *, etag: str = "", max_bytes: int | None = None) -> None:
    """Stream the object into `path`.

    With `etag`, the read is conditional (`IfMatch`): an object that was replaced since raises ObjectChanged.
    With `max_bytes`, the read stops once the object is larger: ObjectTooLarge, and `path` is removed. Both
    keep a client from swapping a huge object in after `/uploaded` checked a small one.

    A stream that breaks or times out is read again from the start, up to DOWNLOAD_ATTEMPTS times, and the
    partial file is removed each time. When every attempt fails, StorageError says so in plain words: the
    message becomes Job.error, and botocore's own text names the endpoint URL.
    """
    for attempt in range(1, DOWNLOAD_ATTEMPTS + 1):
        try:
            _download_once(key, path, etag, max_bytes)
            return
        except STREAM_ERRORS as error:
            path.unlink(missing_ok=True)
            if attempt == DOWNLOAD_ATTEMPTS:
                raise StorageError("the file could not be read from storage; try again") from error


def _download_once(key: str, path: Path, etag: str, max_bytes: int | None) -> None:
    s3 = client()
    try:
        if etag:
            answer = s3.get_object(Bucket=settings.S3_BUCKET, Key=key, IfMatch=etag)
        else:
            answer = s3.get_object(Bucket=settings.S3_BUCKET, Key=key)
    except ClientError as error:
        if _missing(error):
            raise NotFound(key) from error
        if error.response.get("Error", {}).get("Code") in {"PreconditionFailed", "412"}:
            raise ObjectChanged(key) from error
        raise
    body = answer["Body"]
    try:
        if max_bytes is not None and answer.get("ContentLength", 0) > max_bytes:
            raise ObjectTooLarge(key)
        received = 0
        with path.open("wb") as out:
            for chunk in body.iter_chunks(chunk_size=1 << 20):
                received += len(chunk)
                if max_bytes is not None and received > max_bytes:
                    raise ObjectTooLarge(key)
                out.write(chunk)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    finally:
        body.close()


def list_keys(prefix: str) -> list[str]:
    pages = client().get_paginator("list_objects_v2").paginate(Bucket=settings.S3_BUCKET, Prefix=prefix)
    return [entry["Key"] for page in pages for entry in page.get("Contents", []) if "Key" in entry]


def delete(key: str) -> None:
    """Delete one object. Deleting a key that does not exist is not an error."""
    client().delete_object(Bucket=settings.S3_BUCKET, Key=key)


def delete_prefix(prefix: str) -> int:
    """Delete every object under `prefix` and return how many there were."""
    if not prefix.startswith(ROOT) or not prefix.endswith("/") or prefix == ROOT:
        raise ValueError(f"refusing to delete under {prefix!r}: only one job's prefix may be deleted")
    keys = list_keys(prefix)
    s3 = client()
    for start in range(0, len(keys), DELETE_BATCH):
        batch = keys[start : start + DELETE_BATCH]
        answer = s3.delete_objects(
            Bucket=settings.S3_BUCKET, Delete={"Objects": [{"Key": key} for key in batch], "Quiet": True}
        )
        if answer.get("Errors"):
            first = answer["Errors"][0]
            raise StorageError(f"could not delete {first.get('Key')}: {first.get('Message')}")
    return len(keys)


def job_ids() -> list[str]:
    """The job ids that have at least one object, read from the top level of `jobs/`."""
    pages = (
        client()
        .get_paginator("list_objects_v2")
        .paginate(Bucket=settings.S3_BUCKET, Prefix=ROOT, Delimiter="/")
    )
    return [
        entry["Prefix"].removeprefix(ROOT).rstrip("/")
        for page in pages
        for entry in page.get("CommonPrefixes", [])
        if "Prefix" in entry
    ]
