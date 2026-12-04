"""List every atlas frame with its source, time and hand-set stage.

    python frames.py <work dir>

Reads `frames/<source>/*.jpg` and `scripts/stages.json`; writes `frames.json`, one row per frame:
{src, i, t, stage, file}. Sources: real (the CC BY clip, 1 frame a second), film (our film v1 as cut, 2 frames a
second) and top (the same scene rendered from above by render_top.py; `frames/top/frames.txt` gives the film
frame of each picture). The film and top take their stage from the film's step list, so both share one timeline.
Only the teardown of the top view is kept: from above, the clock is built at the edge of the picture and then hung
on a wall out of it, so those frames show little more than the empty base.
"""

import json
import sys
from pathlib import Path

from score import TEARDOWN

SOURCES = ("real", "film", "top")


def film_stage(steps: list, frame: int) -> str:
    return next((s for a, b, s in steps if a <= frame <= b), steps[-1][2])


def frame_list(work: Path, stages: dict) -> list[dict]:
    rows = []
    film = stages["film"]
    for src in SOURCES:
        folder = work / "frames" / src
        if not folder.is_dir():
            continue
        scene = [int(x) for x in (folder / "frames.txt").read_text().split()] if src == "top" else []
        for f in sorted(folder.glob("*.jpg")):
            i = int(f.stem)
            if src == "real":
                t = i / stages["real"]["fps"]
                stage = next((s for a, b, s in stages["real"]["spans"] if a <= t <= b), "other")
            else:
                frame = scene[i] if src == "top" else round(i / film["fps"] * film["source_fps"]) + 1
                t = (frame - 1) / film["source_fps"] if src == "top" else i / film["fps"]
                stage = film_stage(film["steps"], frame)
                if src == "top" and stage not in TEARDOWN:
                    continue
            rows.append({"src": src, "i": i, "t": round(t, 2), "stage": stage, "file": f"frames/{src}/{f.name}"})
    return rows


def main() -> None:
    work = Path(sys.argv[1])
    stages = json.loads((work / "scripts" / "stages.json").read_text())
    rows = frame_list(work, stages)
    (work / "frames.json").write_text(json.dumps(rows))
    for src in SOURCES:
        print(src, sum(r["src"] == src for r in rows))


if __name__ == "__main__":
    main()
