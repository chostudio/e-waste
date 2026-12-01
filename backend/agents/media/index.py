"""Label regions, the image budget and `media_index.json` (media spec input, requirements 4 to 7). Pure code.

The index is an internal file of the media stage and the Detector, not an Artifact. Its `key` values are
relative to the job's storage prefix, so a recorded index works under any job.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from agents.tools.media_files import INDEX_KEY  # noqa: F401 - part of this module's interface

from .geometry import Box, bounding, group_boxes, pad_and_clip
from .selection import BUCKETS, Selection, bucket_of

FPS = 4
# At most this many label regions are cut out, the ones with the most recognised characters.
LABEL_REGIONS = 4
# A region with fewer recognised characters than this also gets a copy turned by 180 degrees.
LITTLE_TEXT_CHARS = 12
# Frames, crops and turned copies together: the most image blocks one model request may carry.
MAX_IMAGES = 20


@dataclass(frozen=True)
class TextBox:
    box: Box
    text: str
    confidence: float


@dataclass(frozen=True)
class Region:
    frame: int
    box: Box
    """After padding, clipped to the frame."""
    chars: int


@dataclass(frozen=True)
class Crop:
    rank: int
    frame: int
    box: Box
    rotated_180: bool


def frame_key(index: int) -> str:
    return f"media/frame_{index:03d}.jpg"


def crop_key(crop: Crop) -> str:
    return f"media/crop_{crop.rank}{'_r180' if crop.rotated_180 else ''}.jpg"


def _chars(text: str) -> int:
    return len("".join(text.split()))


def label_regions(ocr: Mapping[int, Sequence[TextBox]], sizes: Mapping[int, tuple[int, int]]) -> list[Region]:
    """Merge each frame's text boxes into regions, pad them, and keep the LABEL_REGIONS with the most text.

    `ocr` maps a kept frame to its text boxes in upright coordinates; `sizes` maps it to (width, height).
    """
    regions = []
    for frame in sorted(ocr):
        boxes = sorted(ocr[frame], key=lambda found: (found.box, found.text))
        for group in group_boxes([found.box for found in boxes]):
            chars = sum(_chars(boxes[i].text) for i in group)
            if chars == 0:
                continue
            box = pad_and_clip(bounding([boxes[i].box for i in group]), *sizes[frame])
            regions.append(Region(frame, box, chars))
    regions.sort(key=lambda region: (-region.chars, region.frame, region.box[1], region.box[0], region.box))
    return regions[:LABEL_REGIONS]


def plan_crops(regions: Sequence[Region], frames_kept: int) -> list[Crop]:
    """One crop per region, plus a turned copy for a region with little text, within the image budget."""
    budget = MAX_IMAGES - frames_kept
    crops: list[Crop] = []
    for rank, region in enumerate(regions):
        for rotated in (False, True) if region.chars < LITTLE_TEXT_CHARS else (False,):
            if len(crops) >= budget:
                return crops
            crops.append(Crop(rank, region.frame, region.box, rotated))
    return crops


def build_index(
    *,
    video_sha256: str,
    ffmpeg_filter: str,
    sharpness: Sequence[float],
    selection: Selection,
    ocr: Mapping[int, Sequence[TextBox]],
    crops: Sequence[Crop],
) -> dict[str, Any]:
    """The index of one processed video. Equal inputs give an equal index, in whatever order boxes came."""
    kept = set(selection.kept)
    strays = (set(ocr) | {crop.frame for crop in crops}) - kept
    if strays:
        raise ValueError(f"OCR rows and crops must come from kept frames, not {sorted(strays)}")
    if len(kept) + len(crops) > MAX_IMAGES:
        raise ValueError(f"{len(kept)} frames and {len(crops)} crops exceed {MAX_IMAGES} images")
    count = len(sharpness)
    # Reading order within a frame: top to bottom, then left to right.
    found = sorted(
        (frame, item.box[1], item.box[0], item.box, item.text, round(item.confidence, 4))
        for frame, items in ocr.items()
        for item in items
    )
    rows = [
        {"frame": frame, "box": list(box), "text": text, "confidence": confidence}
        for frame, _, _, box, text, confidence in found
    ]
    return {
        "video_sha256": video_sha256,
        "ffmpeg_filter": ffmpeg_filter,
        "decoded_frames": count,
        "frames": [
            {
                "index": index,
                "t_seconds": index / FPS,
                "bucket": bucket_of(index, count),
                "sharpness": sharpness[index],
                "key": frame_key(index),
            }
            for index in selection.kept
        ],
        "ranked": [{"bucket": bucket, "frames": list(selection.ranked[bucket])} for bucket in range(BUCKETS)],
        "crops": [
            {
                "frame": crop.frame,
                "box": list(crop.box),
                "rotated_180": crop.rotated_180,
                "key": crop_key(crop),
            }
            for crop in crops
        ],
        "ocr": rows,
    }
