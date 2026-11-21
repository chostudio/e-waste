"""The capped, conditional download the media stage uses (orchestrator spec input 7, media spec input 1)."""

import pytest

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
