"""What the Detector sends the model: labelled frames and label crops, then the OCR table (detector 1, 7).

The media index is the media stage's media_index.json (media spec input, "Output"). It gives every image
its identity: the video hash, the ffmpeg filter, the frame index and, for a crop, its box. The Detector sends
at most 8 overview frames (the sharpest ones, in frame order) and the crops of at most 4 label regions, each
region with its 180-degree copy when the index has one: 16 images at most, under the limit of 20 a request.

No index means no images and no OCR rows. The request is then the system prompt and a user turn that says
nothing was extracted, which is still one well-defined canonical request (see run.media_index).

This module is pure: no Django, nothing from the model layer beyond the block types.
"""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from agents.llm.blocks import Block, Image, Text, frame_identity

MAX_FRAMES = 8
MAX_CROP_REGIONS = 4
NO_IMAGES = "No overview frames or label crops were extracted from this video."
NO_OCR = "OCR table: no text was read."
OCR_HEADER = "OCR table, one row per text box: frame | box x,y,w,h | text | confidence"

MediaIndex = Mapping[str, Any]
# loader(key) returns the function that reads one stored image's bytes; only a live call runs that function.
Loader = Callable[[str], Callable[[], bytes]]


def frames(index: MediaIndex | None) -> list[Mapping[str, Any]]:
    """The overview frames to send: the sharpest MAX_FRAMES of the index, in frame order."""
    kept = sorted((index or {}).get("frames", []), key=lambda frame: -frame["sharpness"])[:MAX_FRAMES]
    return sorted(kept, key=lambda frame: frame["index"])


def crops(index: MediaIndex | None) -> list[tuple[int, Mapping[str, Any]]]:
    """(region number from 1, crop) for each crop of the first MAX_CROP_REGIONS label regions."""
    regions: dict[tuple[int, tuple[int, ...]], int] = {}
    seen: set[tuple[int, tuple[int, ...], bool]] = set()
    kept = []
    for crop in (index or {}).get("crops", []):
        region = (crop["frame"], tuple(crop["box"]))
        if region not in regions:
            if len(regions) == MAX_CROP_REGIONS:
                continue
            regions[region] = len(regions) + 1
        # A region has one upright crop and at most one turned copy: a repeat would pass the image limit.
        copy = (*region, bool(crop.get("rotated_180")))
        if copy not in seen:
            seen.add(copy)
            kept.append((regions[region], crop))
    return kept


def ocr_rows(index: MediaIndex | None) -> list[Mapping[str, Any]]:
    return list((index or {}).get("ocr", []))


def media_type(key: str) -> str:
    return "image/png" if key.lower().endswith(".png") else "image/jpeg"


def _box(box: list[int]) -> str:
    return ",".join(str(value) for value in box)


def _images(index: MediaIndex, loader: Loader) -> list[Block]:
    video, ffmpeg = index["video_sha256"], index["ffmpeg_filter"]
    content: list[Block] = []
    for frame in frames(index):
        content.append(Text(f"frame {frame['index']}, t={frame['t_seconds']:.1f}s"))
        identity = frame_identity(video, ffmpeg, frame["index"])
        content.append(Image(identity, loader(frame["key"]), media_type(frame["key"])))
    for number, crop in crops(index):
        rotated = bool(crop.get("rotated_180"))
        label = f"label crop {number}: frame {crop['frame']}, box {_box(crop['box'])}"
        content.append(Text(label + (", rotated 180 degrees" if rotated else "")))
        identity = frame_identity(video, ffmpeg, crop["frame"], crop["box"], rotated_180=rotated)
        content.append(Image(identity, loader(crop["key"]), media_type(crop["key"])))
    return content


def blocks(index: MediaIndex | None, loader: Loader) -> list[Block]:
    """The user turn: a count of the images, each image after the line that names it, then the OCR table."""
    images = _images(index, loader) if index is not None else []
    if images:
        count = f"{len(frames(index))} overview frames and {len(crops(index))} label crop images"
        content: list[Block] = [Text(f"{count} follow, each after a line that names it."), *images]
    else:
        content = [Text(NO_IMAGES)]
    rows = [
        f"frame {row['frame']} | {_box(row['box'])} | {row['text']} | {row['confidence']:.2f}"
        for row in ocr_rows(index)
    ]
    content.append(Text("\n".join([OCR_HEADER, *rows]) if rows else NO_OCR))
    return content


def local_loader(directory: Path) -> Loader:
    """Images stored as files under `directory`, named by their key."""
    return lambda key: (directory / key).read_bytes
