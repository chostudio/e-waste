# Frame atlas

The page `/atlas` (code in `web/src/atlas/`, data in `web/public/atlas/`) puts every frame of a real hard-drive
teardown and of our own Blender scene on one 3D map, placed by what each frame looks like. These scripts make its
data. Nothing here runs in the app or on the judges' server; the output is static files.

## Sources

| Source | What | Frames |
|---|---|---|
| `real` | "Hard Disk Drive Teardown ASMR Part 2" by Tek4You, YouTube `RSPVUHy0hKQ`, CC BY | 1 a second |
| `film` | our film v1 as cut: close-ups from 17 cameras | 2 a second |
| `top` | the same Blender scene rendered again from one camera above the bench, framed like the real clip | every 12th film frame |

Stages are set by hand in `stages.json`: the real clip's spans from its contact sheets (about ±10 s), the film's
from `work/blender/evolution/04-cameras/steps.json`. No script fits anything to them; they are only used to score.

## Run

Embedding and UMAP need about 3 GB of Python packages and 1-2 GB of model weights, and a render pass takes
about 25 minutes on 12 cores, so the work ran on a home server, not on a laptop. Versions used:
Python 3.12, torch 2.9.1+cpu, open_clip_torch 3.2.0, transformers 4.57.3, umap-learn 0.6.0, numpy 2.5.4,
pillow 13.0.0, scikit-learn 1.9.1; Blender as the `bpy` 5.2.3 module on Python 3.13 for the render.

```bash
W=~/atlas-work                            # work dir: real.mp4, film.mp4, scripts/ = this folder
uv run scripts/atlas/extract.py $W        # frames/real, frames/film, contact sheets
python render_top.py scene.blend top      # in the bpy venv, next to the Cycles copy of the film's scene
uv run scripts/atlas/extract.py $W top <render dir>
python frames.py $W                       # frames.json
python crop.py $W --detect                # crops/: each frame cut to the drive (OWL-ViT), for the drive crops
python experiment.py $W clip dino --crops=full,c62,c46,drive   # vectors/*.npy and experiment.json
python build.py $W dino-c46 raw           # out/: atlas.json, sprite sheets, previews
```

Copy `out/` to `web/public/atlas/`.

## Scores

`score.py` computes, from 10 nearest neighbours by cosine:

- `real_acc`: real frames whose nearest real frames (more than 10 s away) vote for their own stage.
- `<source>.bridge`: teardown frames of ours whose nearest real frames show the same stage.
- `<source>.mixing`: the share of real frames among all neighbours of our teardown frames.

`experiment.py` tries each image model, several crops and three alignments (raw; each source's mean taken out;
CORAL), then `build.py` makes the page from the chosen one. The choice is made on these scores, by top bridge with
`real_acc` as a guard; the page says which model and alignment it shows.

## The run of 2026-12-03

Top bridge (our scene from above), 10 neighbours, chance about 0.2:

| Model | full | c62 | c46 | drive |
|---|---|---|---|---|
| CLIP ViT-B/32, raw / centred | 0.23 / 0.33 | 0.17 / 0.25 | 0.22 / 0.33 | 0.23 / 0.27 |
| DINOv2 base, raw / centred | 0.41 / 0.27 | 0.40 / 0.33 | **0.46** / 0.29 | 0.22 / 0.18 |

CORAL never helped (0.14-0.29). The page uses DINOv2 base on c46, raw: `real_acc` 0.74, top bridge 0.46, film
bridge 0.31. Cutting every frame to the drive (`crop.py`) lost: the detector misses the drive in 173 of 970 frames
(hands over it, the drive taken apart), and, as a guess not tested, the parts and tools around the drive tell the stages apart too. Mixing stays about 0 in every
raw run: our frames' nearest frames are our own, so the page links each of our frames to its nearest real frames.

## The map

UMAP (cosine, 30 neighbours, min_dist 0.2) folds the vectors into 3D; the widest spread is turned onto x and the map
is centred and scaled to about -1..1. At one frame a second, neighbouring frames look alike and UMAP stacks them on
one spot, so `relax()` then pushes apart any two frames closer than 0.045, which lets every picture show and keeps
the islands (silhouette of the real stages 0.20 after, 0.25 before). The scores are computed on the vectors, never
on the map.
