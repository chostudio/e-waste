"""Search for the embedding that best links our film to the real clip, without using the stage labels to fit anything.

    python experiment.py <work dir> [model ...] [--crops=full,c62,c46,drive]

Grid: model x crop x alignment. Crops: full (our film without its caption band, the bottom 14%; everything else
whole), c<NN> (as full, but real frames cut to a centred window of NN% of their width and height: the real clip
films the drive from further away than our film does, so its frame holds more mat), drive (every frame cut down
to the drive by crop.py); a crop name ending in "-gray" also drops colour, so the teal mat stops standing out
(full-gray, drive-gray). Alignments, all fitted on the vectors only: raw; centred (each source minus its mean);
coral (PCA to 64 dimensions, then each of our sources' covariance matched to the real clip's). Prints the scores
of score.py, saves `vectors/<model>-<crop>.npy` and writes `experiment.json`.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from score import ALIGN, line, scores

FILM_KEEP = 0.86
CROPS = ("full", "c62", "c46", "drive")


def load(work: Path, row: dict, crop: str) -> Image.Image:
    if crop.endswith("-gray"):
        return load(work, row, crop.removesuffix("-gray")).convert("L").convert("RGB")
    if crop == "drive":
        return Image.open(work / "crops" / row["src"] / f"{row['i']:04d}.jpg").convert("RGB")
    im = Image.open(work / row["file"]).convert("RGB")
    w, h = im.size
    if row["src"] == "film":
        return im.crop((0, 0, w, round(h * FILM_KEEP)))
    if row["src"] != "real" or crop == "full":
        return im
    share = int(crop.removeprefix("c")) / 100
    cw, ch = round(w * share), round(h * share)
    x, y = (w - cw) // 2, (h - ch) // 2
    return im.crop((x, y, x + cw, y + ch))


def embedder(name: str):
    import torch

    torch.set_num_threads(11)
    if name.startswith("clip"):
        import open_clip

        arch, tag = {"clip": ("ViT-B-32", "laion2b_s34b_b79k"), "clipL": ("ViT-L-14", "laion2b_s32b_b82k")}[name]
        model, _, prep = open_clip.create_model_and_transforms(arch, pretrained=tag)
        model.eval()

        def run(imgs):
            with torch.no_grad():
                return model.encode_image(torch.stack([prep(i) for i in imgs])).numpy()

        return run
    from transformers import AutoImageProcessor, AutoModel

    repo = {"dino": "facebook/dinov2-base", "dinoL": "facebook/dinov2-large"}[name]
    proc = AutoImageProcessor.from_pretrained(repo)
    model = AutoModel.from_pretrained(repo).eval()

    def run(imgs):
        with torch.no_grad():
            h = model(**proc(images=imgs, return_tensors="pt")).last_hidden_state
            return torch.cat([h[:, 0], h[:, 1:].mean(1)], dim=1).numpy()

    return run


def embed(run, work: Path, rows: list[dict], crop: str) -> np.ndarray:
    out = []
    for k in range(0, len(rows), 16):
        out.append(run([load(work, r, crop) for r in rows[k : k + 16]]))
    v = np.concatenate(out).astype(np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def main() -> None:
    work = Path(sys.argv[1])
    models = [a for a in sys.argv[2:] if not a.startswith("--")] or ["clip", "dino"]
    crops = next((a.split("=", 1)[1].split(",") for a in sys.argv[2:] if a.startswith("--crops=")), CROPS)
    rows = json.loads((work / "frames.json").read_text())
    src = np.array([r["src"] for r in rows])
    path = work / "experiment.json"
    results = json.loads(path.read_text()) if path.exists() else {}
    (work / "vectors").mkdir(exist_ok=True)
    for name in models:
        run = embedder(name)
        for crop in crops:
            v = embed(run, work, rows, crop)
            np.save(work / "vectors" / f"{name}-{crop}.npy", v)
            for align, fn in ALIGN.items():
                vv = fn(v, src)
                s = scores(vv, rows)
                key = f"{name}/{crop}/{align}"
                results[key] = s
                print(line(key, s), flush=True)
            path.write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
