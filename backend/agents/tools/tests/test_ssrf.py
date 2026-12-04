"""The guarded fetch (researcher requirement 5 and its SSRF property)."""

import http.client
import ipaddress
from typing import Any

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from agents.tools import ssrf

BLOCKED_V4 = [
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "100.64.0.0/10",
]


def addresses_in(cidr: str) -> st.SearchStrategy[str]:
    network = ipaddress.ip_network(cidr)
    return st.integers(0, network.num_addresses - 1).map(lambda offset: str(network[offset]))


blocked_v4 = st.one_of(*(addresses_in(cidr) for cidr in BLOCKED_V4))


@given(blocked_v4)
@example("169.254.169.254")
def test_every_private_loopback_and_link_local_address_is_refused__researcher_5_2(address):
    assert not ssrf.is_public(address)
    assert not ssrf.is_public("::ffff:" + address)  # the same address written as IPv6
    with pytest.raises(ssrf.Refused):
        ssrf.resolve_public("some.example.com", 443, lambda host, port: [address])


@pytest.mark.parametrize("address", ["::1", "fe80::1", "fc00::1", "fd00:ec2::254", "::", "ff02::1"])
def test_ipv6_loopback_link_local_unique_local_and_multicast_are_refused__researcher_5_2(address):
    assert not ssrf.is_public(address)


@pytest.mark.parametrize("address", ["8.8.8.8", "93.184.216.34", "2606:4700:4700::1111"])
def test_a_public_address_is_allowed__researcher_5_2(address):
    assert ssrf.is_public(address)


def test_one_bad_address_among_several_refuses_the_host__researcher_5_2():
    with pytest.raises(ssrf.Refused, match="169.254.169.254"):
        ssrf.resolve_public("rebind.example.com", 80, lambda host, port: ["93.184.216.34", "169.254.169.254"])


def test_an_address_written_as_the_host_is_checked_without_a_lookup__researcher_5_2():
    def no_lookup(host: str, port: int) -> list[str]:
        raise AssertionError("an IP literal needs no DNS")

    with pytest.raises(ssrf.Refused):
        ssrf.resolve_public("127.0.0.1", 80, no_lookup)
    assert ssrf.resolve_public("93.184.216.34", 80, no_lookup) == "93.184.216.34"


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/x",
        "gopher://example.com/",
        "//example.com/x",
        "http://user:pass@example.com/",
        "http://example.com:8080/",
        "https://example.com:22/",
        "http://localhost/",
        "http://printer.local/",
        "http://metadata.internal/",
        "http://intranet/",
        "http:///nohost",
    ],
)
def test_a_url_outside_the_allow_list_is_refused__researcher_5_1(url):
    with pytest.raises(ssrf.Refused):
        ssrf.check_url(url)


def test_http_and_https_on_their_own_ports_are_accepted__researcher_5_1():
    assert ssrf.check_url("https://Example.com/a?b=1") == ("https", "example.com", 443)
    assert ssrf.check_url("http://example.com:80/") == ("http", "example.com", 80)


class FakeConnection(http.client.HTTPConnection):
    """Answers from a script of (status, headers, body) per request, and keeps what it was asked."""

    script: list[tuple[int, dict[str, str], bytes]] = []
    asked: list[tuple[str, str, str]] = []

    def __init__(self, host: str, address: str, port: int, timeout: float, tls: bool) -> None:
        super().__init__(host, port, timeout=timeout)
        self.address = address
        self.tls = tls

    def request(self, method: str, url: str, *args: Any, **kwargs: Any) -> None:  # type: ignore[override]
        FakeConnection.asked.append((self.host, self.address, url))

    def getresponse(self) -> Any:  # type: ignore[override]
        status, headers, body = FakeConnection.script.pop(0)
        chunks = [body]

        class Response:
            def __init__(self) -> None:
                self.status = status

            def getheader(self, name: str, default: str | None = None) -> str | None:
                return headers.get(name, default)

            def read(self, size: int) -> bytes:
                data = chunks[0][:size]
                chunks[0] = chunks[0][size:]
                return data

        return Response()

    def close(self) -> None:
        pass


@pytest.fixture
def script():
    FakeConnection.script, FakeConnection.asked = [], []
    return FakeConnection


def fetch(url: str, resolver, **kwargs: Any) -> ssrf.Response:
    return ssrf.get(
        url, max_bytes=kwargs.pop("max_bytes", 1000), resolver=resolver, connect=FakeConnection, **kwargs
    )


def test_the_connection_goes_to_the_address_that_was_checked__researcher_5_3(script):
    script.script = [(200, {"Content-Type": "text/html; charset=utf-8"}, b"<p>hi</p>")]
    answer = fetch("https://example.com/a?q=1", lambda host, port: ["93.184.216.34"])
    assert (answer.status, answer.content_type, answer.body) == (200, "text/html", b"<p>hi</p>")
    assert script.asked == [("example.com", "93.184.216.34", "/a?q=1")]


def test_a_redirect_to_a_private_address_is_refused__researcher_5_3(script):
    script.script = [(302, {"Location": "http://metadata.example.org/latest"}, b"")]
    names = {"example.com": ["93.184.216.34"], "metadata.example.org": ["169.254.169.254"]}
    with pytest.raises(ssrf.Refused, match="169.254.169.254"):
        fetch("https://example.com/", lambda host, port: names[host])
    assert [item[1] for item in script.asked] == ["93.184.216.34"]  # the second host was never connected to


def test_a_redirect_to_a_file_url_is_refused__researcher_5_3(script):
    script.script = [(301, {"Location": "file:///etc/passwd"}, b"")]
    with pytest.raises(ssrf.Refused):
        fetch("https://example.com/", lambda host, port: ["93.184.216.34"])


def test_a_relative_redirect_is_followed_and_at_most_three_are__researcher_5_3(script):
    script.script = [(302, {"Location": "/b"}, b""), (200, {"Content-Type": "text/plain"}, b"ok")]
    assert fetch("https://example.com/a", lambda host, port: ["93.184.216.34"]).body == b"ok"
    script.script = [(302, {"Location": "/again"}, b"")] * 5
    with pytest.raises(ssrf.FetchFailed, match="redirects"):
        fetch("https://example.com/a", lambda host, port: ["93.184.216.34"])


def test_a_body_stops_at_the_size_limit__researcher_5_4(script):
    script.script = [(200, {"Content-Type": "text/plain"}, b"x" * 5000)]
    answer = fetch("https://example.com/", lambda host, port: ["93.184.216.34"], max_bytes=1000)
    assert (len(answer.body), answer.truncated) == (1000, True)


def test_a_slow_host_is_given_up_on__researcher_5_4(script, monkeypatch):
    script.script = [(200, {}, b"x" * 5000)]
    ticks = iter([0.0, 0.0, 0.0, 99.0, 99.0])
    monkeypatch.setattr(ssrf.time, "monotonic", lambda: next(ticks))
    with pytest.raises(ssrf.FetchFailed, match="took longer"):
        fetch("https://example.com/", lambda host, port: ["93.184.216.34"], timeout=5, max_bytes=100000)


def test_a_status_other_than_200_is_a_failure__researcher_10_1(script):
    script.script = [(404, {}, b"")]
    with pytest.raises(ssrf.FetchFailed, match="404"):
        fetch("https://example.com/", lambda host, port: ["93.184.216.34"])
