"""The HTTP API the web client polls and posts to (orchestrator spec input: 5, 6, 7, 10, 11, 13, 14)."""

import logging
import re
from collections.abc import Callable
from functools import partial
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.request import Request
from rest_framework.response import Response

from agents.researcher import label
from agents.tools import model_files

from . import demo, housekeeping, storage
from .models import Job, Kind, State
from .pipeline import STAGES
from .tasks import start_segment
from .throttles import DemoJobThrottle, UploadJobThrottle, within_daily_cap
from .validation import ContractError

logger = logging.getLogger(__name__)
STORAGE_DOWN = "File storage is not reachable right now. Try again in a minute."
UPLOADS_OFF = "This site runs the recorded demo only; uploading your own video is turned off."
DAILY_CAP = "Today's live runs are used up. Pick one of the sample videos, or come back tomorrow."
# ASCII digits only: `\d` would also take the digits of other scripts.
ZIP_CODE = re.compile(r"([0-9]{5})?")

RECORDED_PATH = "The demo follows a recorded path: post the next entry of recorded_inputs unchanged."


def file_urls(job: Job, manifest: dict[str, Any]) -> dict[str, str] | None:
    """Where the client fetches each file the job's ModelManifest names, as {key: URL}.

    The demo's files ship with the app. Any other model was stored by the bpy worker stage, and each file gets
    a presigned GET URL, made new with every status document. Only a plain file name in the job's own model
    folder is signed: a manifest is data, and no key in it may open another object of the bucket. None means
    the URLs could not be signed (no credentials at this moment); the document then goes out without them.
    """
    keys = [manifest[field] for field in model_files.key_fields(manifest)]
    if job.replay:
        return {key: f"/api/demo/model/{key}" for key in keys}
    folder = storage.job_prefix(job.id) + model_files.FOLDER
    own = [key for key in keys if key.startswith(folder) and "/" not in key.removeprefix(folder)]
    try:
        return {key: storage.download_url(key, settings.MODEL_URL_SECONDS) for key in own}
    except storage.ERRORS:
        logger.exception("job %s: could not sign the URLs of its model files", job.id)
        return None


class BadInput(ValueError):
    """The body of a pause request is not acceptable; the text goes back to the client with a 400."""


class Conflict(ValueError):
    """The body is fine, but the job cannot take it; the text goes back to the client with a 409."""


def status_body(job: Job) -> dict[str, Any]:
    latest = job.latest_artifacts()
    body: dict[str, Any] = {
        "id": str(job.id),
        "status": job.status,
        "replay": job.replay,
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
        "stages": [{"name": name, "status": "pending"} | job.stages.get(name, {}) for name in STAGES],
        "artifacts": {
            kind: {"version": artifact.version, "payload": artifact.payload}
            for kind, artifact in latest.items()
        },
    }
    if job.zip:
        body["zip"] = job.zip
    if job.status == State.FAILED:
        body["error"] = job.error
    if job.status == State.AWAITING_PRODUCT_CONFIRM:
        body["template_matches"] = job.template_matches
    if job.replay:
        body["recorded_inputs"] = demo.recorded_inputs()
        # So that nobody presents a seeded fixture, a hand-written answer, as the model's (SLICE.md, S2).
        body["fixtures"] = demo.fixture_counts(job)
    manifest = latest.get(Kind.MODEL_MANIFEST)
    files = file_urls(job, manifest.payload) if manifest else None
    if files is not None:
        body["files"] = files
    return body


@api_view(["GET"])
def health(request: Request) -> Response:
    """200 whenever Django is up. It reads no database and waits on nothing (requirement 10)."""
    return Response({"status": "ok"})


@api_view(["POST"])
@throttle_classes([DemoJobThrottle])
def create_demo_job(request: Request) -> Response:
    """Start the recorded demo-drive job. Only this and a listed sample set `replay` (requirement 11)."""
    return start_demo()


# The sample videos the start screen offers (web/src/samples). Only samples with a recorded run are listed, so
# a card always starts a job that runs to its end; today that is the recorded hard-drive demo alone.
SAMPLES: tuple[dict[str, str], ...] = (
    {
        "id": "hdd35",
        "title": "Hard drive into a wall clock",
        "device": "WD5000AAKX hard drive",
        "depth": "manual",
    },
)
UNKNOWN_SAMPLE = "There is no sample with that id. GET /api/samples lists them."


@api_view(["GET"])
def list_samples(request: Request) -> Response:
    """The sample videos with a recorded run, the hard-drive demo first."""
    return Response(list(SAMPLES))


def start_demo() -> Response:
    job = Job.objects.create(replay=True)
    start_segment(str(job.id), 1)
    job.refresh_from_db()
    return Response(status_body(job), status=201)


@api_view(["POST"])
@throttle_classes([UploadJobThrottle])
def create_job(request: Request) -> Response:
    """Start a job for the user's own video and say where to PUT it; POST /uploaded then starts segment 1.

    A body of `{"sample": id}` starts that sample's recorded run instead, on any host; an id that
    `SAMPLES` does not list is refused, so a client can set `replay` only for a run the server holds
    (requirement 11). Every other field is ignored. `delete_after` is set now as well, so a video that
    arrives but is never confirmed is still swept 24 hours later. A host without LIVE_UPLOADS refuses an
    upload before it makes anything.
    """
    sample = request.data.get("sample") if isinstance(request.data, dict) else None
    if sample is not None:
        if not any(entry["id"] == sample for entry in SAMPLES):
            return Response({"error": UNKNOWN_SAMPLE}, status=400)
        return start_demo()
    if not settings.LIVE_UPLOADS:
        return Response({"error": UPLOADS_OFF}, status=403)
    if not within_daily_cap():
        return Response({"error": DAILY_CAP}, status=429)
    job = Job.objects.create(delete_after=timezone.now() + housekeeping.KEEP_FOR)
    seconds = settings.UPLOAD_URL_SECONDS
    try:
        url = storage.upload_url(storage.video_key(job.id), seconds)
    except storage.ERRORS:  # signing needs credentials, though it calls no server
        logger.exception("job %s: could not sign the upload URL", job.id)
        job.delete()
        return Response({"error": STORAGE_DOWN}, status=503)
    upload = {"method": "PUT", "url": url, "expires_in": seconds, "max_bytes": settings.UPLOAD_MAX_BYTES}
    return Response(status_body(job) | {"upload": upload}, status=201)


@api_view(["POST"])
def set_zip(request: Request, job_id: UUID) -> Response:
    """Store the user's US ZIP code, at any state; an empty string clears it (orchestrator requirement 15).

    The disposal card of a blocked job uses the ZIP for its drop-off links. Rewriting a card that already
    exists for a new ZIP comes with the safety gate's own code; until then the ZIP is only stored.
    """
    code = request.data.get("zip") if isinstance(request.data, dict) else None
    if not isinstance(code, str) or not ZIP_CODE.fullmatch(code):
        return Response({"error": "zip must be five digits, as a string, or empty to clear it"}, status=400)
    # One UPDATE of one column: a stage that is running on the same job writes other columns.
    if not Job.objects.filter(pk=job_id).update(zip=code):
        raise Http404
    return Response(status_body(Job.objects.get(pk=job_id)))


@api_view(["POST"])
def upload_done(request: Request, job_id: UUID) -> Response:
    """The client's PUT finished: check that the video is there and not too large, then start segment 1.

    Only the size is checked here, from the object's metadata. The 30-second limit needs the file itself, so
    the media stage checks it and fails the job with the reason (media spec input, requirement 1).
    """
    with transaction.atomic():
        job = Job.objects.select_for_update().filter(pk=job_id).first()
        if job is None:
            raise Http404
        if job.replay:
            return Response({"error": "the demo job replays a recorded video and has no upload"}, status=409)
        if job.status != State.UPLOADED:
            return Response({"error": f"/uploaded is not accepted while the job is {job.status}"}, status=409)
        key = storage.video_key(job.id)
        try:
            found = storage.stat(key)
            if found is None:
                return Response({"error": "no video has arrived at the upload URL yet"}, status=409)
            refusal = _size_refusal(found.size)
            if refusal:
                storage.delete(key)
                return Response({"error": refusal}, status=400)
        except storage.ERRORS:
            logger.exception("job %s: storage failed while checking the upload", job.id)
            return Response({"error": STORAGE_DOWN}, status=503)
        # The media stage downloads exactly this object: one that replaced it later is refused there.
        job.upload_etag, job.upload_bytes = found.etag, found.size
        job.to_extracting_frames()
        job.delete_after = timezone.now() + housekeeping.KEEP_FOR
        job.save()
        transaction.on_commit(partial(start_segment, str(job.id), 1))
    job.refresh_from_db()
    return Response(status_body(job))


def _size_refusal(size: int) -> str:
    if size == 0:
        return "The uploaded video is empty. Upload it again."
    limit = settings.UPLOAD_MAX_BYTES
    if size > limit:
        shown = storage.megabytes(limit)
        return f"The video is {size / 1e6:.0f} MB; the limit is {shown} MB. Record a shorter clip."
    return ""


@api_view(["GET", "DELETE"])
def job_detail(request: Request, job_id: UUID) -> Response:
    job = Job.objects.filter(pk=job_id).first()
    if job is None:
        raise Http404
    if request.method == "DELETE":
        # Every object under the job's prefix, then the job and its artifacts (requirement 7).
        try:
            housekeeping.delete_job(job)
        except storage.ERRORS:
            logger.exception("job %s: storage failed while deleting the job", job.id)
            return Response({"error": STORAGE_DOWN}, status=503)
        return Response(status=204)
    return Response(status_body(job))


def _confirm(job: Job, data: dict[str, Any]) -> int:
    index = data.get("candidate_index")
    if type(index) is not int or not 0 <= index < len(job.template_matches):
        raise BadInput("candidate_index must be the index of one of the offered candidates")
    match = job.template_matches[index]
    picked = data.get("template_category")
    if picked is not None and not isinstance(picked, str):
        raise BadInput("template_category must be a string")
    if match["match"] == "unique":
        if picked not in (None, match["template_category"]):
            raise BadInput(f"this candidate matches the template {match['template_category']}")
        category = match["template_category"]
    else:
        offered = {option["category"] for option in match["options"]} | {"none"}
        if picked not in offered:
            raise BadInput(f"template_category must be one of {sorted(offered)}")
        category = picked
    job.template_category = category
    job.confirmed_candidate = index
    if job.latest(Kind.USER_INVENTORY) is None:
        # The first ideation round always has its input, even when the user declared nothing.
        job.add_artifact(Kind.USER_INVENTORY, {"extras": [], "tools": [], "constraints": []})
    job.to_tearing_down()
    return 2


def _inventory(job: Job, data: dict[str, Any]) -> None:
    limit = settings.MAX_INVENTORY_VERSIONS
    if job.artifacts.filter(kind=Kind.USER_INVENTORY).count() >= limit:
        raise Conflict(f"a job takes at most {limit} inventory versions; this one has them all")
    job.add_artifact(Kind.USER_INVENTORY, data)


MODEL_TEXT_LENGTH = (3, 80)


def _identify(job: Job, data: dict[str, Any]) -> int:
    """The user typed the model from the label: add it as candidate 0 and run the Researcher again.

    The Detector's frames and OCR stay as they were, so only the Researcher reruns (identify-by-label, 3).
    """
    text = data.get("model_text")
    if set(data) != {"model_text"} or not isinstance(text, str):
        raise BadInput('the body must be exactly {"model_text": a string}')
    text = text.strip()
    low, high = MODEL_TEXT_LENGTH
    if not low <= len(text) <= high:
        raise BadInput(f"model_text must have {low} to {high} characters")
    if not text.isprintable() or not any(char.isalnum() for char in text):
        raise BadInput("model_text must be printable text with a letter or a digit in it")
    limit = settings.MAX_IDENTIFICATIONS
    if job.artifacts.filter(kind=Kind.USER_IDENTIFICATION).count() >= limit:
        raise Conflict(f"a job takes at most {limit} typed models; this one has them all")
    detection = job.latest(Kind.DETECTION_RESULT)
    if detection is None:
        raise Conflict("the job has no detection to add the model to")
    job.add_artifact(Kind.USER_IDENTIFICATION, {"model_text": text})
    job.add_artifact(Kind.DETECTION_RESULT, label.with_typed_candidate(detection.payload, text))
    job.to_researching()
    return 4


def _choose(job: Job, data: dict[str, Any]) -> int:
    ideas = job.latest(Kind.BUILD_IDEAS)
    offered = ideas.payload["ideas"] if ideas else []
    idea = next((idea for idea in offered if idea["idea_id"] == data.get("idea_id")), None)
    if ideas is None or idea is None:
        raise BadInput("idea_id must name one of the ideas of the latest round")
    chosen = {"idea": idea, "chosen_in_round": ideas.payload["round"]}
    if "user_notes" in data:
        chosen["user_notes"] = data["user_notes"]
    job.add_artifact(Kind.CHOSEN_BUILD, chosen)
    job.to_writing_manual()
    return 3


# endpoint: (the pause states that accept it, its handler). A handler returns the segment to start, if any.
PauseHandler = Callable[[Job, dict[str, Any]], int | None]
PAUSE_ENDPOINTS: dict[str, tuple[frozenset[State], PauseHandler]] = {
    "/confirm": (frozenset({State.AWAITING_PRODUCT_CONFIRM}), _confirm),
    "/inventory": (frozenset({State.AWAITING_PRODUCT_CONFIRM, State.AWAITING_BUILD_CHOICE}), _inventory),
    "/choose": (frozenset({State.AWAITING_BUILD_CHOICE}), _choose),
    "/identify": (frozenset({State.AWAITING_PRODUCT_CONFIRM}), _identify),
}


@api_view(["POST"])
def pause_action(request: Request, job_id: UUID, action: str) -> Response:
    """The pause endpoints: the only way a job leaves a pause state (requirement 6).

    The state transition is committed before the answer goes out, so a client may post the next input as soon
    as this call returns (requirement 14).
    """
    endpoint = f"/{action}"
    if endpoint not in PAUSE_ENDPOINTS:
        raise Http404
    states, handler = PAUSE_ENDPOINTS[endpoint]
    data = request.data
    if not isinstance(data, dict):
        return Response({"error": "the body must be a JSON object"}, status=400)
    with transaction.atomic():
        job = Job.objects.select_for_update().filter(pk=job_id).first()
        if job is None:
            raise Http404
        if job.status not in states:
            return Response(
                {"error": f"{endpoint} is not accepted while the job is {job.status}"}, status=409
            )
        if job.replay and {"endpoint": endpoint, "body": data} not in demo.recorded_inputs():
            return Response({"error": RECORDED_PATH}, status=400)
        try:
            segment = handler(job, data)
        except (BadInput, ContractError) as exc:
            return Response({"error": str(exc)}, status=400)
        except Conflict as exc:
            return Response({"error": str(exc)}, status=409)
        job.save()
        if segment:
            transaction.on_commit(partial(start_segment, str(job.id), segment))
    job.refresh_from_db()
    return Response(status_body(job))


# HEAD is allowed because AR viewers and link checkers may probe a model URL before they fetch it.
@api_view(["GET", "HEAD"])
def demo_model_file(request: Request, name: str) -> FileResponse:
    """One file of the baked demo model: the GLB, the exploded GLB or USDZ, the thumbnail, the manifest."""
    path = demo.model_dir() / name
    # `name` is one path segment, and must be a file that is really in the folder: no traversal.
    if name not in {entry.name for entry in demo.model_dir().iterdir() if entry.is_file()}:
        raise Http404
    return FileResponse(path.open("rb"), content_type=model_files.CONTENT_TYPES.get(path.suffix))
