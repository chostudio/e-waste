"""What the Researcher searches and fetches (researcher requirements 1.1, 2)."""

from hypothesis import given
from hypothesis import strategies as st

from agents.researcher import plan

WD = {
    "brand": "Western Digital",
    "model": "WD5000AAKX",
    "category": "3.5in SATA hard drive",
    "evidence": ["x"],
}

words = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789 -", min_size=1, max_size=12).filter(str.strip)
candidates = st.fixed_dictionaries(
    {"category": words, "evidence": st.just(["x"])},
    optional={"brand": st.none() | words, "model": st.none() | words | st.just("WD5??0AAKX")},
)
urls = st.builds(
    lambda host, path: f"https://{host}.com/{path}",
    st.sampled_from(["a", "b", "wd", "shop"]),
    st.text("abc", max_size=3),
)
results = st.lists(
    st.fixed_dictionaries({"url": urls, "title": words, "snippet": st.just("") | words}), max_size=30
)


@given(candidates)
def test_a_candidate_gets_at_most_six_distinct_searches__researcher_2_1(candidate):
    found = plan.queries(candidate)
    assert 1 <= len(found) <= plan.MAX_SEARCHES == 6
    assert len(set(found)) == len(found)


def test_a_readable_model_is_searched_by_name_site_and_datasheet__researcher_1_1():
    assert plan.queries(WD) == [
        "Western Digital WD5000AAKX",
        "WD5000AAKX site:westerndigital.com",
        "WD5000AAKX specifications datasheet",
        "Western Digital WD5000AAKX 3.5in SATA hard drive photos",
    ]


def test_an_unreadable_character_is_never_searched_as_text__researcher_1_1():
    unreadable = WD | {"model": "WD5?00AAKX"}
    assert not any("?" in query for query in plan.queries(unreadable))


def test_no_model_searches_the_brand_and_category__researcher_1_1():
    assert (
        plan.queries({"brand": None, "model": None, "category": "USB wall charger", "evidence": ["x"]})[0]
        == "USB wall charger"
    )


@given(candidates, results, st.lists(urls, max_size=5))
def test_the_page_picks_stay_within_the_budget_and_skip_taken_urls__researcher_2_2__2_4(
    candidate, found, taken
):
    picked = plan.pick_pages(found, candidate, plan.MAX_FETCHES, taken)
    assert len(picked) <= plan.MAX_FETCHES == 4
    assert len(set(picked)) == len(picked)
    assert not set(picked) & set(taken)


@given(st.integers(0, 30), st.integers(0, 30))
def test_the_budget_allows_exactly_six_searches_and_four_fetches__researcher_2_1__2_2(searches, fetches):
    budget = plan.Budget()
    done_searches = sum(budget.take("search") for _ in range(searches))
    done_fetches = sum(budget.take("fetch_page") for _ in range(fetches))
    assert (done_searches, done_fetches) == (min(searches, 6), min(fetches, 4))


def test_the_manufacturer_page_and_the_model_in_the_snippet_rank_first__researcher_1_1():
    shop = {"url": "https://shop.example.com/x", "title": "WD5000AAKX 500GB", "snippet": "buy"}
    maker = {"url": "https://www.westerndigital.com/products/wd5000aakx", "title": "Drive", "snippet": ""}
    amazon = {"url": "https://www.amazon.com/dp/1", "title": "WD5000AAKX", "snippet": "x"}
    assert plan.pick_pages([amazon, shop, maker], WD, 3) == [maker["url"], shop["url"], amazon["url"]]
    assert plan.is_brand_host(maker["url"], "Western Digital")
    assert plan.is_brand_host("https://www.seagate.com/x", "Seagate")
    assert not plan.is_brand_host("https://seagate.example.net/x", "WD")


def test_one_page_per_host_comes_before_a_second_from_the_same_host__researcher_2_2():
    same = [{"url": f"https://shop.com/{n}", "title": "WD5000AAKX", "snippet": "x"} for n in range(3)]
    other = {"url": "https://other.com/p", "title": "WD5000AAKX", "snippet": "x"}
    assert plan.pick_pages([*same, other], WD, 2) == ["https://shop.com/0", "https://other.com/p"]


def test_images_are_tried_best_first_each_url_once_and_at_most_five__researcher_2_3():
    pages = [
        {
            "images": [
                {"url": "https://c.com/1.jpg", "alt": ""},
                {"url": "https://c.com/wd5000aakx.jpg", "alt": ""},
            ]
        },
        {
            "images": [
                {"url": "https://c.com/1.jpg", "alt": ""},
                {"url": "https://c.com/og.jpg", "alt": "og:image"},
            ]
            + [{"url": f"https://c.com/{n}.jpg", "alt": ""} for n in range(10)]
        },
    ]
    tries = plan.pick_images(pages, WD)
    assert len(tries) == plan.MAX_IMAGE_TRIES == 5
    assert tries[0] == (0, "https://c.com/wd5000aakx.jpg")
    assert len({url for _, url in tries}) == 5


# The relevance gate and the unsafe-page filter (search-guard)

AC = {
    "brand": "Western Digital",
    "model": "AC28400-00RTT1",
    "category": "2.5in IDE hard drive",
    "evidence": ["x"],
}


def result(url: str, title: str, snippet: str = "") -> dict[str, str]:
    return {"url": url, "title": title, "snippet": snippet}


JUNK = [
    result("https://en.wikipedia.org/wiki/Western_(genre)", "Western (genre) - Wikipedia"),
    result("https://tubitv.com/category/western", "Free western movies | tubitv", "Watch"),
    result("https://www.hotporn-videos.example/clip", "Hot XXX Western Digital girls"),
    result("https://www.autotrader.com/cars/c3725s", "Used cars for sale", "SureStore"),
]
RELEVANT = [
    result("https://www.example.org/caviar", "WD Caviar AC28400 - 8.4GB IDE"),
    result("https://www.example.net/ac28400", "Western Digital AC28400-00RTT1 specs"),
]


def test_junk_results_for_a_part_number_are_never_picked__search_guard():
    assert plan.pick_pages(JUNK, AC, plan.MAX_FETCHES) == []


def test_a_relevant_result_is_kept_among_junk__search_guard():
    picked = plan.pick_pages(JUNK + RELEVANT, AC, plan.MAX_FETCHES)
    assert sorted(picked) == sorted(result["url"] for result in RELEVANT)


def test_one_brand_word_alone_is_not_enough_for_a_two_word_brand__search_guard():
    nomodel = {**AC, "model": None}
    assert not plan.relevant(
        {"url": "https://a.example/x", "title": "Digital cameras", "snippet": ""}, nomodel
    )
    assert plan.relevant(
        {"url": "https://a.example/x", "title": "Western Digital drives", "snippet": ""}, nomodel
    )


def test_a_candidate_without_brand_or_model_is_gated_by_its_category__search_guard():
    bare = {"brand": None, "model": None, "category": "USB wall charger", "evidence": ["x"]}
    assert plan.relevant({"url": "https://a.example/x", "title": "USB charger teardown", "snippet": ""}, bare)
    assert not plan.relevant({"url": "https://a.example/x", "title": "Cheap flights", "snippet": ""}, bare)


def test_an_adult_result_is_unsafe_even_when_it_names_the_model__search_guard():
    adult = {"url": "https://www.xvideos.example/v", "title": "Western Digital AC28400-00RTT1", "snippet": ""}
    assert plan.unsafe(adult["url"], adult["title"])
    assert plan.pick_pages([adult], AC, 3) == []


def test_ordinary_words_that_contain_sex_are_not_unsafe__search_guard():
    assert not plan.unsafe("https://www.essex.example/wd", "Western Digital, Essex warehouse")
    assert plan.unsafe("https://casino.example/x", "")


def test_an_unsafe_image_is_never_tried__search_guard():
    pages = [
        {
            "final_url": "https://www.example.org/caviar",
            "title": "WD Caviar",
            "images": [
                {"url": "https://cdn.example.org/xxx/a.jpg", "alt": ""},
                {"url": "https://cdn.example.org/b.jpg", "alt": "nsfw"},
                {"url": "https://cdn.example.org/c.jpg", "alt": "drive"},
            ],
        }
    ]
    assert plan.pick_images(pages, AC) == [(0, "https://cdn.example.org/c.jpg")]


def test_a_brand_only_page_is_not_fetched_when_the_model_is_readable__researcher_1_6():
    home = result("https://www.tp-link.com/us/", "TP-Link: Your Smart Home, Simplified")
    tl = {"brand": "TP-Link", "model": "TL-WR840N", "category": "router", "evidence": ["x"]}
    assert not plan.relevant(home, tl)
    assert plan.pick_pages([home], tl, plan.MAX_FETCHES) == []
    assert plan.relevant(
        result("https://www.tp-link.com/us/home-networking/wifi-router/tl-wr840n/", "TL-WR840N"), tl
    )


def test_sign_in_dictionary_and_disambiguation_pages_are_never_fetched__researcher_1_6():
    for title, url in [
        ("Samsung Account sign in ST250LM004", "https://account.samsung.com/"),
        ("OPTICAL Definition & Meaning B170", "https://www.merriam-webster.com/dictionary/b170"),
        ("B170 (disambiguation) - Wikipedia", "https://en.wikipedia.org/wiki/B170"),
        ("B170 mouse", "https://shop.example/login"),
    ]:
        assert not plan.relevant(
            result(url, title), {"brand": None, "model": "B170", "category": "m", "evidence": ["x"]}
        )


@given(candidates, results)
def test_with_a_readable_model_every_picked_page_names_it__researcher_1_6(candidate, found):
    model = candidate.get("model") or ""
    if not model or "?" in model:
        return
    for url in plan.pick_pages(found, candidate, plan.MAX_FETCHES):
        hit = next(r for r in found if r["url"] == url)
        text = f"{hit['title']} {hit['snippet']} {url}"
        assert plan.norm(model) in plan.norm(text) or any(
            p in set(plan.tokens(text)) for p in plan.tokens(model)
        )


def test_a_url_returned_twice_is_judged_by_its_first_result_and_picked_once__researcher_1_8():
    tl = {"brand": "TP-Link", "model": "TL-WR840N", "category": "router", "evidence": ["x"]}
    url = "https://shop.example/p/1"
    first, second = result(url, "TL-WR840N router"), result(url, "Cheap flights")
    assert plan.pick_pages([first, second], tl, plan.MAX_FETCHES) == [url]
    assert plan.pick_pages([second, first], tl, plan.MAX_FETCHES) == []


def test_a_live_run_also_searches_the_quoted_model_and_a_replay_run_does_not__researcher_1_7():
    tl = {"brand": "TP-Link", "model": "TL-WR840N", "category": "router", "evidence": ["x"]}
    assert '"TL-WR840N"' in plan.queries(tl, exact=True)
    assert '"TL-WR840N"' not in plan.queries(tl)
    assert len(plan.queries(tl, exact=True)) <= plan.MAX_SEARCHES


@given(candidates)
def test_the_quoted_query_never_breaks_the_search_budget__researcher_1_7(candidate):
    assert len(plan.queries(candidate, exact=True)) <= plan.MAX_SEARCHES
    assert plan.queries(candidate) == [
        q for q in plan.queries(candidate, exact=True) if not q.startswith('"')
    ]
