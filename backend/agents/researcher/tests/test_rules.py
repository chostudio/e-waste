"""The Researcher's checks and what code settles (researcher requirements 1.3 to 1.5, 3, 4, 7, 8)."""

import copy

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from agents.researcher import rules
from jobs import demo

EXAMPLE = demo.recorded_output("verified_product")
DETECTION = demo.recorded_output("detection_result")
ITEMS = list(rules.WEIGHTS)
SOURCES = {
    "S1": {"kind": "web", "url": "https://a.example.com/1", "title": "A"},
    "S2": {"kind": "manufacturer_page", "url": "https://wd.example.com/2", "title": "B"},
}
IMAGES = {"S2#photo1": {"s3_key": "jobs/x/reference/1.jpg"}, "S2#photo2": {"s3_key": None}}


def offered(**changes) -> rules.Offered:
    base = {
        "candidates": DETECTION["candidates"],
        "identifiers": DETECTION["identifiers"],
        "sources": SOURCES,
        "images": IMAGES,
        "frames_sent": 2,
    }
    return rules.Offered(**(base | changes))


def answer(**changes) -> dict:
    base = {
        "verdict": "match",
        "candidate_index": 0,
        "product": {"brand": "Western Digital", "model": "wd-5000 aakx", "category": "3.5in SATA hard drive"},
        "reference_images": [{"source": "S2#photo1"}, {"source": "S2#photo2"}],
        "feature_checks": [{"feature": name, "result": "match"} for name in rules.FEATURES],
        "sources": [{"id": "S1", "kind": "web"}, {"id": "S2", "kind": "web", "title": "Maker"}],
    }
    return base | changes


def with_features(*results: str) -> list[dict]:
    return [{"feature": name, "result": result} for name, result in zip(rules.FEATURES, results, strict=True)]


# Requirement 4: confidence


@given(st.lists(st.sampled_from(ITEMS), max_size=12))
@example([])
@example(["conflicting_identifier", "conflicting_identifier"])
@example(ITEMS)
def test_confidence_lies_in_zero_to_one_for_every_basis__researcher_4_6(basis):
    value = rules.confidence(basis)
    assert 0.0 <= value <= 1.0
    assert value == rules.confidence(basis + basis)  # an item counts once


def test_the_weights_are_the_spec_input_weights__researcher_4_2_to_4_5():
    assert rules.WEIGHTS == {
        "ocr_model_agree": 0.5,
        "lookup_validated": 0.3,
        "label_read_consistent": 0.3,
        "user_typed": 0.3,
        "visual_features_match": 0.2,
        "conflicting_identifier": -0.4,
    }
    assert rules.confidence(["ocr_model_agree", "visual_features_match"]) == 0.7
    assert rules.confidence(["lookup_validated", "conflicting_identifier"]) == 0.0


@given(
    st.floats(0, 1),
    st.lists(st.sampled_from(ITEMS), max_size=4),
    st.lists(st.sampled_from(["match", "unclear", "mismatch"]), min_size=4, max_size=4),
)
def test_the_model_cannot_set_the_confidence_or_the_basis__researcher_4_1(claimed, claimed_basis, results):
    checks = with_features(*results)
    said = answer(feature_checks=checks, confidence=claimed, confidence_basis=claimed_basis)
    settled = rules.settle(said, offered())
    expected = rules.basis_of(answer(feature_checks=checks), offered())
    if "conflicting_identifier" in claimed_basis:  # the one item only the model can see
        expected = [*expected, "conflicting_identifier"]
    assert sorted(settled["confidence_basis"]) == sorted(expected)
    assert settled["confidence"] == rules.confidence(expected)


def test_ocr_agreement_comes_from_the_identifier_the_detector_flagged__researcher_4_2():
    assert "ocr_model_agree" in rules.basis_of(answer(), offered())
    unread = [dict(DETECTION["identifiers"][0], ocr_agrees=False)]
    assert "ocr_model_agree" not in rules.basis_of(answer(), offered(identifiers=unread))
    other = [dict(DETECTION["identifiers"][0], value="WD9999")]
    assert "ocr_model_agree" not in rules.basis_of(answer(), offered(identifiers=other))


def test_a_validated_lookup_adds_and_a_conflicting_one_subtracts__researcher_4_3__4_5():
    ok = {"validated": True, "conflict": False}
    clash = {"validated": False, "conflict": True}
    assert "lookup_validated" in rules.basis_of(answer(), offered(lookups=[ok]))
    basis = rules.basis_of(answer(), offered(lookups=[clash]))
    assert "conflicting_identifier" in basis and "lookup_validated" not in basis


def test_three_of_four_features_are_enough__researcher_4_4():
    three = answer(feature_checks=with_features("match", "match", "match", "unclear"))
    two = answer(feature_checks=with_features("match", "match", "unclear", "unclear"))
    assert "visual_features_match" in rules.basis_of(three, offered())
    assert "visual_features_match" not in rules.basis_of(two, offered())


# Requirements 1, 3, 7, 8: problems


def test_a_good_answer_has_no_problems__researcher_1_3():
    assert rules.problems(answer(), offered()) == []
    assert rules.problems(EXAMPLE) == []  # the demo's seeded example, with no context


def test_every_feature_is_scored_exactly_once__researcher_1_3():
    checks = with_features("match", "match", "match", "match")
    twice = answer(feature_checks=[checks[0], checks[0], checks[2], checks[3]])
    assert any("exactly once" in problem for problem in rules.problems(twice))
    assert any("exactly once" in problem for problem in rules.problems(answer(feature_checks=checks[:3])))


def test_a_match_needs_two_different_reference_images__researcher_1_4():
    one = answer(reference_images=[{"source": "S2#photo1"}, {"source": "S2#photo1"}])
    assert any("at least 2" in problem for problem in rules.problems(one, offered()))
    assert any("at least 2" in problem for problem in rules.problems(answer(reference_images=[])))


def test_two_mismatching_features_cannot_be_a_match__researcher_1_4():
    bad = answer(feature_checks=with_features("mismatch", "mismatch", "match", "match"))
    assert any("cannot be match" in problem for problem in rules.problems(bad, offered()))
    one = answer(feature_checks=with_features("mismatch", "match", "match", "match"))
    assert rules.problems(one, offered()) == []


def test_the_products_model_is_the_candidates_model__researcher_1_5():
    wrong = answer(product={"brand": "WD", "model": "WD5000AAKS", "category": "x"})
    assert any("candidate's model" in problem for problem in rules.problems(wrong, offered()))
    assert (
        rules.problems(answer(product={"brand": "WD", "model": "wd5000-aakx", "category": "x"}), offered())
        == []
    )


@pytest.mark.parametrize("verdict", ["mismatch", "ambiguous"])
def test_a_mismatch_or_an_ambiguous_answer_needs_a_hint__researcher_3_1(verdict):
    bare = answer(verdict=verdict, reference_images=[])
    assert any("needs a hint" in problem for problem in rules.problems(bare, offered()))
    assert any("needs a hint" in problem for problem in rules.problems(bare | {"hint": "  "}, offered()))
    assert rules.problems(bare | {"hint": "Film the label."}, offered()) == []


def test_no_reference_image_means_no_match__researcher_3_2():
    nothing = answer(reference_images=None, sources=[])
    assert rules.problems(nothing, offered(images={}, sources={}))


@given(
    st.sampled_from(["S1", "S2", "S3", "X9"]),
    st.sampled_from([None, "https://a.example.com/1", "https://evil.example.com/"]),
    st.sampled_from(["S2#photo1", "S2#photo2", "S2#photo3", "S1#photo1", "S4#photo1"]),
)
def test_anything_the_tools_did_not_produce_is_a_problem__researcher_7_1__7_2__7_3(source_id, url, pointer):
    cited = {"id": source_id, "kind": "web"} | ({"url": url} if url else {})
    result = answer(
        verdict="ambiguous",
        hint="Look again.",
        sources=[cited, {"id": "S2", "kind": "web"}],
        reference_images=[{"source": pointer}, {"source": "S2#photo1"}],
    )
    problems = rules.problems(result, offered())
    legitimate = (
        source_id in SOURCES
        and source_id != "S2"  # listed twice below
        and (url is None or url == SOURCES[source_id]["url"])
        and pointer in IMAGES
    )
    pointer_listed = pointer.partition("#")[0] in {source_id, "S2"}
    assert (problems == []) == (legitimate and pointer_listed)


def test_settle_writes_kind_url_and_stored_key_itself__researcher_7_1__7_2():
    settled = rules.settle(answer(), offered())
    assert settled["sources"] == [
        {"id": "S1", "kind": "web", "url": "https://a.example.com/1", "title": "A"},
        {"id": "S2", "kind": "manufacturer_page", "url": "https://wd.example.com/2", "title": "Maker"},
    ]
    assert settled["reference_images"] == [
        {"source": "S2#photo1", "s3_key": "jobs/x/reference/1.jpg"},
        {"source": "S2#photo2"},
    ]


def test_a_candidate_index_out_of_range_is_a_problem__researcher_1_2():
    assert any(
        "candidate_index" in problem for problem in rules.problems(answer(candidate_index=4), offered())
    )


# Requirement 8


@given(st.lists(st.sampled_from(["match", "mismatch", "unclear"]), min_size=4, max_size=4))
def test_with_no_frame_only_unclear_is_a_valid_score__researcher_8_1(results):
    result = answer(
        verdict="ambiguous", hint="Film it.", reference_images=None, feature_checks=with_features(*results)
    )
    problems = rules.problems(result, offered(frames_sent=0))
    assert any("no frame" in problem for problem in problems) == (set(results) != {"unclear"})


def test_with_no_frame_the_visual_item_cannot_hold__researcher_8_2():
    result = answer(feature_checks=with_features(*["unclear"] * 4))
    settled = rules.settle(result, offered(frames_sent=0))
    assert settled["confidence"] == 0.5 and "visual_features_match" not in settled["confidence_basis"]


def test_settle_leaves_the_input_alone():
    said = answer(confidence=0.99)
    before = copy.deepcopy(said)
    rules.settle(said, offered())
    assert said == before
