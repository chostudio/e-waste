"""The media stage end to end, on a synthetic clip in a mocked bucket (media spec input)."""

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from agents.media import run as media
from agents.media.index import INDEX_KEY, MAX_IMAGES, TextBox
from agents.media.tests.clips import make_clip
from jobs import storage
from jobs.models import Job
from jobs.tests.s3 import keys_under

pytestmark = pytest.mark.django_db
LABEL = TextBox((10, 10, 60, 20), "WD40", 0.9)


def one_label(image: np.ndarray) -> list[TextBox]:
    """A fake OCR engine that reads one short label near the top-left corner, whichever way it is held."""
    return [LABEL]


def upload(job: Job, clip: Path) -> None:
    storage.put(storage.video_key(job.id), clip.read_bytes(), "video/mp4")


def stored_image(key: str) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(storage.get(key), np.uint8), cv2.IMREAD_COLOR)
    assert image is not None, key
    return image


def test_a_video_becomes_overview_frames_label_crops_and_an_index__media_3_5_6_10(
    ffmpeg, s3, tmp_path, monkeypatch
):
    monkeypatch.setattr(media, "ocr_engine", lambda: one_label)
    clip = make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=4, size="1600x900", rate=8)
    job = Job.objects.create()
    upload(job, clip)

    assert media.run(job, {}) == {}

    prefix = storage.job_prefix(job.id)
    index = json.loads(storage.get(prefix + INDEX_KEY))
    assert index["video_sha256"] == hashlib.sha256(clip.read_bytes()).hexdigest()
    assert index["ffmpeg_filter"] == "fps=4,scale='min(1920,iw)':-2"
    assert index["decoded_frames"] == 16
    assert 1 <= len(index["frames"]) <= 8
    assert len(index["frames"]) + len(index["crops"]) <= MAX_IMAGES
    # Overview frames at 1280 px on the long edge.
    for frame in index["frames"]:
        assert stored_image(prefix + frame["key"]).shape[:2] == (720, 1280)
    # Each kept frame shows one label; at most 4 become crops, each with a turned copy (it has little text),
    # at decoded resolution.
    pairs = [index["crops"][i : i + 2] for i in range(0, len(index["crops"]), 2)]
    assert len(pairs) == min(4, len(index["frames"]))
    for first, second in pairs:
        assert (first["rotated_180"], second["rotated_180"], first["box"]) == (False, True, second["box"])
    upright, turned = (stored_image(prefix + crop["key"]) for crop in pairs[0])
    x, y, w, h = pairs[0][0]["box"]
    assert upright.shape[:2] == turned.shape[:2] == (h, w)
    assert np.abs(cv2.rotate(upright, cv2.ROTATE_180).astype(int) - turned.astype(int)).mean() < 8
    assert {row["frame"] for row in index["ocr"]} == {frame["index"] for frame in index["frames"]}
    # Every image is under 5 MB, and nothing else was written: no copy of the video (requirement 10).
    written = {prefix + item["key"] for item in index["frames"] + index["crops"]}
    assert set(keys_under(prefix)) == written | {prefix + INDEX_KEY, storage.video_key(job.id)}
    assert all(len(storage.get(key)) < 5_000_000 for key in written)


def test_the_same_video_gives_the_same_index__media_7(ffmpeg, s3, tmp_path, monkeypatch):
    monkeypatch.setattr(media, "ocr_engine", lambda: one_label)
    clip = make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=2)
    indexes = []
    for _ in range(2):
        job = Job.objects.create()
        upload(job, clip)
        media.run(job, {})
        indexes.append(storage.get(storage.job_prefix(job.id) + INDEX_KEY))
    assert indexes[0] == indexes[1]


def test_a_video_well_over_30_seconds_stops_the_stage_with_a_reason__media_1(ffmpeg, s3, tmp_path):
    job = Job.objects.create()
    upload(job, make_clip(ffmpeg, tmp_path / "long.mp4", seconds=32, size="64x48", rate=1))
    with pytest.raises(media.MediaError, match=r"32\.0 seconds long; the limit is 30 seconds"):
        media.run(job, {})
    assert keys_under(storage.job_prefix(job.id)) == [storage.video_key(job.id)]


def test_a_30_second_clip_that_measures_a_hair_over_passes__media_1(ffmpeg, s3, tmp_path, monkeypatch):
    monkeypatch.setattr(media, "ocr_engine", lambda: one_label)
    monkeypatch.setattr(media.video, "duration_seconds", lambda ffmpeg, source: 30.03)
    job = Job.objects.create()
    upload(job, make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=2))
    media.run(job, {})
    assert storage.job_prefix(job.id) + INDEX_KEY in keys_under(storage.job_prefix(job.id))


def test_a_clip_31_and_a_half_seconds_long_is_refused_with_one_decimal__media_1(
    ffmpeg, s3, tmp_path, monkeypatch
):
    monkeypatch.setattr(media.video, "duration_seconds", lambda ffmpeg, source: 31.5)
    job = Job.objects.create()
    upload(job, make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=2))
    with pytest.raises(media.MediaError, match=r"31\.5 seconds long; the limit is 30 seconds"):
        media.run(job, {})


def test_a_job_without_a_video_stops_the_stage_with_a_reason__orchestrator_2(s3):
    with pytest.raises(media.MediaError, match="No video was uploaded"):
        media.run(Job.objects.create(), {})


def no_processing(monkeypatch) -> None:
    def refuse(*args, **kwargs):
        raise AssertionError("a replay job runs neither ffmpeg nor OCR")

    for name in ("duration_seconds", "decode"):
        monkeypatch.setattr(media.video, name, refuse)
    monkeypatch.setattr(media, "ocr_engine", refuse)


def test_a_demo_job_without_recorded_media_stores_nothing__media_9(s3, tmp_path, monkeypatch):
    no_processing(monkeypatch)
    monkeypatch.setattr(media, "recorded_dir", lambda: tmp_path / "not_filmed_yet")
    job = Job.objects.create(replay=True)
    assert media.run(job, {}) == {}
    assert keys_under(storage.job_prefix(job.id)) == []


def test_a_demo_job_stores_the_recorded_index_and_images_unchanged__media_9(s3, tmp_path, monkeypatch):
    no_processing(monkeypatch)
    recorded = tmp_path / "media"
    recorded.mkdir()
    (recorded / "media_index.json").write_text('{"frames": []}')
    (recorded / "frame_000.jpg").write_bytes(b"\xff\xd8 recorded frame")
    monkeypatch.setattr(media, "recorded_dir", lambda: recorded)
    job = Job.objects.create(replay=True)
    media.run(job, {})
    prefix = storage.job_prefix(job.id)
    assert keys_under(prefix) == [prefix + "media/frame_000.jpg", prefix + INDEX_KEY]
    assert storage.get(prefix + INDEX_KEY) == b'{"frames": []}'
    assert storage.get(prefix + "media/frame_000.jpg") == b"\xff\xd8 recorded frame"


def test_text_in_the_video_reaches_the_ocr_table_and_a_label_crop__media_4_5(ffmpeg, s3, tmp_path):
    pytest.importorskip("rapidocr")
    # Two decoded frames: OCR reads each at four rotations, and that is the slow part.
    clip = make_clip(ffmpeg, tmp_path / "label.mp4", seconds=0.5, size="640x360", rate=4, text="WD40EZRZ")
    job = Job.objects.create()
    upload(job, clip)
    media.run(job, {})
    index = json.loads(storage.get(storage.job_prefix(job.id) + INDEX_KEY))
    read = [row for row in index["ocr"] if "WD40EZRZ" in row["text"]]
    assert read, index["ocr"]
    # The label is drawn at (16, 16): some crop holds the box OCR found for it.
    x, y, w, h = read[0]["box"]
    assert any(
        cx <= x and cy <= y and x + w <= cx + cw and y + h <= cy + ch
        for cx, cy, cw, ch in (crop["box"] for crop in index["crops"] if crop["frame"] == read[0]["frame"])
    )


def test_a_header_that_understates_the_length_does_not_get_the_video_through__media_1(
    ffmpeg, s3, tmp_path, monkeypatch
):
    """The container says 5 seconds; the video runs 45. The decode is capped and the job is refused."""
    monkeypatch.setattr(media.video, "duration_seconds", lambda ffmpeg, source: 5.0)
    job = Job.objects.create()
    upload(job, make_clip(ffmpeg, tmp_path / "long.mp4", seconds=45, size="64x48", rate=1))
    with pytest.raises(media.video.VideoError, match="longer than the 31-second limit"):
        media.run(job, {})


def test_the_raw_video_is_gone_from_the_worker_before_ocr_starts__media_10(ffmpeg, s3, tmp_path, monkeypatch):
    """A worker killed during OCR must not leave the raw video in its temp folder."""
    seen: list[bool] = []
    workdir = tmp_path / "work"
    workdir.mkdir()

    def engine_check():
        seen.append((workdir / "video").exists())
        return one_label

    monkeypatch.setattr(media, "ocr_engine", engine_check)
    job = Job.objects.create()
    clip = make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=2)
    upload(job, clip)
    index = media.process(storage.job_prefix(job.id), storage.video_key(job.id), workdir)
    assert seen == [False]
    assert index["video_sha256"] == hashlib.sha256(clip.read_bytes()).hexdigest()


def test_a_video_over_the_size_limit_is_refused_by_the_stage_itself__orchestrator_7(s3, settings):
    settings.UPLOAD_MAX_BYTES = 1_000_000
    job = Job.objects.create()
    storage.put(storage.video_key(job.id), b"x" * 2_000_000, "video/mp4")
    with pytest.raises(media.MediaError, match="over the 1 MB limit"):
        media.run(job, {})
