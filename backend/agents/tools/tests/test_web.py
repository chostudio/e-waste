"""The Researcher's tools (researcher requirements 5.5, 6.1, 6.2, 6.5, 9, 10.1, 11)."""

import base64
import json

import pytest
from django.core.cache import cache

from agents import llm
from agents.tools import htmltext, ssrf, web
from agents.tools.records import MissingToolRecord, record_path, write_record

PAGE = """<html><head><title> WD5000AAKX  Datasheet </title><meta property="og:image" content="/img/main.jpg">
<script>var secret = 1;</script></head><body><nav>menu</nav><h1>WD5000AAKX</h1><p>500 GB,   SATA 6Gb/s</p>
<img src="/img/wd5000aakx-label.jpg" alt="label"><img src="/img/sprite.png">
<img src="data:image/gif;base64,xx">
<footer>footer</footer></body></html>"""
DDG = """<a rel="nofollow" href="https://example.com/a" class='result-link'>Title <b>A</b></a>
<td class='result-snippet'>Snippet <b>A</b></td>
<a rel="nofollow" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fb&amp;rut=1"
 class='result-link'>B</a>
<td class='result-snippet'>Snippet B</td>
<a rel="nofollow" href="https://duckduckgo.com/y.js" class='result-link'>ad</a>"""


def bing_wrap(url: str) -> str:
    token = base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")
    return f"https://www.bing.com/ck/a?!&amp;&amp;p=abc&amp;ptn=3&amp;u=a1{token}&amp;ntb=1"


def test_html_becomes_text_title_and_product_image_links__researcher_1_1():
    page = htmltext.read(PAGE, "https://shop.example.com/p/1")
    assert page.title == "WD5000AAKX Datasheet"
    assert page.text == "WD5000AAKX\n500 GB, SATA 6Gb/s"
    assert [url for url, _ in page.images] == [
        "https://shop.example.com/img/main.jpg",
        "https://shop.example.com/img/wd5000aakx-label.jpg",
    ]


def test_duckduckgo_results_are_read_and_its_redirects_unwrapped__researcher_11_2():
    assert web.parse_duckduckgo(DDG) == [
        {"title": "Title A", "url": "https://example.com/a", "snippet": "Snippet A"},
        {"title": "B", "url": "https://example.org/b", "snippet": "Snippet B"},
    ]


def test_bing_results_are_read_and_the_tracking_id_dropped__researcher_11_2():
    html = (
        f'<li class="b_algo" data-id><h2><a href="{bing_wrap("https://example.com/p?msockid=ab12&x=1")}">'
        'WD <strong>X</strong></a></h2><div class="b_caption"><p>About WD</p></div></li>'
    )
    assert web.parse_bing(html) == [
        {"title": "WD X", "url": "https://example.com/p?x=1", "snippet": "About WD"}
    ]


@pytest.fixture
def tools(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    cache.clear()
    return tmp_path


def test_a_replayed_tool_reads_its_record_and_opens_no_connection__researcher_6_1(tools, monkeypatch):
    write_record("search", {"query": "wd"}, {"seeded": True, "results": []})
    monkeypatch.setattr(ssrf, "get", lambda *a, **k: pytest.fail("a replayed tool opened a connection"))
    assert web.search("wd", replay=True)["results"] == []
    # LLM_PROVIDER=replay does the same for a job that is not flagged.
    assert web.search("wd", replay=False)["results"] == []


def test_a_missing_record_names_the_tool_and_the_key__researcher_6_2(tools):
    with pytest.raises(MissingToolRecord, match="tool fetch_page, key"):
        web.fetch_page("https://example.com/", replay=True)


def test_a_live_tool_writes_its_record_only_while_recording__researcher_6_5(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    settings.LLM_RECORD = True
    monkeypatch.setattr(
        web, "_search_keyless", lambda query: [{"title": "t", "url": "https://e.com/", "snippet": "s"}]
    )
    key = llm.tool_identity("search", {"query": "one"})
    web.search("one")
    assert not record_path("search", key).exists()  # LLM_RECORD alone is not enough
    with llm.recording():
        web.search("one")
    assert json.loads(record_path("search", key).read_text()) == {
        "results": [{"title": "t", "url": "https://e.com/", "snippet": "s"}]
    }


def test_a_live_search_is_cached_for_a_week__researcher_11_3(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    calls = []

    def provider(query):
        calls.append(query)
        return [{"title": "t", "url": "https://e.com/", "snippet": ""}]

    monkeypatch.setattr(web, "_search_keyless", provider)
    web.search("same")
    web.search("same")
    assert calls == ["same"]


def test_the_search_provider_is_chosen_by_setting__researcher_11_1(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    settings.SEARCH_PROVIDER = "brave"
    settings.BRAVE_API_KEY = ""
    assert "BRAVE_API_KEY" in web.search("x")["error"]
    seen = {}

    def get(url, **kwargs):
        seen.update(url=url, headers=kwargs["headers"])
        body = {"web": {"results": [{"title": "T", "url": "https://e.com/", "description": "D"}]}}
        return ssrf.Response(url, 200, "application/json", json.dumps(body).encode(), False)

    settings.BRAVE_API_KEY = "k"
    monkeypatch.setattr(ssrf, "get", get)
    assert web.search("y")["results"] == [{"title": "T", "url": "https://e.com/", "snippet": "D"}]
    assert seen["headers"] == {"X-Subscription-Token": "k"} and "q=y" in seen["url"]


def test_duckduckgo_falls_back_to_bing_on_a_challenge__researcher_11_2(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    bing = f'<li class="b_algo"><h2><a href="{bing_wrap("https://e.com/x")}">T</a></h2><p>S</p></li>'

    def get(url, **kwargs):
        if "duckduckgo" in url:
            raise ssrf.FetchFailed("lite.duckduckgo.com answered 202")
        return ssrf.Response(url, 200, "text/html", bing.encode(), False)

    monkeypatch.setattr(ssrf, "get", get)
    assert web.search("q")["results"][0]["url"] == "https://e.com/x"


def test_a_refused_page_is_an_error_record_not_an_exception__researcher_10_1(tools, settings):
    settings.LLM_PROVIDER = "bedrock"
    record = web.fetch_page("http://169.254.169.254/latest/meta-data/")
    assert "not a public address" in record["error"]


def test_ifixit_pages_are_not_fetched__researcher_5_5(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(ssrf, "get", lambda *a, **k: pytest.fail("fetched an iFixit page"))
    for url in ("https://www.ifixit.com/Guide/x/1", "https://ifixit.com/Teardown/y"):
        assert "iFixit content" in web.fetch_page(url)["error"]
        assert "iFixit content" in web.fetch_image(url).record["error"]


def test_a_page_record_holds_text_cut_to_the_limit_and_its_image_links__researcher_1_1(
    tools, settings, monkeypatch
):
    settings.LLM_PROVIDER = "bedrock"
    body = (
        "<html><title>T</title><body><p>" + "word " * 5000 + '</p><img src="/a.jpg"></body></html>'
    ).encode()
    monkeypatch.setattr(
        ssrf, "get", lambda url, **k: ssrf.Response(url + "#final", 200, "text/html", body, False)
    )
    record = web.fetch_page("https://e.com/p")
    assert len(record["text"]) == web.MAX_TEXT
    assert record["images"] == [{"url": "https://e.com/a.jpg", "alt": ""}]
    assert record["final_url"] == "https://e.com/p#final"


def test_a_page_that_is_not_text_is_an_error__researcher_10_1(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(
        ssrf, "get", lambda url, **k: ssrf.Response(url, 200, "application/pdf", b"%PDF", False)
    )
    assert "not text" in web.fetch_page("https://e.com/x.pdf")["error"]


JPEG = b"\xff\xd8\xff\xe0" + b"j" * 6000


@pytest.mark.parametrize(
    ("data", "media_type"),
    [
        (JPEG, "image/jpeg"),
        (b"\x89PNG\r\n\x1a\n" + b"p" * 6000, "image/png"),
        (b"RIFF\0\0\0\0WEBP" + b"w" * 6000, "image/webp"),
    ],
)
def test_an_image_record_holds_type_size_and_hash_never_the_bytes__researcher_6_3(
    tools, settings, monkeypatch, data, media_type
):
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(ssrf, "get", lambda url, **k: ssrf.Response(url, 200, "image/x", data, False))
    fetched = web.fetch_image("https://e.com/i")
    assert fetched.data == data
    assert set(fetched.record) == {"url", "media_type", "sha256", "bytes"}
    assert fetched.record["media_type"] == media_type


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (ssrf.Response("u", 200, "image/gif", b"GIF89a" + b"g" * 6000, False), "not a JPEG, PNG or WebP"),
        (ssrf.Response("u", 200, "image/jpeg", JPEG[:100], False), "too small"),
        (ssrf.Response("u", 200, "image/jpeg", JPEG, True), "larger than"),
    ],
)
def test_an_unusable_image_is_an_error_record__researcher_10_1(
    tools, settings, monkeypatch, response, message
):
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(ssrf, "get", lambda *a, **k: response)
    fetched = web.fetch_image("https://e.com/i")
    assert message in fetched.record["error"] and fetched.data is None


def test_an_fcc_id_is_validated_by_the_page_title__researcher_9_1(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    html = b"<html><title>FCC ID A3LSMG998B Samsung</title></html>"
    monkeypatch.setattr(ssrf, "get", lambda url, **k: ssrf.Response(url, 200, "text/html", html, False))
    assert web.fcc_lookup("a3l-smg998b")["found"] is True
    monkeypatch.setattr(
        ssrf, "get", lambda url, **k: ssrf.Response(url, 200, "text/html", b"<title>Not it</title>", False)
    )
    assert web.fcc_lookup("A3LSMG998B")["found"] is False

    def gone(url, **kwargs):
        raise ssrf.FetchFailed("fccid.io answered 404")

    monkeypatch.setattr(ssrf, "get", gone)
    assert web.fcc_lookup("ZZZZZZZZ") == {"id": "ZZZZZZZZ", "found": False, "title": ""}


def test_a_upc_is_looked_up_on_the_trial_endpoint__researcher_9_2(tools, settings, monkeypatch):
    settings.LLM_PROVIDER = "bedrock"
    body = json.dumps(
        {"items": [{"brand": "Seagate", "title": "Barracuda", "model": "ST3500418AS"}]}
    ).encode()
    seen = []

    def get(url, **kwargs):
        seen.append(url)
        return ssrf.Response(url, 200, "application/json", body, False)

    monkeypatch.setattr(ssrf, "get", get)
    record = web.upc_lookup("7 63649 00123-4")
    assert record == {
        "code": "763649001234",
        "found": True,
        "brand": "Seagate",
        "title": "Barracuda",
        "model": "ST3500418AS",
    }
    assert seen == ["https://api.upcitemdb.com/prod/trial/lookup?upc=763649001234"]
    assert web.upc_lookup("12")["found"] is False and len(seen) == 1  # a code of the wrong length is not sent
