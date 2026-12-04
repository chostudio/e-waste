"""The label as evidence, and the user's typed model (spec: .kiro/specs/identify-by-label/)."""

import copy

from hypothesis import given
from hypothesis import strategies as st

from agents.researcher import label, rules
from agents.researcher.tests.test_rules import answer, offered, with_features

WD = {
    "brand": "Western Digital",
    "model": "AC28400-00RTT1",
    "category": "3.5in IDE hard drive",
    "evidence": ["x"],
}


def rows(*frames_and_text: tuple[int, str]) -> list[dict]:
    return [
        {"frame": frame, "text": text, "box": [0, 0, 1, 1], "confidence": 0.9}
        for frame, text in frames_and_text
    ]


LABEL = rows((3, "WD Caviar"), (3, "Western Digital"), (3, "P/N:AC28400-00RTT1"), (5, "AC28400-00RTT1"))


def bare(**changes) -> dict:
    """An answer with no visual evidence, so only the label items can count."""
    return answer(feature_checks=with_features("unclear", "unclear", "unclear", "unclear")) | changes


def detection(**changes) -> dict:
    base = {
        "candidates": [copy.deepcopy(WD)],
        "identifiers": [
            {"type": "model_number", "value": "AC28400-00RTT1", "frames": [3, 5], "ocr_agrees": True}
        ],
        "label_found": True,
        "frames_used": [3, 5],
    }
    return base | changes


# Requirement 1: a consistent label read


def test_a_model_read_on_two_frames_with_its_brand_is_consistent__identify_1_1():
    rows_ = rows((3, "Western Digital AC28400-00RTT1"), (5, "AC28400-00RTT1"))
    assert label.label_read_consistent(WD, rows_)
    basis = rules.basis_of(bare(), offered(candidates=[WD], identifiers=[], ocr=rows_))
    assert basis == ["label_read_consistent"]
    assert rules.confidence(basis) == 0.3


def test_one_frame_is_not_a_consistent_read_however_many_rows_it_has__identify_1_1():
    one = rows((3, "Western Digital"), (3, "AC28400-00RTT1"), (3, "AC28400-00RTT1"))
    assert not label.label_read_consistent(WD, one)


def test_the_brand_must_be_read_on_one_of_the_frames__identify_1_1():
    assert not label.label_read_consistent(WD, rows((3, "AC28400-00RTT1"), (5, "AC28400-00RTT1")))
    other = rows((3, "AC28400-00RTT1"), (5, "AC28400-00RTT1"), (7, "Western Digital"))
    assert not label.label_read_consistent(WD, other)  # the brand is on a frame that does not read the model
    assert label.label_read_consistent(
        WD, rows((3, "WD AC28400-00RTT1"), (5, "AC28400-00RTT1"))
    )  # short name
    assert label.label_read_consistent(
        WD | {"brand": None}, rows((3, "AC28400-00RTT1"), (5, "AC28400-00RTT1"))
    )


def test_an_unreadable_character_or_no_rows_never_counts__identify_1_3__1_4():
    guessed = WD | {"model": "AC284??-00RTT1"}
    assert not label.label_read_consistent(guessed, LABEL)
    assert not label.label_read_consistent(WD, [])
    assert not label.label_read_consistent(WD | {"model": None}, LABEL)
    assert "label_read_consistent" not in rules.basis_of(answer(), offered())  # no OCR rows offered


@given(
    st.lists(st.tuples(st.integers(0, 6), st.sampled_from(["AC28400-00RTT1", "WD", "noise"])), max_size=12)
)
def test_removing_a_row_never_creates_a_consistent_read__identify_1_1(pairs):
    full = rows(*pairs, (9, "Western Digital"))
    brandless = WD | {"brand": None}
    if not label.label_read_consistent(brandless, full):
        for index in range(len(full)):
            assert not label.label_read_consistent(brandless, full[:index] + full[index + 1 :])


def test_the_model_cannot_claim_the_new_items__identify_1_2():
    said = bare(confidence_basis=["label_read_consistent", "user_typed"])
    assert rules.settle(said, offered())["confidence_basis"] == ["ocr_model_agree"]


def test_the_two_new_weights_and_the_clear_label_total__identify_1_5():
    assert rules.WEIGHTS["label_read_consistent"] == rules.WEIGHTS["user_typed"] == 0.3
    assert rules.confidence(["ocr_model_agree", "label_read_consistent"]) == 0.8


# Requirement 2: an identifier that OCR contradicts


def contested_detection() -> dict:
    return detection(
        candidates=[
            WD,
            {"brand": None, "model": "P 350", "category": "PC expansion card", "evidence": ["frame 9"]},
        ],
        identifiers=[
            {"type": "model_number", "value": "AC28400-00RTT1", "frames": [3], "ocr_agrees": True},
            {"type": "model_number", "value": "P 350", "frames": [9], "ocr_agrees": False},
            {"type": "fcc_id", "value": "E64383", "frames": [9], "ocr_agrees": False},
        ],
    )


def test_a_model_that_rests_only_on_a_contested_identifier_is_dropped__identify_2_1__2_2__2_3():
    ocr = rows((3, "AC28400-00RTT1"), (9, "B"))
    prepared = label.prepare(contested_detection(), ocr)
    assert [c["model"] for c in prepared["candidates"]] == ["AC28400-00RTT1", None]
    assert [i["value"] for i in prepared["identifiers"]] == ["AC28400-00RTT1"]  # no FCC lookup for E64383


def test_a_model_with_one_good_identifier_keeps_it__identify_2_2():
    both = contested_detection()
    both["identifiers"].append({"type": "other", "value": "P 350", "frames": [3], "ocr_agrees": True})
    assert label.prepare(both, rows((3, "P 350"), (9, "B")))["candidates"][1]["model"] == "P 350"


def test_an_identifier_on_a_frame_without_text_is_not_contested__identify_2_4():
    assert label.prepare(contested_detection(), rows((3, "AC28400-00RTT1"))) == contested_detection()
    assert label.prepare(contested_detection(), []) == contested_detection()  # OCR read nothing at all
    assert not label.contested({"ocr_agrees": False, "frames": []}, LABEL)
    assert label.contested({"ocr_agrees": False, "frames": [3]}, LABEL)
    assert not label.contested({"ocr_agrees": True, "frames": [3]}, LABEL)


def test_a_contested_identifier_gets_no_credit__identify_2_1():
    unread = [{"type": "model_number", "value": "AC28400-00RTT1", "frames": [3], "ocr_agrees": False}]
    assert "ocr_model_agree" not in rules.basis_of(answer(), offered(candidates=[WD], identifiers=unread))


# Requirement 3.7 and 4: the typed candidate


def test_the_typed_candidate_comes_first_and_a_second_answer_replaces_it__identify_3_7():
    three = detection(candidates=[WD, WD | {"model": "B"}, WD | {"model": "C"}])
    first = label.with_typed_candidate(three, "WD Caviar AC28400")
    assert [c["model"] for c in first["candidates"]] == ["WD Caviar AC28400", "AC28400-00RTT1", "B"]
    assert first["candidates"][0]["category"] == WD["category"]
    assert label.typed_index(first["candidates"]) == 0
    second = label.with_typed_candidate(first, "AC28400")
    assert [c["model"] for c in second["candidates"]] == ["AC28400", "AC28400-00RTT1", "B"]
    typed_ids = [i["value"] for i in second["identifiers"] if not i["frames"]]
    assert typed_ids == ["AC28400"]
    assert three["candidates"][0] == WD  # the input is not changed


@given(st.lists(st.text(alphabet="ABCabc0123 -", min_size=3, max_size=20), min_size=1, max_size=5))
def test_there_is_one_typed_candidate_and_at_most_three__identify_3_7(texts):
    result = detection(candidates=[WD, WD | {"model": "B"}, WD | {"model": "C"}])
    for text in texts:
        result = label.with_typed_candidate(result, text)
    assert len(result["candidates"]) <= 3
    assert label.typed_index(result["candidates"]) == 0
    assert sum(label.TYPED_EVIDENCE in c["evidence"] for c in result["candidates"]) == 1
    assert result["candidates"][0]["model"] == texts[-1]


def typed(text: str, ocr: list[dict]) -> tuple[dict, rules.Offered]:
    prepared = label.prepare(label.with_typed_candidate(detection(identifiers=[]), text), ocr)
    return prepared, offered(
        candidates=prepared["candidates"],
        identifiers=prepared["identifiers"],
        ocr=ocr,
        typed_index=label.typed_index(prepared["candidates"]),
    )


def test_typed_text_that_the_label_confirms_reaches_the_one_candidate_screen__identify_4_1__4_2():
    prepared, seen = typed("WD Caviar AC28400", LABEL)
    assert prepared["identifiers"][-1]["ocr_agrees"] is True
    basis = rules.basis_of(answer(), seen)
    assert {"user_typed", "ocr_model_agree"} <= set(basis)
    assert rules.confidence(basis) >= 0.8


def test_typed_text_alone_stays_below_the_one_candidate_screen__identify_4_3():
    prepared, seen = typed("Zorg 9000", LABEL)
    assert prepared["identifiers"][-1]["ocr_agrees"] is False
    basis = rules.basis_of(bare(), seen)
    assert basis == ["user_typed"]
    assert rules.confidence(basis) == 0.3 < 0.5
    _, no_ocr = typed("Zorg 9000", [])
    assert rules.basis_of(bare(), no_ocr) == ["user_typed"]


def test_user_typed_holds_only_for_the_typed_candidate__identify_4_1():
    _, seen = typed("WD Caviar AC28400", LABEL)
    assert "user_typed" not in rules.basis_of(answer(candidate_index=1), seen)


def test_the_product_model_may_be_part_of_the_typed_text_or_hold_it__identify_4_5():
    _, seen = typed("WD Caviar AC28400", LABEL)
    for model in ("AC28400", "WD Caviar AC28400-00RTT1 drive", "wd caviar ac28400"):
        product = {"brand": "WD", "model": model, "category": "hdd"}
        assert not [p for p in rules.problems(answer(product=product), seen) if "product's model" in p], model
    other = {"brand": "WD", "model": "WD5000", "category": "hdd"}
    assert [p for p in rules.problems(answer(product=other), seen) if "product's model" in p]
    # A candidate from the Detector still needs the exact model. With a typed model the Detector's candidates
    # are no longer offered (requirement 4.6), so this is a job where nothing was typed.
    plain = offered(candidates=[WD], identifiers=[], ocr=LABEL)
    loose = {"brand": "WD", "model": "AC28400", "category": "hdd"}
    assert [p for p in rules.problems(answer(product=loose), plain) if "product's model" in p]


# Requirement 4.6: a typed model is the only candidate the Researcher works on


def _typed_detection() -> dict:
    quantum = {"brand": "Quantum", "model": None, "category": "3.5in hard drive", "evidence": ["x"]}
    return label.with_typed_candidate(detection(candidates=[quantum], identifiers=[]), "Quantum Empire 1080S")


def test_a_typed_model_is_the_only_candidate_offered__identify_4_6():
    """Found in the 2026-12-04 eval: with the brand-only guess still offered, the model chose it and the
    typed candidate lost its `user_typed` item."""
    for ocr in ([], rows((3, "Quantum"), (5, "Empire Series"))):
        prepared = label.prepare(_typed_detection(), ocr)
        assert [c["model"] for c in prepared["candidates"]] == ["Quantum Empire 1080S"]
        assert label.typed_index(prepared["candidates"]) == 0


def test_without_a_typed_model_every_candidate_stays__identify_4_6():
    two = [copy.deepcopy(WD), {"brand": "WD", "model": None, "category": "hard drive", "evidence": ["y"]}]
    assert len(label.prepare(detection(candidates=two), LABEL)["candidates"]) == 2


@given(
    st.lists(st.sampled_from(["Seagate", "WD", "Quantum", "HP"]), min_size=1, max_size=2),
    st.text(alphabet="ABCDEFGHJKLMNPRSTUVWXYZ0123456789 -", min_size=3, max_size=30).filter(str.strip),
)
def test_prepare_keeps_exactly_the_typed_candidate__identify_4_6(brands, typed):
    guesses = [{"brand": b, "model": None, "category": "hard drive", "evidence": ["x"]} for b in brands]
    typed_detection = label.with_typed_candidate(detection(candidates=guesses, identifiers=[]), typed.strip())
    prepared = label.prepare(typed_detection, [])
    assert len(prepared["candidates"]) == 1
    assert prepared["candidates"][0]["evidence"] == [label.TYPED_EVIDENCE]
