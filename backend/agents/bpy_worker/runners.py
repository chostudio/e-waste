"""How the bpy worker stage starts Blender: one runner per value of BLENDER_RUNNER.

docs/kiro-inputs/bpy-worker.md, "Runner contract". A runner gets the input folder the stage filled and an
empty output folder, runs `worker.py -- <in_dir> <out_dir>` there and returns the worker's exit code. It
raises WorkerFailed when the worker could not be started or did not finish in time.

  local   BLENDER_COMMAND as a subprocess of this process: a checkout with Blender or the bpy wheel
  podman  one container from BLENDER_IMAGE through the Podman socket, sharing the BLENDER_WORK_VOLUME volume
          with this process (deploy/vm/quadlet/worker-modeling.container). Never run against Podman: see
          podman.py
"""

import logging
import os
import shlex
import signal
import subprocess
import tempfile
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from django.conf import settings

from . import podman
from .errors import NoRunner, WorkerFailed, overran

logger = logging.getLogger(__name__)

# Where the Quadlet unit mounts the shared volume in the modeling worker. The runner mounts it at the same
# path in the Blender container.
PODMAN_WORK_DIR = "/work/models"
# Podman's own limit on the container, a little past the stage's: it only acts when this process died before
# it could remove the container.
PODMAN_BACKSTOP_SECONDS = 60
LOG_TAIL_BYTES = 4000
# All that the `local` runner's subprocess gets of this process's environment: what finding and running
# Blender or `uv run` takes (the locale, uv's and Blender's own settings, the worker's asset folder).
ENVIRONMENT_NAMES = frozenset({"PATH", "HOME", "TMPDIR", "LANG", "WORKER_ASSETS"})
ENVIRONMENT_PREFIXES = ("LC_", "UV_", "BLENDER_")

# (in_dir, out_dir, a name for the run, the time limit in seconds) -> the worker's exit code
Start = Callable[[Path, Path, str, int], int]


@dataclass(frozen=True)
class Runner:
    start: Start
    # The folder in which the stage makes each run's own folder.
    work_root: Path


def pick() -> Runner:
    """The runner that BLENDER_RUNNER names. NoRunner says why there is none."""
    name = settings.BLENDER_RUNNER
    if name == "none":
        raise NoRunner(
            "No Blender runner is configured (BLENDER_RUNNER is none), so this job cannot get a 3D model."
        )
    if name == "openshift-job":
        raise NoRunner("The openshift-job Blender runner is not built. BLENDER_RUNNER takes local or podman.")
    # From here on an error names the setting to fix and never its value: the error becomes Job.error, which
    # the user reads, and a path, a host or a volume name of this server is the operator's to see, in the log.
    if name == "local":
        root = Path(settings.BLENDER_WORK_DIR or tempfile.gettempdir())
        if not root.is_dir():
            logger.error("the local runner's work folder %r is not a folder", str(root))
            raise NoRunner(
                "The work folder (BLENDER_WORK_DIR, or the system's temporary folder) is not a folder."
            )
        try:
            command = shlex.split(settings.BLENDER_COMMAND)
        except ValueError as error:
            raise NoRunner(f"BLENDER_COMMAND cannot be read as a command line: {error}.") from error
        return Runner(partial(local, command), root)
    if name == "podman":
        root = _podman_work_root()
        return Runner(partial(in_podman, root), root)
    logger.error("BLENDER_RUNNER is %r, which names no runner", name)
    raise NoRunner("BLENDER_RUNNER names no runner: it must be none, local or podman.")


def worker_environment() -> dict[str, str]:
    """The few variables of this process's environment that the `local` runner's subprocess gets.

    The worker never holds S3 credentials (bpy-worker spec input), and a subprocess would inherit them with
    the database URL and every API key. A list of what may pass holds back a secret under any name; a list of
    names to drop would only hold back the ones somebody thought of.
    """
    return {
        name: value
        for name, value in os.environ.items()
        if name in ENVIRONMENT_NAMES or name.startswith(ENVIRONMENT_PREFIXES)
    }


def local(command: list[str], in_dir: Path, out_dir: Path, name: str, timeout: int) -> int:
    """Run `command` (BLENDER_COMMAND) with the two folders appended, in a process group of its own."""
    command = [*command, str(in_dir), str(out_dir)]
    with ExitStack() as stack:
        try:
            # Blender prints a lot; a file takes it all with no pipe to drain, and is gone when it is closed.
            log = stack.enter_context(tempfile.TemporaryFile())
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=worker_environment(),
                start_new_session=True,
            )
        except OSError as error:
            # The system's text names the executable, or the temporary folders it tried: for the log only.
            logger.error("%s: the Blender command %r could not be started: %s", name, command[0], error)
            raise WorkerFailed("The Blender command (BLENDER_COMMAND) could not be started.") from error
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            # Also on the soft time limit, which arrives as an exception while this waits.
            _stop(process)
        if code != 0:
            log.seek(max(0, log.seek(0, os.SEEK_END) - LOG_TAIL_BYTES))
            tail = log.read().decode(errors="replace")
            logger.error("%s: the Blender command's last output:\n%s", name, tail)
    if code is None:
        raise overran(timeout)
    return code


def _stop(process: subprocess.Popen) -> None:
    """Kill the run's whole process group: `uv run` and Blender start children, and none may live on."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # nothing of the group is left (macOS answers "not permitted" for a group of exited processes)
    process.wait()


def _podman_work_root() -> Path:
    missing = [name for name in ("BLENDER_IMAGE", "BLENDER_WORK_VOLUME") if not getattr(settings, name)]
    if missing:
        raise NoRunner(f"BLENDER_RUNNER is podman, and {' and '.join(missing)} must be set for it.")
    podman.socket_path()
    root = Path(settings.BLENDER_WORK_DIR or PODMAN_WORK_DIR)
    if not root.is_dir():
        logger.error(
            "the podman runner's work folder %r does not exist; the volume %r must be mounted there",
            str(root),
            settings.BLENDER_WORK_VOLUME,
        )
        raise NoRunner(
            "BLENDER_RUNNER is podman, and its work folder (BLENDER_WORK_DIR) does not exist: the volume "
            "named by BLENDER_WORK_VOLUME must be mounted there."
        )
    return root


def in_podman(root: Path, in_dir: Path, out_dir: Path, name: str, timeout: int) -> int:
    """Run the worker in one container from BLENDER_IMAGE and remove the container whatever happens.

    The container mounts the BLENDER_WORK_VOLUME volume at `root`, where this process has it, so the two
    folders are the same paths on both sides. It gets no network and nothing of this process's environment, so
    no credentials, and it runs as this process's user, so each side can read what the other wrote.
    """
    spec = {
        "name": name,
        "image": settings.BLENDER_IMAGE,
        # The image's entrypoint is `blender -b ... --python worker.py -- "$@"`.
        "command": [str(in_dir), str(out_dir)],
        "user": f"{os.getuid()}:{os.getgid()}",
        "volumes": [{"Name": settings.BLENDER_WORK_VOLUME, "Dest": str(root)}],
        "netns": {"nsmode": "none"},
        "timeout": timeout + PODMAN_BACKSTOP_SECONDS,
    }
    podman.remove(name)  # what a run of this job that was killed half-way left under the name
    try:
        container = podman.create(spec)
        podman.start(container)
        return podman.wait(container, timeout, overran(timeout))
    finally:
        # By name, not by the id: when the answer to `create` never arrived, Podman may have made the
        # container all the same, and the name is all this side knows of it.
        try:
            podman.remove(name)
        except WorkerFailed:
            logger.warning("%s: the Blender container could not be removed", name)
