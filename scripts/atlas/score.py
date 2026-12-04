"""Score each embedding by how well it separates the teardown stages and how close our renders land to reality.

    python score.py <work dir>

All numbers come from 10 nearest neighbours by cosine:
  real_acc        real frames: share whose neighbour vote (other real frames more than 10 s away) names their stage
  <src>.bridge    frames of one of our sources (film: the film as cut, close-ups; top: the same scene seen from
                  above like the real clip) in teardown stages: share of their real-frame neighbours that show the
                  same stage
  <src>.mixing    the same frames: share of all their neighbours that are real frames
Centring subtracts each source's mean vector and normalises again, so a whole source's look (studio light
versus a teal mat) stops dominating the distance. No score fits anything to the stage labels.
"""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

K = 10
TEARDOWN = {"sealed", "lid", "arm", "platter", "board"}
OURS = ("film", "top")  # our sources, in the order the page lists them


def centred(v: np.ndarray, src: np.ndarray) -> np.ndarray:
    out = v.copy()
    for s in np.unique(src):
        out[src == s] -= out[src == s].mean(0)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def coral(v: np.ndarray, src: np.ndarray, dims: int = 64) -> np.ndarray:
    """PCA to `dims` dimensions, then each of our sources' covariance matched to the real clip's (CORAL),
    regularised; fitted on the vectors alone."""
    x = v - v.mean(0)
    _, _, vt = np.linalg.svd(x, full_matrices=False)
    z = x @ vt[:dims].T
    out = z.copy()
    r = src == "real"

    def cov(a: np.ndarray) -> np.ndarray:
        c = np.cov(a, rowvar=False)
        return c + np.eye(dims) * 1e-2 * np.trace(c) / dims

    def mpow(c: np.ndarray, p: float) -> np.ndarray:
        w, q = np.linalg.eigh(c)
        return (q * np.clip(w, 1e-9, None) ** p) @ q.T

    for name in np.unique(src[~r]):
        f = src == name
        out[f] = (z[f] - z[f].mean(0)) @ mpow(cov(z[f]), -0.5) @ mpow(cov(z[r]), 0.5) + z[r].mean(0)
    out -= out[r].mean(0)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def scores(v: np.ndarray, rows: list[dict]) -> dict:
    src = np.array([r["src"] for r in rows])
    stage = np.array([r["stage"] for r in rows])
    t = np.array([r["t"] for r in rows])
    sim = v @ v.T
    real_l = np.where((src == "real") & (stage != "other"))[0]
    hits = []
    for i in real_l:
        cand = real_l[(np.abs(t[real_l] - t[i]) > 10)]
        nb = cand[np.argsort(-sim[i, cand])[:K]]
        hits.append(Counter(stage[nb]).most_common(1)[0][0] == stage[i])
    out: dict = {"real_acc": float(np.mean(hits))}
    for name in OURS:
        ours = np.where((src == name) & np.isin(stage, list(TEARDOWN)))[0]
        if not len(ours):
            continue
        bridge, mixing = [], []
        for i in ours:
            nb = real_l[np.argsort(-sim[i, real_l])[:K]]
            bridge.append(np.mean(stage[nb] == stage[i]))
            allnb = np.argsort(-sim[i])[1 : K + 1]
            mixing.append(np.mean(src[allnb] == "real"))
        out[name] = {"bridge": float(np.mean(bridge)), "mixing": float(np.mean(mixing))}
    return out


ALIGN = {"raw": lambda v, src: v, "centred": centred, "coral": coral}


def line(key: str, s: dict) -> str:
    parts = [f"{key:26} real_acc {s['real_acc']:.3f}"]
    parts += [f"{n} bridge {s[n]['bridge']:.3f} mixing {s[n]['mixing']:.3f}" for n in OURS if n in s]
    return "  ".join(parts)


def main() -> None:
    work = Path(sys.argv[1])
    rows = json.loads((work / "frames.json").read_text())
    src = np.array([r["src"] for r in rows])
    out = {}
    for f in sorted((work / "vectors").glob("*.npy")):
        v = np.load(f)
        if len(v) != len(rows):
            continue
        for variant, fn in ALIGN.items():
            out[f"{f.stem}/{variant}"] = s = scores(fn(v, src), rows)
            print(line(f"{f.stem}/{variant}", s))
    (work / "scores.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
