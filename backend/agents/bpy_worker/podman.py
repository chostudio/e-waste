"""The four calls of Podman's REST API that the podman runner makes, over the unix socket in CONTAINER_HOST.

Standard library only: the app image holds neither the podman binary nor a Podman client package, and the
judges' VM gives the modeling worker just the socket (deploy/vm/quadlet/worker-modeling.container).

Not run against Podman yet: the tests answer these calls from a fake server on a unix socket, so they prove
what is sent and how each answer is read, not that Podman accepts it. The paths, the request body (a
SpecGenerator) and the answers were read, on 2026-11-22, from Podman's published API description and from its
v5.4 source: create answers 201 with `{"Id": ...}`, start 204, wait 200 with the exit code as text, and
remove 200 or 204, or 404 for a container that is not there.
"""

import http.client
import json
import logging
import socket
from typing import Any

from django.conf import settings

from .errors import NoRunner, WorkerFailed

logger = logging.getLogger(__name__)

# Podman 5.4 takes libpod paths of every version from 4.0.0 up to its own (version/version.go, MinimalAPI).
API = "/v4.0.0/libpod"
# create, start and remove answer at once; only `wait` lasts as long as the run.
CALL_SECONDS = 30


class _UnixConnection(http.client.HTTPConnection):
    """HTTP over a unix socket, which http.client does not offer by itself."""

    def __init__(self, path: str, timeout: float) -> None:
        super().__init__("podman", timeout=timeout)
        self.path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def socket_path() -> str:
    host = settings.CONTAINER_HOST
    if not host.startswith("unix:///"):
        # The setting is named in the error; its value, a host of this deployment, only in the log.
        logger.error("CONTAINER_HOST is %r, and the podman runner needs a unix:// socket path", host)
        raise NoRunner("CONTAINER_HOST must be a unix:// socket path for the podman runner.")
    return host.removeprefix("unix://")


def _call(
    method: str,
    path: str,
    body: Any = None,
    *,
    timeout: float | None = None,
    late: WorkerFailed | None = None,
) -> tuple[int, bytes]:
    """One request; (status, body). `late` is what to raise when no answer comes within `timeout`, which
    is CALL_SECONDS unless the call says otherwise."""
    connection = _UnixConnection(socket_path(), CALL_SECONDS if timeout is None else timeout)
    try:
        if body is None:
            connection.request(method, API + path)
        else:
            connection.request(method, API + path, json.dumps(body), {"Content-Type": "application/json"})
        answer = connection.getresponse()
        return answer.status, answer.read()
    except TimeoutError:
        raise late or WorkerFailed("Podman did not answer in time, so Blender was not run.") from None
    except (OSError, http.client.HTTPException) as error:
        # Job.error is shown to the user: the socket path and the system's own text stay in the log.
        raise WorkerFailed("Podman could not be reached, so Blender was not run.") from error
    finally:
        connection.close()


def _refusal(action: str, status: int, body: bytes) -> WorkerFailed:
    """The error for an answer that is not the one the call expects.

    Job.error is shown to the user, and Podman's own text names the image, its registry, paths of the host:
    the error says which call failed and with which HTTP status, and Podman's text goes to the log.
    """
    try:
        said = str(json.loads(body)["message"])
    except (ValueError, KeyError, TypeError):
        said = body.decode(errors="replace").strip()
    logger.error("Podman could not %s the Blender container (HTTP %s): %s", action, status, said[:2000])
    return WorkerFailed(f"Podman could not {action} the Blender container (HTTP {status}).")


def create(spec: dict[str, Any]) -> str:
    """Create a container from a SpecGenerator and return its id."""
    status, body = _call("POST", "/containers/create", spec)
    if status != 201:
        raise _refusal("create", status, body)
    try:
        return str(json.loads(body)["Id"])
    except (ValueError, KeyError, TypeError):
        raise _refusal("read the id of", status, body) from None


def start(container: str) -> None:
    status, body = _call("POST", f"/containers/{container}/start")
    if status != 204:
        raise _refusal("start", status, body)


def wait(container: str, seconds: int, late: WorkerFailed) -> int:
    """The container's exit code; `late` is raised when it has not exited after `seconds`."""
    status, body = _call("POST", f"/containers/{container}/wait?condition=exited", timeout=seconds, late=late)
    if status != 200:
        raise _refusal("wait for", status, body)
    try:
        return int(body.decode().strip().strip('"'))
    except ValueError:
        raise _refusal("read the exit code of", status, body) from None


def remove(container: str) -> None:
    """Remove a container by id or name, killing it when it still runs. One that is not there is fine."""
    status, body = _call("DELETE", f"/containers/{container}?force=true")
    if status not in (200, 204, 404):
        raise _refusal("remove", status, body)
