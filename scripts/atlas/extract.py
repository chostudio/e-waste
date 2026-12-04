# /// script
# requires-python = ">=3.11"
# dependencies = ["imageio-ffmpeg==0.6.0", "pillow==11.3.0"]
# ///
"""Cut the two atlas sources into still frames.

    uv run scripts/atlas/extract.py <work dir>
    uv run scripts/atlas/extract.py <work dir> top <render_top.py out dir>

<work dir> holds `real.mp4` (the CC BY teardown clip RSPVUHy0hKQ) and `film.mp4` (our film v1). Writes
`frames/real/0000.jpg ...` at 1 frame a second and `frames/film/0000.jpg ...` at 2 frames a second, each 448 px
wide, plus one contact sheet per minute of the real clip in `sheets/` for labelling the stages by hand. The
second form copies the top-view renders into `frames/top/` at the same width.
"""

import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

RATES = {"real": 1, "film": 2}  # frames a second


def cut(ffmpeg: str, video: Path, out: Path, fps: int) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.jpg"):
        old.unlink()
    subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-i",
            str(video),
            "-vf",
            f"fps={fps},scale=448:-2",
            "-q:v",
            "3",
            "-start_number",
            "0",
            str(out / "%04d.jpg"),
        ],
        check=True,
    )
    return len(list(out.glob("*.jpg")))


def sheets(frames: Path, out: Path, per: int = 60, cols: int = 10) -> None:
    """One sheet per `per` frames, each tile captioned with its second."""
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(frames.glob("*.jpg"))
    tw, th = 224, 126
    for start in range(0, len(files), per):
        chunk = files[start : start + per]
        rows = (len(chunk) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw, rows * th), "black")
        draw = ImageDraw.Draw(sheet)
        for i, f in enumerate(chunk):
            x, y = (i % cols) * tw, (i // cols) * th
            sheet.paste(Image.open(f).resize((tw, th)), (x, y))
            draw.rectangle((x, y, x + 44, y + 16), fill="black")
            draw.text((x + 3, y + 2), str(start + i), fill="yellow")
        sheet.save(out / f"real-{start:04d}.jpg", quality=80)


def top(renders: Path, out: Path) -> int:
    """Bring render_top.py's pictures in as the third source, scaled like the others; keep its frame list."""
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.jpg"):
        old.unlink()
    for f in sorted(renders.glob("*.png")):
        im = Image.open(f).convert("RGB")
        im.resize((448, round(448 * im.height / im.width / 2) * 2)).save(out / f"{f.stem}.jpg", quality=90)
    (out / "frames.txt").write_text((renders / "frames.txt").read_text())
    return len(list(out.glob("*.jpg")))


def main() -> None:
    work = Path(sys.argv[1])
    if len(sys.argv) > 3 and sys.argv[2] == "top":
        print("top:", top(Path(sys.argv[3]), work / "frames" / "top"), "frames")
        return
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    for name, fps in RATES.items():
        n = cut(ffmpeg, work / f"{name}.mp4", work / "frames" / name, fps)
        print(f"{name}: {n} frames at {fps} fps")
    sheets(work / "frames" / "real", work / "sheets")


if __name__ == "__main__":
    main()
