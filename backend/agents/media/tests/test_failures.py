"""What a failed or finished job leaves behind (media spec, requirements 10 and 11)."""

import json
from pathlib import Path

import pytest
from celery.exceptions import SoftTimeLimitExceeded

from agents.media import run as media
from agents.media.index import INDEX_KEY
from agents.media.tests.clips import make_clip
from agents.media.tests.test_run import one_label, upload
from jobs import storage
from jobs.models import Job
from jobs.tests.s3 import keys_under

pytestmark = pytest.mark.django_db


def watch_workdirs(monkeypatch) -> list[Path]:
    """Every temporary folder the stage hands to `process`."""
    seen: list[Path] = []
    process = media.process

    def spy(prefix, video_key, workdir, **kwargs):
        seen.append(workdir)
        return process(prefix, video_key, workdir, **kwargs)

    monkeypatch.setattr(media, "process", spy)
    return seen


def test_a_file_that_is_not_a_video_fails_with_a_plain_sentence_and_stores_nothing_else__media_11_1_11_2(
    ffmpeg, s3, tmp_path
):
    job = Job.objects.create()
    junk = tmp_path / "junk"
    junk.write_bytes(b"not a video at all")
    upload(job, junk)
    with pytest.raises(ValueError, match="could not be read") as caught:
        media.run(job, {})
    assert "/" not in str(caught.value) and "ffmpeg" not in str(caught.value)
    assert keys_under(storage.job_prefix(job.id)) == [storage.video_key(job.id)]


def test_a_clip_that_cannot_be_decoded_fails_with_a_plain_sentence__media_2_4_11_1(
    ffmpeg, s3, tmp_path, monkeypatch
):
    monkeypatch.setattr(media.video, "duration_seconds", lambda ffmpeg, source: 2.0)
    job = Job.objects.create()
    junk = tmp_path / "junk"
    junk.write_bytes(b"not a video at all")
    upload(job, junk)
    with pytest.raises(ValueError, match="could not be decoded") as caught:
        media.run(job, {})
    assert "/" not in str(caught.value)
    assert keys_under(storage.job_prefix(job.id)) == [storage.video_key(job.id)]


def test_the_working_folder_is_gone_after_a_failure_and_after_a_success__media_10_2(
    ffmpeg, s3, tmp_path, monkeypatch
):
    monkeypatch.setattr(media, "ocr_engine", lambda: one_label)
    folders = watch_workdirs(monkeypatch)
    failed, passed = Job.objects.create(), Job.objects.create()
    junk = tmp_path / "junk"
    junk.write_bytes(b"not a video at all")
    upload(failed, junk)
    upload(passed, make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=2))
    with pytest.raises(ValueError):
        media.run(failed, {})
    media.run(passed, {})
    assert len(folders) == 2
    assert not any(folder.exists() for folder in folders)


def test_the_raw_video_is_stored_nowhere_but_its_own_key__media_10_1_10_3(ffmpeg, s3, tmp_path, monkeypatch):
    monkeypatch.setattr(media, "ocr_engine", lambda: one_label)
    clip = make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=3)
    job = Job.objects.create()
    upload(job, clip)
    media.run(job, {})
    prefix = storage.job_prefix(job.id)
    index = json.loads(storage.get(prefix + INDEX_KEY))
    expected = {
        storage.video_key(job.id),
        prefix + INDEX_KEY,
        *(prefix + item["key"] for item in (*index["frames"], *index["crops"])),
    }
    assert set(keys_under(prefix)) == expected
    raw = clip.read_bytes()
    assert [key for key in expected if storage.get(key) == raw] == [storage.video_key(job.id)]


def test_a_video_replaced_after_the_upload_check_is_refused_before_decoding__media_1_4(
    s3, tmp_path, monkeypatch
):
    def refuse(*args, **kwargs):
        raise AssertionError("a replaced video is refused before ffmpeg runs")

    monkeypatch.setattr(media.video, "duration_seconds", refuse)
    job = Job.objects.create(upload_etag='"not-the-etag-of-this-object"')
    storage.put(storage.video_key(job.id), b"another video", "video/mp4")
    with pytest.raises(media.MediaError, match="changed after it was uploaded"):
        media.run(job, {})
    assert keys_under(storage.job_prefix(job.id)) == [storage.video_key(job.id)]


def test_a_failure_with_a_path_in_it_reaches_the_client_as_a_plain_sentence__media_11_1(
    ffmpeg, s3, tmp_path, monkeypatch
):
    def full_disk(prefix, video_key, workdir, **kwargs):
        raise OSError(28, "No space left on device", str(workdir / "video"))

    monkeypatch.setattr(media, "process", full_disk)
    job = Job.objects.create()
    with pytest.raises(ValueError) as caught:
        media.run(job, {})
    message = str(caught.value)
    assert message == media.UNEXPECTED_FAILURE
    assert "/" not in message and "media-" not in message and "No space" not in message
    assert isinstance(caught.value.__cause__, OSError)  # the log keeps the real cause


def test_a_sentence_for_the_client_and_the_time_limit_pass_through_unchanged__media_11_1(
    ffmpeg, s3, monkeypatch
):
    def refuse(prefix, video_key, workdir, **kwargs):
        raise media.MediaError("No video was uploaded for this job.")

    monkeypatch.setattr(media, "process", refuse)
    with pytest.raises(media.MediaError, match="No video was uploaded for this job."):
        media.run(Job.objects.create(), {})

    def slow(prefix, video_key, workdir, **kwargs):
        raise SoftTimeLimitExceeded()

    monkeypatch.setattr(media, "process", slow)
    with pytest.raises(SoftTimeLimitExceeded):
        media.run(Job.objects.create(), {})


def test_an_unreadable_frame_is_named_without_its_file__media_11_1(tmp_path):
    frame = tmp_path / "f_001.jpg"
    frame.write_bytes(b"not a jpeg")
    with pytest.raises(media.video.VideoError) as caught:
        media.video.read(frame)
    assert "f_001" not in str(caught.value) and "/" not in str(caught.value)
