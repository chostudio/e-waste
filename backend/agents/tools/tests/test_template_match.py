"""Category-template matching (teardown spec input, requirement 9)."""

from django.conf import settings
from hypothesis import given
from hypothesis import strategies as st

from agents.tools.template_match import TemplateMatch, load_templates, match_template

REAL_TEMPLATES = load_templates(settings.DATA_ROOT / "templates" / "categories")


def template(category: str, *aliases: str) -> dict:
    return {"category": category, "aliases": list(aliases)}


def test_the_demo_drive_matches_the_hdd_template__teardown_9():
    assert match_template("3.5in SATA hard drive", REAL_TEMPLATES) == TemplateMatch("unique", "hdd_35", ())


def test_a_laptop_drive_does_not_match_the_desktop_template__teardown_9():
    assert match_template("2.5-inch SATA SSD", REAL_TEMPLATES).template_category == "drive_25"


def test_the_longest_matching_alias_wins__teardown_9():
    templates = [template("any_drive", "hard drive"), template("hdd_35", "3.5in hard drive")]
    assert match_template("Used 3.5in Hard Drive", templates) == TemplateMatch("unique", "hdd_35", ())


def test_equal_lengths_are_a_tie_the_user_settles__teardown_9():
    templates = [template("speaker", "speaker"), template("charger", "charger"), template("mouse", "mouse")]
    found = match_template("speaker charger", templates)
    assert found == TemplateMatch("tie", None, ("charger", "speaker"))


def test_no_alias_offers_every_template__teardown_9():
    templates = [template("speaker", "speaker"), template("charger", "charger")]
    assert match_template("toaster", templates) == TemplateMatch("none", None, ("charger", "speaker"))


aliases = st.text(alphabet="ab ", min_size=1, max_size=6)
small_templates = st.lists(
    st.builds(lambda name, found: template(name, *found), st.uuids().map(str), st.lists(aliases, min_size=1)),
    max_size=5,
)


@given(category=st.text(alphabet="abAB ", max_size=20), templates=small_templates)
def test_the_case_of_the_category_does_not_matter__teardown_9(category, templates):
    assert match_template(category.upper(), templates) == match_template(category.lower(), templates)


@given(category=st.text(alphabet="ab ", max_size=20), templates=small_templates)
def test_a_template_that_does_not_occur_never_changes_the_winner__teardown_9(category, templates):
    before = match_template(category, templates)
    after = match_template(category, [*templates, template("unrelated", "zzz")])
    assert (after.match, after.template_category) == (before.match, before.template_category)
    if before.match != "none":
        assert after.options == before.options
