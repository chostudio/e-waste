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
    maker = {"url": "https://www.westerndigital.com/products/x", "title": "Drive", "snippet": ""}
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
