"""The media stage: overview frames, label crops and an OCR table from the uploaded video (media spec input).

`run(job, inputs)` writes no Artifact (STAGES in jobs/pipeline.py says so). Its output is image files and
`media_index.json` under the job's storage prefix, for the Detector. When the video cannot be used it raises,
and the orchestrator stores the message for the client to show.

The raw video is read into a temporary folder on the worker for ffmpeg and deleted with it; it is never
written to storage anywhere but its own key (requirement 10).
"""

import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings

from jobs import storage
from jobs.models import Job
from jobs.storage import megabytes

from . import labels, video
from .index import INDEX_KEY, Region, TextBox, build_index, crop_key, frame_key, label_regions, plan_crops
from .ocr import OcrEngine, rapid_ocr, read_upright
from .selection import select_frames
from .video import Image

logger = logging.getLogger(__name__)

MAX_SECONDS = 30
# A phone clip stopped at "0:30" measures 30.0x s; refuse only what is clearly longer.
TOLERANCE_SECONDS = 1.0
CONTENT_TYPES = {".json": "application/json", ".jpg": "image/jpeg", ".png": "image/png"}
UNEXPECTED_FAILURE = (
    "The video could not be processed. Try again, or record it again with the phone's camera app."
)


class MediaError(ValueError):
    """The video cannot be used; the message is shown to the user."""


def duration_error(seconds: float) -> str | None:
    """The reason a clip of this length is refused, or None. The limit is 30 seconds plus the tolerance."""
    if seconds <= MAX_SECONDS + TOLERANCE_SECONDS:
        return None
    return (
        f"The video is {seconds:.1f} seconds long; the limit is {MAX_SECONDS} seconds. Record a shorter clip."
    )


def ocr_engine() -> OcrEngine:
    return rapid_ocr()


def recorded_dir() -> Path:
    return settings.DATA_ROOT / "fixtures" / "demo" / "media"


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    prefix = storage.job_prefix(job.id)
    if job.replay:
        store_recorded(prefix)
    else:
        try:
            with TemporaryDirectory(prefix="media-") as workdir:
                process(prefix, storage.video_key(job.id), Path(workdir), etag=job.upload_etag)
        except (ValueError, SoftTimeLimitExceeded):
            raise  # a sentence written for the client, or the time limit, which the orchestrator words itself
        except Exception as error:  # noqa: BLE001 - any other text could hold a path or a command line
            logger.exception("job %s: the media stage failed", job.id)
            raise MediaError(UNEXPECTED_FAILURE) from error
    return {}


def store_recorded(prefix: str) -> None:
    """A replay job runs neither ffmpeg nor OCR: it stores the recorded index and images (requirement 9).

    Until the demo video is filmed, fixtures/demo/media/ does not exist and the job stores nothing (SLICE.md,
    S1). The recorded index's keys are relative to the job prefix, so it is stored unchanged.
    """
    folder = recorded_dir()
    if not folder.is_dir():
        return
    for path in sorted(folder.iterdir()):
        if path.is_file():
            content_type = CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
            storage.put(f"{prefix}media/{path.name}", path.read_bytes(), content_type)


def read_again(image: Image, region: Region, boxes: list[TextBox], engine: OcrEngine) -> list[TextBox]:
    """The frame's boxes plus what OCR finds in its best label region enlarged (label-aware-frames 3.1)."""
    x, y, w, h = region.box
    cut = video.enlarge(image[y : y + h, x : x + w], labels.SECOND_READ_SCALE)
    found = read_upright(cut, engine)[1]
    size = (image.shape[1], image.shape[0])
    return labels.add_new_boxes(boxes, found, (x, y), labels.SECOND_READ_SCALE, size)


def process(prefix: str, video_key: str, workdir: Path, *, etag: str = "") -> dict[str, Any]:
    """Decode, choose frames, read text, cut label crops, store everything and return the index.

    `etag` is the ETag `/uploaded` checked: the download refuses any other object, and any object over
    UPLOAD_MAX_BYTES, whatever the check saw.
    """
    ffmpeg = settings.FFMPEG_BIN
    source = workdir / "video"
    limit = settings.UPLOAD_MAX_BYTES
    try:
        storage.download(video_key, source, etag=etag, max_bytes=limit)
    except storage.NotFound as error:
        raise MediaError("No video was uploaded for this job.") from error
    except storage.ObjectChanged as error:
        raise MediaError("The video changed after it was uploaded. Upload it again.") from error
    except storage.ObjectTooLarge as error:
        message = f"The video is over the {megabytes(limit)} MB limit. Record a shorter clip."
        raise MediaError(message) from error
    too_long = duration_error(video.duration_seconds(ffmpeg, source))
    if too_long:
        raise MediaError(too_long)

    try:
        paths = video.decode(ffmpeg, source, workdir / "frames", max_seconds=MAX_SECONDS + TOLERANCE_SECONDS)
    except video.TooLong as error:
        # decode counts the tolerance as part of its limit; the client is told the limit, 30 seconds.
        raise MediaError(
            f"The video is longer than the {MAX_SECONDS}-second limit. Record a shorter clip."
        ) from error
    # The raw video is not needed again: drop its copy now, so a worker killed during OCR leaves none.
    video_sha256 = video.sha256(source)
    source.unlink()
    sharpness: list[float] = []
    hashes: list[int] = []
    for path in paths:  # one frame in memory at a time: a 30-second clip decodes to 120 of them
        image = video.read(path)
        sharpness.append(round(video.sharpness(image), 3))
        hashes.append(video.dhash(image))
    engine = ocr_engine()
    # The sharpest frames are read for their label text before the choice; a frame is read once
    # (label-aware-frames 1.1, 1.4).
    read_boxes: dict[int, list[TextBox]] = {}
    for index in labels.candidate_frames(sharpness, labels.candidate_limit()):
        read_boxes[index] = read_upright(video.read(paths[index]), engine)[1]
    scores = {index: labels.label_score(boxes) for index, boxes in read_boxes.items()}
    selection = select_frames(sharpness, hashes, scores)

    frames = {index: video.read(paths[index]) for index in selection.kept}
    ocr: dict[int, list[TextBox]] = {
        index: read_boxes[index] if index in read_boxes else read_upright(image, engine)[1]
        for index, image in frames.items()
    }
    sizes = {index: (image.shape[1], image.shape[0]) for index, image in frames.items()}
    best = label_regions(ocr, sizes)[:1]
    if best:
        ocr[best[0].frame] = read_again(frames[best[0].frame], best[0], ocr[best[0].frame], engine)
    crops = plan_crops(label_regions(ocr, sizes), len(frames))
    media_index = build_index(
        video_sha256=video_sha256,
        ffmpeg_filter=video.FFMPEG_FILTER,
        sharpness=sharpness,
        selection=selection,
        ocr=ocr,
        crops=crops,
    )

    for index, image in frames.items():
        overview = video.fit_long_edge(image, video.OVERVIEW_LONG_EDGE)
        storage.put(prefix + frame_key(index), video.jpeg(overview), "image/jpeg")
    for crop in crops:
        x, y, w, h = crop.box
        cut = frames[crop.frame][y : y + h, x : x + w]
        if crop.rotated_180:
            cut = video.rotate(cut, 180)
        cut = video.fit_long_edge(cut, video.CROP_LONG_EDGE)
        storage.put(prefix + crop_key(crop), video.jpeg(cut), "image/jpeg")
    storage.put(prefix + INDEX_KEY, json.dumps(media_index, indent=2).encode(), "application/json")
    return media_index
