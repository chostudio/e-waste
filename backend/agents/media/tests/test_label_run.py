"""The stage reads candidates once, scores them, and reads the best label region a second time
(label-aware-frames spec, requirements 1.4, 3 and 4)."""

import json

import numpy as np
import pytest

from agents.media import run as media
from agents.media.index import INDEX_KEY, MAX_IMAGES, TextBox
from agents.media.labels import CANDIDATES_ENV
from agents.media.tests.clips import make_clip
from agents.media.tests.test_run import upload
from jobs import storage
from jobs.models import Job

pytestmark = pytest.mark.django_db
LABEL = TextBox((10, 10, 60, 20), "WD40EZRZ", 0.9)
EXTRA = TextBox((20, 20, 80, 30), "SERIAL9876", 0.9)


class CountingEngine:
    """A fake OCR engine: every frame shows LABEL; an enlarged crop (under 400 px wide) also shows EXTRA."""

    def __init__(self) -> None:
        self.calls = 0
        self.enlarged = 0

    def __call__(self, image: np.ndarray) -> list[TextBox]:
        self.calls += 1
        if image.shape[1] < 400:
            self.enlarged += 1
            return [LABEL, EXTRA]
        return [LABEL]


def run_stage(ffmpeg, s3, tmp_path, monkeypatch, engine: CountingEngine, *, seconds: float = 4) -> dict:
    monkeypatch.setattr(media, "ocr_engine", lambda: engine)
    job = Job.objects.create()
    upload(job, make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=seconds, size="1600x900", rate=8))
    media.run(job, {})
    return json.loads(storage.get(storage.job_prefix(job.id) + INDEX_KEY))


def test_each_frame_is_read_once_at_four_rotations_and_the_best_region_once_more__label_1_4_3_4(
    ffmpeg, s3, tmp_path, monkeypatch
):
    monkeypatch.delenv(CANDIDATES_ENV, raising=False)
    engine = CountingEngine()
    index = run_stage(ffmpeg, s3, tmp_path, monkeypatch, engine)
    # 16 decoded frames, all of them candidates (24 > 16): 16 reads of 4 rotations, then the second read.
    assert index["decoded_frames"] == 16
    assert engine.calls == 16 * 4 + 4
    assert engine.enlarged == 4


def test_the_second_read_adds_a_box_in_frame_coordinates_that_a_crop_can_cover__label_3_1_3_2_3_3(
    ffmpeg, s3, tmp_path, monkeypatch
):
    index = run_stage(ffmpeg, s3, tmp_path, monkeypatch, CountingEngine())
    added = [row for row in index["ocr"] if row["text"] == EXTRA.text]
    assert len(added) == 1, "once per job"
    x, y, w, h = added[0]["box"]
    assert 0 <= x and 0 <= y and x + w <= 1600 and y + h <= 900
    # The crop is cut after the merge, so some crop of that frame covers the added box.
    assert any(
        cx <= x and cy <= y and x + w <= cx + cw and y + h <= cy + ch
        for cx, cy, cw, ch in (crop["box"] for crop in index["crops"] if crop["frame"] == added[0]["frame"])
    )


def test_ocr_rows_come_from_kept_frames_only_and_the_image_budget_holds__label_4_1_4_2(
    ffmpeg, s3, tmp_path, monkeypatch
):
    index = run_stage(ffmpeg, s3, tmp_path, monkeypatch, CountingEngine())
    kept = {frame["index"] for frame in index["frames"]}
    assert {row["frame"] for row in index["ocr"]} <= kept
    assert len(kept) <= 8
    assert len(kept) + len(index["crops"]) <= MAX_IMAGES


def test_with_the_pass_off_only_kept_frames_are_read_as_before__label_1_3(ffmpeg, s3, tmp_path, monkeypatch):
    monkeypatch.setenv(CANDIDATES_ENV, "0")
    engine = CountingEngine()
    index = run_stage(ffmpeg, s3, tmp_path, monkeypatch, engine)
    assert engine.calls == len(index["frames"]) * 4 + 4


def test_fewer_candidates_are_read_when_the_limit_is_lower__label_1_1_1_3(ffmpeg, s3, tmp_path, monkeypatch):
    monkeypatch.setenv(CANDIDATES_ENV, "3")
    engine = CountingEngine()
    index = run_stage(ffmpeg, s3, tmp_path, monkeypatch, engine)
    kept = len(index["frames"])
    # 3 candidates, plus each kept frame that was not one of them (at most 8), plus the second read.
    assert 4 * kept + 4 <= engine.calls <= 4 * (3 + kept) + 4


def test_the_same_video_gives_the_same_index_with_the_pass_on__label_2_7(ffmpeg, s3, tmp_path, monkeypatch):
    first = run_stage(ffmpeg, s3, tmp_path, monkeypatch, CountingEngine())
    second = run_stage(ffmpeg, s3, tmp_path, monkeypatch, CountingEngine())
    assert first == second
