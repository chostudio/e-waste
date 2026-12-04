"""A guarded HTTP GET for the Researcher's tools (researcher requirement 5; tech.md).

Everything here is standard library, so the guard has no network client to configure wrong. What it enforces:

- only http and https, on the ports 80 and 443, with no user name or password in the URL and a host name;
- every address the host resolves to must be public (`ipaddress` says `is_global`): loopback, private,
  link-local (so the cloud metadata address 169.254.169.254), carrier-grade NAT, multicast and reserved
  addresses are refused, IPv4-mapped IPv6 addresses are judged as the IPv4 address they wrap, and one bad
  address among several refuses the host;
- the connection goes to the address that was checked, not to a second lookup of the name (no DNS rebinding),
  and the TLS name check still uses the host name;
- every redirect is checked from the start, at most MAX_REDIRECTS of them;
- the body is read in chunks and stops at `max_bytes`; the whole request has a deadline.

shortcut: the checks cover the address a connection goes to. A proxy in the environment is not used (the
connection is direct), so a deployment that forces egress through a proxy needs its own rule there.
"""

import http.client
import ipaddress
import socket
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

PORTS = {"http": 80, "https": 443}
MAX_REDIRECTS = 3
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Safari/605.1.15"
)
CHUNK = 16 * 1024
REDIRECTS = {301, 302, 303, 307, 308}
# Host names that never name a public site, whatever they resolve to.
LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home", ".corp", ".intranet")

Resolver = Callable[[str, int], list[str]]


class Refused(ValueError):
    """The guard did not allow this request."""


class FetchFailed(RuntimeError):
    """The request was allowed but did not give a usable answer (status, size, time, connection)."""


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    content_type: str
    body: bytes
    truncated: bool


def is_public(address: str) -> bool:
    """Whether a connection to this IP address stays on the public internet."""
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def system_resolver(host: str, port: int) -> list[str]:
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise FetchFailed(f"the host {host} did not resolve") from error
    return [str(info[4][0]) for info in found]


def check_url(url: str) -> tuple[str, str, int]:
    """(scheme, host, port) of a URL the guard accepts. Raises Refused before any lookup is made."""
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in PORTS:
        raise Refused(f"only http and https are fetched, not {scheme or 'a relative URL'!r}")
    if parts.username is not None or parts.password is not None:
        raise Refused("a URL with a user name or password is not fetched")
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise Refused("the URL has no host")
    try:
        port = parts.port or PORTS[scheme]
    except ValueError as error:
        raise Refused("the URL's port is not a number") from error
    if port != PORTS[scheme]:
        raise Refused(f"port {port} is not fetched; only {PORTS[scheme]} for {scheme}")
    if host == "localhost" or host.endswith(LOCAL_SUFFIXES) or "." not in host and ":" not in host:
        raise Refused(f"{host} is not a public host name")
    return scheme, host, port


def resolve_public(host: str, port: int, resolver: Resolver = system_resolver) -> str:
    """The address to connect to: the first one, after every address of the host passed the check."""
    try:
        addresses = [str(ipaddress.ip_address(host))]  # an address written as the host
    except ValueError:
        addresses = resolver(host, port)
    if not addresses:
        raise FetchFailed(f"the host {host} did not resolve")
    for address in addresses:
        if not is_public(address):
            raise Refused(f"{host} resolves to {address}, which is not a public address")
    return addresses[0]


class _Pinned(http.client.HTTPConnection):
    """Connects to one checked address, and for https checks the certificate against the host name."""

    def __init__(self, host: str, address: str, port: int, timeout: float, tls: bool) -> None:
        super().__init__(host, port, timeout=timeout)
        self.address, self.tls = address, tls

    def connect(self) -> None:
        sock = socket.create_connection((self.address, self.port), self.timeout)
        if self.tls:
            context = ssl.create_default_context()
            sock = context.wrap_socket(sock, server_hostname=self.host)
        self.sock = sock


def get(
    url: str,
    *,
    max_bytes: int,
    timeout: float = 10.0,
    accept: str = "*/*",
    headers: dict[str, str] | None = None,
    resolver: Resolver = system_resolver,
    connect: Callable[..., http.client.HTTPConnection] = _Pinned,
) -> Response:
    """GET `url` through the guard. A body longer than `max_bytes` is cut there (`truncated`)."""
    deadline = time.monotonic() + timeout
    for _ in range(MAX_REDIRECTS + 1):
        scheme, host, port = check_url(url)
        address = resolve_public(host, port, resolver)
        left = deadline - time.monotonic()
        if left <= 0:
            raise FetchFailed(f"{host} took longer than {timeout:g} seconds")
        conn = connect(host, address, port, left, scheme == "https")
        try:
            path = urlsplit(url)
            target = (path.path or "/") + (f"?{path.query}" if path.query else "")
            sent = {"User-Agent": USER_AGENT, "Accept": accept, "Accept-Encoding": "identity"}
            conn.request("GET", target, headers=sent | (headers or {}))
            response = conn.getresponse()
            if response.status in REDIRECTS:
                location = response.getheader("Location")
                if not location:
                    raise FetchFailed(f"{host} sent a redirect with no Location")
                url = urljoin(url, location)
                continue
            if response.status != 200:
                raise FetchFailed(f"{host} answered {response.status}")
            body = bytearray()
            while len(body) <= max_bytes:
                if time.monotonic() > deadline:
                    raise FetchFailed(f"{host} took longer than {timeout:g} seconds")
                chunk = response.read(min(CHUNK, max_bytes + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            content_type = (response.getheader("Content-Type") or "").split(";")[0].strip().lower()
            return Response(
                url, response.status, content_type, bytes(body[:max_bytes]), len(body) > max_bytes
            )
        except (OSError, http.client.HTTPException) as error:
            raise FetchFailed(f"{host}: {error}") from error
        finally:
            conn.close()
    raise FetchFailed(f"more than {MAX_REDIRECTS} redirects")
