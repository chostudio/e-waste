"""The capped, conditional download the media stage uses (orchestrator spec input 7, media spec input 1)."""

import pytest
from botocore.exceptions import ReadTimeoutError, ResponseStreamingError

from jobs import storage


def test_a_download_with_the_checked_etag_gets_the_object(tmp_path):
    storage.put("jobs/x/video", b"clip", "video/mp4")
    info = storage.stat("jobs/x/video")
    assert info is not None and info.size == 4
    storage.download("jobs/x/video", tmp_path / "out", etag=info.etag, max_bytes=10)
    assert (tmp_path / "out").read_bytes() == b"clip"


def test_a_download_refuses_an_object_that_replaced_the_checked_one(tmp_path):
    storage.put("jobs/x/video", b"clip", "video/mp4")
    checked = storage.stat("jobs/x/video")
    assert checked is not None
    storage.put("jobs/x/video", b"another clip", "video/mp4")
    with pytest.raises(storage.ObjectChanged):
        storage.download("jobs/x/video", tmp_path / "out", etag=checked.etag)
    assert not (tmp_path / "out").exists()


def test_a_download_over_the_cap_is_refused_before_it_is_written(tmp_path):
    storage.put("jobs/x/video", b"x" * 3_000_000, "video/mp4")
    with pytest.raises(storage.ObjectTooLarge):
        storage.download("jobs/x/video", tmp_path / "out", max_bytes=1_000_000)
    assert not (tmp_path / "out").exists()


def test_a_stream_that_outgrows_the_cap_is_aborted_and_removed(tmp_path, monkeypatch):
    """The store's answer may carry no length, or a wrong one: the bytes themselves are counted."""
    storage.put("jobs/x/video", b"x" * 3_000_000, "video/mp4")
    real = storage.client

    class Unsized:
        def __init__(self) -> None:
            self.inner = real()

        def get_object(self, **params):
            answer = self.inner.get_object(**params)
            answer.pop("ContentLength")
            return answer

    monkeypatch.setattr(storage, "client", Unsized)
    with pytest.raises(storage.ObjectTooLarge):
        storage.download("jobs/x/video", tmp_path / "out", max_bytes=1_000_000)
    assert not (tmp_path / "out").exists()


class Flaky:
    """A client whose first `failures` downloads break mid-stream, with an error that names the endpoint."""

    def __init__(self, failures: int, error: Exception) -> None:
        self.inner = storage.client()
        self.failures, self.error, self.calls = failures, error, 0

    def get_object(self, **params):
        self.calls += 1
        answer = self.inner.get_object(**params)
        if self.calls > self.failures:
            return answer
        real, error = answer["Body"], self.error

        class Broken:
            def iter_chunks(self, chunk_size):
                yield next(iter(real.iter_chunks(chunk_size=10)))
                raise error

            def close(self):
                real.close()

        answer["Body"] = Broken()  # pyright: ignore[reportGeneralTypeIssues]
        return answer


ENDPOINT = "https://s3.internal.example:9000/bucket/jobs/x/video"


@pytest.mark.parametrize(
    "error",
    [
        ResponseStreamingError(error=f"Connection broken at {ENDPOINT}"),
        ReadTimeoutError(endpoint_url=ENDPOINT),
    ],
)
def test_a_stream_that_breaks_is_retried_and_the_file_is_whole(tmp_path, monkeypatch, error):
    storage.put("jobs/x/video", b"x" * 3_000_000, "video/mp4")
    etag = storage.stat("jobs/x/video").etag  # type: ignore[union-attr]
    flaky = Flaky(2, error)
    monkeypatch.setattr(storage, "client", lambda: flaky)
    storage.download("jobs/x/video", tmp_path / "out", etag=etag, max_bytes=5_000_000)
    assert (tmp_path / "out").read_bytes() == b"x" * 3_000_000
    assert flaky.calls == 3


def test_a_download_that_keeps_breaking_fails_in_plain_words_and_leaves_no_file(tmp_path, monkeypatch):
    """The message becomes Job.error: it must not carry botocore's text or the endpoint URL."""
    storage.put("jobs/x/video", b"x" * 3_000_000, "video/mp4")
    flaky = Flaky(99, ResponseStreamingError(error=f"Connection broken at {ENDPOINT}"))
    monkeypatch.setattr(storage, "client", lambda: flaky)
    with pytest.raises(storage.StorageError) as raised:
        storage.download("jobs/x/video", tmp_path / "out")
    assert "s3.internal" not in str(raised.value) and "http" not in str(raised.value)
    assert flaky.calls == 3
    assert not (tmp_path / "out").exists()
