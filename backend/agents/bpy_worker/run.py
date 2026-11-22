"""The bpy worker stage: a ScenePlan in, the model files in storage and a ModelManifest out.

docs/kiro-inputs/bpy-worker.md ("Runner contract") and blender/README.md. The stage itself never imports
Blender: it fills an input folder, has a runner (runners.py) start `blender/worker.py` on it, and stores what
the worker wrote.

- A replay job (the demo) runs nothing and stores nothing: it gets the manifest baked beside the files in
  fixtures/demo/model/, which `GET /api/demo/model/<name>` serves (modeler requirement 5: the demo never
  waits on generation).
- Any other job needs a runner (BLENDER_RUNNER). Its files go under `jobs/<job id>/model/`, so deleting the
  job removes them, and the manifest's `*_key` values become those keys; the status document signs a URL
  for each.

The dimension table is the one the Modeler read, found the same way (agents/modeler/run.py): the worker checks
the plan against the envelope the plan was written for.
"""

import json
import logging
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from django.conf import settings

from agents.modeler.run import dimension_table
from agents.tools.model_files import CONTENT_TYPES, FOLDER, key_fields
from jobs import demo, storage
from jobs.models import Job, Kind
from jobs.validation import validate

from . import runners
from .errors import WorkerFailed

logger = logging.getLogger(__name__)

# How much of the worker's own error text reaches Job.error, and how much of it the log.
REPORT_LIMIT = 300
LOGGED_REPORT = 4000
# What looks like an absolute path in that text: a slash that begins a word, or a drive letter, up to the next
# space, quote, comma or closing bracket. blender/worker.py writes one into two of its messages: the assets
# folder ("no asset or placeholder named ... in <folder>") and the file of an OSError it wraps ("the inputs
# cannot be read as a plan: ...").
ABSOLUTE_PATH = re.compile(r"""(?<![\w.:/<])/[^\s'"),;]+|\b[A-Za-z]:\\[^\s'"),;]+""")
# A ScenePlan part id, as the worker echoes it in `part`.
PART_ID = re.compile(r"[A-Za-z0-9_]{1,63}")

# The worker's input files (blender/README.md), by the artifact each one is.
INPUT_FILES = {
    Kind.SCENE_PLAN: "scene_plan.json",
    Kind.STEP_GRAPH: "step_graph.json",
    Kind.VERIFIED_PRODUCT: "verified_product.json",
}


def run(job: Job, inputs: dict[str, Any]) -> dict[str, Any]:
    if job.replay:
        return {Kind.MODEL_MANIFEST: demo.recorded_output(Kind.MODEL_MANIFEST)}
    runner = runners.pick()
    _, dimensions = dimension_table(inputs[Kind.PARTS_LIST])
    work = work_folder(runner.work_root, job, inputs, dimensions)
    try:
        in_dir, out_dir = work / "in", work / "out"
        code = runner.start(in_dir, out_dir, f"ewaste-blender-{job.id}", settings.BLENDER_TIMEOUT_SECONDS)
        if code != 0:
            raise failure(code, out_dir)
        manifest = store(storage.job_prefix(job.id) + FOLDER, out_dir)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {Kind.MODEL_MANIFEST: manifest}


def work_folder(root: Path, job: Job, inputs: dict[str, Any], dimensions: dict[str, Any] | None) -> Path:
    """A new folder for one run: `in/` with the worker's inputs and an empty `out/`.

    A fault of the file system (no space, no permission) is told in a fixed sentence: its own text holds an
    absolute path of this server, and the error becomes Job.error. The text goes to the log.
    """
    work = None
    try:
        work = Path(tempfile.mkdtemp(prefix=f"blender-{job.id}-", dir=root))
        (work / "in").mkdir()
        (work / "out").mkdir()
        write_inputs(work / "in", inputs, dimensions)
    except OSError as error:
        logger.exception("job %s: the worker's folders could not be made or filled", job.id)
        if work is not None:
            shutil.rmtree(work, ignore_errors=True)
        raise WorkerFailed("The Blender worker's work folder could not be prepared.") from error
    return work


def write_inputs(in_dir: Path, inputs: dict[str, Any], dimensions: dict[str, Any] | None) -> None:
    """The three artifacts under the names the worker reads, and the dimension table when there is one."""
    for kind, name in INPUT_FILES.items():
        (in_dir / name).write_text(json.dumps(inputs[kind]), encoding="utf-8")
    if dimensions is not None:
        (in_dir / "dimensions.json").write_text(json.dumps(dimensions), encoding="utf-8")


def failure(code: int, out_dir: Path) -> WorkerFailed:
    """What a non-zero exit means: the worker's own report when it left one, else the exit code.

    The report's text becomes part of Job.error, so it is cut to REPORT_LIMIT characters and loses whatever
    looks like an absolute path; all of it goes to the log. A `part` that is not a plain id is dropped.
    """
    try:
        report = json.loads((out_dir / "error.json").read_text(encoding="utf-8"))
        text, part = str(report["error"]), report.get("part")
    except (OSError, ValueError, KeyError, TypeError):
        return WorkerFailed(f"The Blender worker stopped with exit code {code} and left no error report.")
    logger.error("the Blender worker's error report: %s (part %r)", text[:LOGGED_REPORT], part)
    text = ABSOLUTE_PATH.sub("<path>", text)
    if len(text) > REPORT_LIMIT:
        text = text[:REPORT_LIMIT].rstrip() + "…"
    if not isinstance(part, str) or not PART_ID.fullmatch(part):
        return WorkerFailed(f"The 3D model could not be built: {text}")
    return WorkerFailed(f"The 3D model could not be built: {text} (part {part})", part)


def store(folder: str, out_dir: Path) -> dict[str, Any]:
    """Upload the files the worker's manifest names to `folder`, and return the manifest naming their keys.

    Nothing is uploaded unless the manifest is a valid ModelManifest and every file it names is a file of
    `out_dir` itself. When the uploads stop part-way, whatever stops them, the files stored so far are removed
    again. A failed upload is told in plain words: botocore's own text names the endpoint URL.
    """
    try:
        manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        logger.exception("the worker's manifest.json could not be read")
        raise WorkerFailed("The Blender worker finished without a readable manifest.") from error
    validate(Kind.MODEL_MANIFEST, manifest)
    fields = key_fields(manifest)
    for field in fields:
        name = manifest[field]
        if Path(name).name != name or not (out_dir / name).is_file() or (out_dir / name).is_symlink():
            # The name is the worker's text, and may be a path: the user is told the field, the log the name.
            logger.error("the worker's manifest names a file it did not write: %s = %r", field, name)
            raise WorkerFailed(f"The Blender worker's manifest names a file it did not write ({field}).")
    tried: list[str] = []
    try:
        for field in fields:
            path = out_dir / manifest[field]
            content_type = CONTENT_TYPES.get(path.suffix, "application/octet-stream")
            body = read_output(path)
            tried.append(folder + path.name)
            storage.put(folder + path.name, body, content_type)
            manifest[field] = folder + path.name
    except BaseException as error:
        # No manifest will name these files, so they go again: after a failed PUT, and after the soft time
        # limit, which arrives as an exception between or inside two uploads.
        take_back(tried)
        if isinstance(error, storage.ERRORS):
            logger.exception("the model files could not be stored under %s", folder)
            raise storage.StorageError("The 3D model files could not be stored. Try again.") from error
        raise
    return manifest


def read_output(path: Path) -> bytes:
    """One file the worker wrote. A read that fails is told without the path the system's text holds."""
    try:
        return path.read_bytes()
    except OSError as error:
        logger.exception("the worker's output file %s could not be read", path.name)
        raise WorkerFailed("A file the Blender worker wrote could not be read.") from error


def take_back(keys: list[str]) -> None:
    """Remove what a failed run stored, the key whose upload failed included. Best effort: a removal that
    fails is logged and the caller's own error stands; the files then stay until the job is deleted."""
    for key in keys:
        try:
            storage.delete(key)
        except Exception:  # noqa: BLE001 - whatever stops a removal, the first error is the one to report
            logger.exception("could not remove %s after the failed upload", key)
