"""Cut every atlas frame down to the drive, so the comparison looks at the drive and not at the bench around it.

    python crop.py <work dir> [--detect]

The real clip films the drive on a teal mat between gloved hands; our scene lies on a grey bench. Whole frames
are told apart by that background before anything else. An open-vocabulary detector (OWL-ViT, base, patch 32)
finds the drive in each frame from a text query: the best box of at least MIN_AREA of the frame centred near its
middle, where both clips keep the drive (the lid and the loose parts lie to the sides). A frame where no such box
scores THRESHOLD (hands over the drive, titles, black frames) takes the median box of its own source instead: both
cameras stand still, so the drive sits about there. The box, widened by a margin, is cut out and set in the middle
of a square of plain grey, the same for every source, so the background no longer counts. Our film's frames lose
their caption band first.

Writes `crops.json` ({file: {box: [x0, y0, x1, y1] in source pixels, score, by: "detector" | "median"}}) and
`crops/<src>/<i>.jpg`. The detector runs only with --detect or when `crops.json` is missing; otherwise the crops
are cut again from the boxes already found.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

MODEL = "google/owlvit-base-patch32"
QUERIES = ["a photo of a hard disk drive", "a photo of an opened hard disk drive"]
THRESHOLD = 0.05
MIN_AREA = 0.05  # of the frame: the drive is never smaller, a tray or a loose part often is
MIDDLE = (0.25, 0.3)  # a box's centre must lie this close to the frame's middle, as shares of width and height
MARGIN = 0.08  # of the box's longer side, on every edge
SIDE = 448
GREY = (128, 128, 128)
FILM_KEEP = 0.86  # our film's caption band is the bottom 14%


def source_image(work: Path, row: dict) -> Image.Image:
    im = Image.open(work / row["file"]).convert("RGB")
    if row["src"] == "film":
        im = im.crop((0, 0, im.width, round(im.height * FILM_KEEP)))
    return im


def squared(im: Image.Image, box: list[float] | None) -> Image.Image:
    if box is not None:
        x0, y0, x1, y1 = box
        m = MARGIN * max(x1 - x0, y1 - y0)
        im = im.crop(
            (max(0, round(x0 - m)), max(0, round(y0 - m)), min(im.width, round(x1 + m)), min(im.height, round(y1 + m)))
        )
    scale = SIDE / max(im.size)
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))))
    out = Image.new("RGB", (SIDE, SIDE), GREY)
    out.paste(im, ((SIDE - im.width) // 2, (SIDE - im.height) // 2))
    return out


def pick(found: dict, w: int, h: int) -> tuple[list[float] | None, float]:
    """The drive's box among the detector's boxes for one frame (or None below THRESHOLD), and its score."""
    b = found["boxes"]
    if not len(b):
        return None, 0.0
    big = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]) >= MIN_AREA * w * h
    mid_x = ((b[:, 0] + b[:, 2]) / 2 / w - 0.5).abs() <= MIDDLE[0]
    mid_y = ((b[:, 1] + b[:, 3]) / 2 / h - 0.5).abs() <= MIDDLE[1]
    ranked = found["scores"] * (big & mid_x & mid_y).float()
    best = int(ranked.argmax())
    score = float(ranked[best])
    return ([round(float(c), 1) for c in b[best]] if score >= THRESHOLD else None), score


def detect(work: Path, rows: list[dict]) -> dict[str, dict]:
    import torch
    from transformers import OwlViTForObjectDetection, OwlViTProcessor

    torch.set_num_threads(11)
    proc = OwlViTProcessor.from_pretrained(MODEL)
    model = OwlViTForObjectDetection.from_pretrained(MODEL).eval()
    out: dict[str, dict] = {}
    for k in range(0, len(rows), 8):
        chunk = rows[k : k + 8]
        imgs = [source_image(work, r) for r in chunk]
        with torch.no_grad():
            res = model(**proc(text=[QUERIES] * len(imgs), images=imgs, return_tensors="pt"))
        sizes = torch.tensor([[im.height, im.width] for im in imgs])
        found = proc.image_processor.post_process_object_detection(outputs=res, threshold=0.0, target_sizes=sizes)
        for r, im, f in zip(chunk, imgs, found, strict=True):
            box, score = pick(f, im.width, im.height)
            out[r["file"]] = {"box": box, "score": round(score, 3), "by": "detector"}
        print(k + len(chunk), "of", len(rows), flush=True)
    return out


def fill(rows: list[dict], boxes: dict[str, dict]) -> None:
    """Give every frame without a box the median box of its own source."""
    for src in {r["src"] for r in rows}:
        found = [boxes[r["file"]]["box"] for r in rows if r["src"] == src and boxes[r["file"]]["by"] == "detector"]
        found = [b for b in found if b is not None]
        if not found:
            continue
        median = [round(float(c), 1) for c in np.median(np.array(found), axis=0)]
        for r in rows:
            if r["src"] == src and boxes[r["file"]]["box"] is None:
                boxes[r["file"]] = {"box": median, "score": boxes[r["file"]]["score"], "by": "median"}


def main() -> None:
    work = Path(sys.argv[1])
    rows = json.loads((work / "frames.json").read_text())
    path = work / "crops.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    # the first version wrote [x0, y0, x1, y1, score] or null per file; its boxes are the detector's
    old = {
        f: b if isinstance(b, dict) else {"box": b[:4] if b else None, "score": b[4] if b else 0.0, "by": "detector"}
        for f, b in old.items()
    }
    if "--detect" in sys.argv or any(r["file"] not in old for r in rows):
        boxes = detect(work, rows)
    else:
        boxes = {f: {**b, "box": b["box"] if b["by"] == "detector" else None} for f, b in old.items()}
    fill(rows, boxes)
    path.write_text(json.dumps(boxes))
    for r in rows:
        dest = work / "crops" / r["src"] / f"{r['i']:04d}.jpg"
        dest.parent.mkdir(parents=True, exist_ok=True)
        squared(source_image(work, r), boxes[r["file"]]["box"]).save(dest, quality=90)
    by = [b["by"] for b in boxes.values()]
    print(f"{by.count('detector')} boxes by the detector, {by.count('median')} by the median of their source")


if __name__ == "__main__":
    main()
