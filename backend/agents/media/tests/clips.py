"""Synthetic test clips made with ffmpeg's testsrc and drawtext (media spec input, "Tests").

No real footage is committed. The ffmpeg binary comes from imageio-ffmpeg (a dev dependency), else PATH.
"""

import shutil
import subprocess
from pathlib import Path


def ffmpeg_exe() -> str | None:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        return shutil.which("ffmpeg")


def _ffmpeg(ffmpeg: str, *args: str) -> None:
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args], check=True, timeout=120)


def make_clip(
    ffmpeg: str,
    path: Path,
    *,
    seconds: float = 3,
    size: str = "320x240",
    rate: int = 10,
    text: str | None = None,
    rotation: int | None = None,
) -> Path:
    """An H.264 MP4 of testsrc; `text` draws a dark label on a white box; `rotation` adds the display
    rotation a phone writes when it is held sideways (counter-clockwise degrees)."""
    source = f"testsrc=size={size}:rate={rate}:duration={seconds}"
    if text:
        source += f",drawtext=text='{text}':fontsize=40:fontcolor=black:box=1:boxcolor=white:x=16:y=16"
    plain = path.with_name(f"plain_{path.name}") if rotation is not None else path
    _ffmpeg(ffmpeg, "-f", "lavfi", "-i", source, "-pix_fmt", "yuv420p", str(plain))
    if rotation is not None:
        _ffmpeg(ffmpeg, "-display_rotation:v:0", str(rotation), "-i", str(plain), "-c", "copy", str(path))
    return path
