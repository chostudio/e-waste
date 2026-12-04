"""Build the web atlas from one embedding: 3D map, neighbours, votes, sprite sheets and previews.

    python build.py <work dir> <vectors> <raw|centred|coral>

<vectors> names a file in `vectors/` written by experiment.py, e.g. `dino-c100`. Writes `out/atlas.json`,
`out/sheet-<n>.webp` (160 x 90 tiles, 12 x 22 a sheet) and `out/p/<src>-<i>.webp` (384 x 216 previews).
Copy `out/` to `web/public/atlas/`.
"""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import umap
from PIL import Image

from score import ALIGN, OURS, TEARDOWN, K, scores

TW, TH, COLS, ROWS = 160, 90, 12, 22
SHEETS = 5  # web/src/atlas/AtlasScene.tsx samples at most this many sheets
NB = 8  # neighbours kept per frame for the page
NEAR = 8.0  # seconds: frames of the same source closer in time than this are not shown as neighbours
# 30 neighbours and min_dist 0.2 give the real teardown stages the clearest islands of nine settings tried (2026-12-03:
# silhouette of real frames by stage in the 3D map 0.25, against 0.17 for 15 and 0.5); the scores do not depend on it.
UMAP = {"n_components": 3, "n_neighbors": 30, "min_dist": 0.2, "spread": 1.5, "metric": "cosine", "random_state": 7}
# Least distance between two frames on the map, in map units (the map spans about -1..1). Wider gaps blur the
# islands: silhouette 0.22 at 0.045, 0.14 at 0.06 (2026-12-03). The page draws a picture 0.065 wide.
GAP = 0.045

MODELS = {
    "clip": "OpenCLIP ViT-B/32 (LAION-2B)",
    "clipL": "OpenCLIP ViT-L/14 (LAION-2B)",
    "dino": "DINOv2 base",
    "dinoL": "DINOv2 large",
}
CREDIT = {
    "title": "Hard Disk Drive Teardown ASMR Part 2 | No Talking, No Music",
    "author": "Tek4You",
    "url": "https://www.youtube.com/watch?v=RSPVUHy0hKQ",
    "licence": "CC BY",
}


def relax(xyz: np.ndarray, gap: float, rounds: int = 80) -> np.ndarray:
    """Push apart frames closer than `gap`, so every picture shows. The clip runs at one frame a second, so
    neighbouring frames look alike and UMAP stacks them on one spot (median distance 0.003 on 2026-12-03); the push
    acts only inside `gap`, so the islands and the distances between them stay."""
    p = xyz + np.random.default_rng(UMAP["random_state"]).normal(0, gap * 0.05, xyz.shape)
    for _ in range(rounds):
        d = p[:, None, :] - p[None, :, :]
        r = np.linalg.norm(d, axis=2)
        np.fill_diagonal(r, np.inf)
        push = np.clip(gap - r, 0, None) / 2
        if not push.any():
            break
        p = p + 0.5 * (push[:, :, None] * d / r[:, :, None]).sum(1)
    return p


def boxed(xyz: np.ndarray) -> np.ndarray:
    """Centred on the box of all but the outer 1% of frames per axis, scaled so that box runs -1..1 along x."""
    lo, hi = np.percentile(xyz, 1, axis=0), np.percentile(xyz, 99, axis=0)
    return (xyz - (lo + hi) / 2) / ((hi[0] - lo[0]) / 2)


def layout(v: np.ndarray) -> np.ndarray:
    """UMAP to 3D, turned so the widest spread runs along x and the next along y, centred and scaled to about -1..1
    (the page's camera looks at the origin), then relaxed so no two frames sit closer than GAP."""
    xyz = umap.UMAP(**UMAP).fit_transform(v)
    _, _, axes = np.linalg.svd(xyz - xyz.mean(0), full_matrices=False)
    return boxed(relax(boxed(xyz @ axes.T), GAP))


def main() -> None:
    work, name, align = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    rows = json.loads((work / "frames.json").read_text())
    stages = json.loads((work / "scripts" / "stages.json").read_text())
    src = np.array([r["src"] for r in rows])
    stage = np.array([r["stage"] for r in rows])
    t = np.array([r["t"] for r in rows])
    v = ALIGN[align](np.load(work / "vectors" / f"{name}.npy"), src)
    score = scores(v, rows)
    xyz = layout(v)

    sim = v @ v.T
    real_l = np.where((src == "real") & (stage != "other"))[0]
    out = work / "out"
    (out / "p").mkdir(parents=True, exist_ok=True)
    frames = []
    for i, r in enumerate(rows):
        voters = real_l[np.abs(t[real_l] - t[i]) > 10] if src[i] == "real" else real_l
        top = voters[np.argsort(-sim[i, voters])[:K]]
        if src[i] == "real":
            near = (src == src[i]) & (np.abs(t - t[i]) < NEAR)
            order = [int(j) for j in np.argsort(-sim[i]) if not near[j]][:NB]
        else:
            # our frames' nearest frames overall are our own (mixing 0 in score.py): the page shows the real ones
            order = [int(j) for j in top[:NB]]
        vote, n = Counter(stage[top]).most_common(1)[0]
        frames.append(
            {
                "s": r["src"][0],
                "i": r["i"],
                "t": r["t"],
                "st": r["stage"],
                "p": [round(float(c), 3) for c in xyz[i]],
                "nb": order,
                "sim": [round(float(sim[i, j]), 3) for j in order],
                "vote": str(vote),
                "votes": int(n),
            }
        )
        Image.open(work / r["file"]).convert("RGB").resize((384, 216)).save(
            out / "p" / f"{r['src']}-{r['i']}.webp", quality=62
        )

    per = COLS * ROWS
    for n in range(0, len(rows), per):
        sheet = Image.new("RGB", (COLS * TW, ROWS * TH))
        for k, r in enumerate(rows[n : n + per]):
            sheet.paste(
                Image.open(work / r["file"]).convert("RGB").resize((TW, TH)), ((k % COLS) * TW, (k // COLS) * TH)
            )
        sheet.save(out / f"sheet-{n // per}.webp", quality=70)

    labels = {}
    for s in stages["stages"]:
        pick = (stage == s["id"]) & ((src == "real") if s["id"] in TEARDOWN else np.isin(src, OURS))
        if pick.any():
            labels[s["id"]] = [round(float(c), 3) for c in np.median(xyz[pick], axis=0)]

    atlas = {
        "model": MODELS[name.split("-")[0]],
        "variant": align,
        "scores": score,
        "k": K,
        "tile": [TW, TH, COLS, ROWS],
        "sheets": (len(rows) + per - 1) // per,
        "stages": stages["stages"],
        "labels": labels,
        "note": stages["note"],
        "credit": CREDIT,
        "frames": frames,
    }
    assert atlas["sheets"] <= SHEETS, f"the page's shader reads at most {SHEETS} sprite sheets"
    (out / "atlas.json").write_text(json.dumps(atlas, separators=(",", ":")))
    print(len(frames), "frames;", atlas["sheets"], "sheets;", score)


if __name__ == "__main__":
    main()
