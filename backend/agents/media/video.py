"""ffmpeg and OpenCV, kept behind small functions so tests can run them on a tiny synthetic clip.

The ffmpeg binary is an argument: the stage passes settings.FFMPEG_BIN. ffprobe is not used, because the
imageio-ffmpeg binary that tests use comes without it.
"""

import hashlib
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

# Requirement 2: 4 frames a second, at most 1920 px wide. ffmpeg's automatic rotation stays on, so a phone
# video filmed sideways comes out upright.
FRAMES_PER_SECOND = 4
FFMPEG_FILTER = f"fps={FRAMES_PER_SECOND},scale='min(1920,iw)':-2"
OVERVIEW_LONG_EDGE = 1280
CROP_LONG_EDGE = 2576
MAX_IMAGE_BYTES = 5_000_000
JPEG_QUALITY = 90
TIMEOUT_SECONDS = 300
_DURATION = re.compile(r"Duration: (\d+):(\d\d):(\d\d(?:\.\d+)?)")

type Image = np.ndarray


class VideoError(ValueError):
    """The video cannot be used; the message is shown to the user."""


class TooLong(VideoError):
    """The decoded frames run past the limit the container's header claimed to respect."""


def _ffmpeg(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run ffmpeg. A timeout becomes a sentence for the client: the exception's own text names the command
    and the worker's temporary folder."""
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False)
    except subprocess.TimeoutExpired as error:
        raise VideoError("The video took too long to process. Record a shorter clip.") from error


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def duration_seconds(ffmpeg: str, video: Path) -> float:
    """The container's duration, read from `ffmpeg -i`, which prints it and exits without an output file."""
    probe = _ffmpeg([ffmpeg, "-hide_banner", "-nostdin", "-i", str(video)])
    found = _DURATION.search(probe.stderr)
    if found is None:
        raise VideoError("The video could not be read. Record it again with the phone's camera app.")
    hours, minutes, seconds = found.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def ordered_frames(out_dir: Path) -> list[Path]:
    """The decoded frames by their number: f_999 comes before f_1000, which a name sort gets wrong."""
    return sorted(out_dir.glob("f_*.jpg"), key=lambda path: int(path.stem.removeprefix("f_")))


def decode(ffmpeg: str, video: Path, out_dir: Path, *, max_seconds: float | None = None) -> list[Path]:
    """Decode at 4 frames a second into out_dir/f_001.jpg, f_002.jpg, ...; return them in order.

    The container's header duration is only a claim. With `max_seconds`, ffmpeg reads one second more than
    that and no further, and the video is refused when more frames come out than `max_seconds` allows at
    4 frames a second, plus one: a header that says 10 seconds over 10 minutes of video cannot use the
    worker's time or disk.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    command = [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error"]
    if max_seconds is not None:
        command += ["-t", f"{max_seconds + 1:g}"]  # an input option: it limits what is read
    command += ["-i", str(video), "-vf", FFMPEG_FILTER, "-q:v", "2", str(out_dir / "f_%03d.jpg")]
    result = _ffmpeg(command)
    frames = ordered_frames(out_dir)
    if result.returncode != 0 or not frames:
        raise VideoError("The video could not be decoded. Record it again with the phone's camera app.")
    if max_seconds is not None and len(frames) > FRAMES_PER_SECOND * max_seconds + 1:
        raise TooLong(f"The video is longer than the {max_seconds:g}-second limit. Record a shorter clip.")
    return frames


def read(path: Path) -> Image:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise VideoError("A frame of the video could not be read. Record it again with the phone's camera.")
    return image


def _grey(image: Image) -> Image:
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def sharpness(image: Image) -> float:
    """Variance of the Laplacian of the grey frame: higher is sharper (requirement 3)."""
    return float(cv2.Laplacian(_grey(image), cv2.CV_64F).var())


def dhash(image: Image) -> int:
    """64-bit difference hash: each bit says whether a pixel of a 9x8 grey thumbnail is brighter than the
    pixel to its right."""
    small = cv2.resize(_grey(image), (9, 8), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int(sum(1 << i for i, bit in enumerate(bits) if bit))


def rotate(image: Image, degrees: int) -> Image:
    """The image turned clockwise by 0, 90, 180 or 270 degrees."""
    turns = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
    return image if degrees == 0 else cv2.rotate(image, turns[degrees])


def fit_long_edge(image: Image, limit: int) -> Image:
    """Scale down so the long edge is at most `limit`; a smaller image is left as it is."""
    height, width = image.shape[:2]
    scale = limit / max(height, width)
    if scale >= 1:
        return image
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


def enlarge(image: Image, factor: int) -> Image:
    """The image at `factor` times its width and height, with cubic interpolation (label-aware-frames 3.1)."""
    return cv2.resize(image, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)


def jpeg(image: Image) -> bytes:
    """JPEG bytes under MAX_IMAGE_BYTES, at quality 90 when that fits (requirement 6)."""
    for quality in range(JPEG_QUALITY, 10, -10):
        ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and len(encoded) < MAX_IMAGE_BYTES:
            return encoded.tobytes()
    raise VideoError("an image stays over 5 MB even at low JPEG quality")
