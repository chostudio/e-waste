"""The decode path on short synthetic clips (media spec input, 1 and 2). Skipped without ffmpeg."""

import pytest

from agents.media import video
from agents.media.tests.clips import make_clip


def test_a_clip_decodes_at_four_frames_a_second__media_2(ffmpeg, tmp_path):
    clip = make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=3, rate=10)
    frames = video.decode(ffmpeg, clip, tmp_path / "frames")
    assert len(frames) == 12
    assert [path.name for path in frames[:2]] == ["f_001.jpg", "f_002.jpg"]


def test_a_wide_clip_is_decoded_at_most_1920_pixels_wide__media_2(ffmpeg, tmp_path):
    clip = make_clip(ffmpeg, tmp_path / "wide.mp4", seconds=0.5, size="2560x1440", rate=4)
    first = video.read(video.decode(ffmpeg, clip, tmp_path / "frames")[0])
    assert first.shape[:2] == (1080, 1920)


def test_a_clip_filmed_sideways_comes_out_upright__media_2(ffmpeg, tmp_path):
    """A phone held sideways writes a display rotation; ffmpeg's automatic rotation applies it."""
    clip = make_clip(ffmpeg, tmp_path / "sideways.mp4", seconds=1, size="320x240", rate=4, rotation=90)
    first = video.read(video.decode(ffmpeg, clip, tmp_path / "frames")[0])
    assert first.shape[:2] == (320, 240)


@pytest.mark.parametrize("seconds", [3, 31])
def test_the_length_is_read_from_the_container__media_1(ffmpeg, tmp_path, seconds):
    clip = make_clip(ffmpeg, tmp_path / "clip.mp4", seconds=seconds, size="64x48", rate=1)
    assert video.duration_seconds(ffmpeg, clip) == pytest.approx(seconds, abs=0.1)


def test_a_file_that_is_not_a_video_is_refused_with_a_reason__media_1(ffmpeg, tmp_path):
    junk = tmp_path / "junk"
    junk.write_bytes(b"not a video at all")
    with pytest.raises(video.VideoError, match="could not be read"):
        video.duration_seconds(ffmpeg, junk)


def test_frames_are_ordered_by_number_not_by_name__media_2(tmp_path):
    for number in (2, 999, 1000, 10, 1):
        (tmp_path / f"f_{number:03d}.jpg").touch()
    assert [path.name for path in video.ordered_frames(tmp_path)] == [
        "f_001.jpg",
        "f_002.jpg",
        "f_010.jpg",
        "f_999.jpg",
        "f_1000.jpg",
    ]


def test_a_clip_that_runs_past_the_limit_is_refused_and_only_the_limit_is_decoded__media_1(ffmpeg, tmp_path):
    clip = make_clip(ffmpeg, tmp_path / "long.mp4", seconds=45, size="64x48", rate=1)
    with pytest.raises(video.VideoError, match="longer than the 30-second limit"):
        video.decode(ffmpeg, clip, tmp_path / "frames", max_seconds=30)
    # ffmpeg stopped reading at 31 seconds: 124 frames, not 180.
    assert len(list((tmp_path / "frames").glob("f_*.jpg"))) <= 124


def test_a_clip_of_exactly_the_limit_is_decoded__media_1(ffmpeg, tmp_path):
    clip = make_clip(ffmpeg, tmp_path / "ok.mp4", seconds=30, size="64x48", rate=1)
    assert 119 <= len(video.decode(ffmpeg, clip, tmp_path / "frames", max_seconds=30)) <= 121
