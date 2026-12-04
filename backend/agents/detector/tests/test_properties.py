"""Property tests of the Detector's rules and request (.kiro/specs/detector/design.md, properties 1 to 10).

Answers are drawn from the generated contract classes, as `.kiro/steering/contracts.md` says. An index the
media stage could never write is drawn too: the index is read from storage and the Detector must not trust it.
"""

import copy
import string
from pathlib import Path

from hypothesis import example, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from agents import llm
from agents.detector import request, rules
from agents.llm.canonical import MAX_IMAGE_BLOCKS, Call, Prompt, canonical_request
from contracts.detection_result_schema import Candidate, DetectionResult, Identifier, Type
from jobs.validation import validate

VIDEO = "5" * 64
FILTER = "fps=4,scale='min(1920,iw)':-2"

free_text = st.text(max_size=12)  # any unicode, blanks included: the model may write anything
printed = st.text(alphabet=string.ascii_uppercase + string.digits + "-?. ", min_size=1, max_size=12)
frame_numbers = st.lists(st.integers(0, 60), max_size=4)
ocr_tables = st.lists(st.text(max_size=40), max_size=4)

identifiers = st.builds(
    Identifier, type=st.sampled_from(Type), value=printed, frames=frame_numbers, ocr_agrees=st.booleans()
)


@st.composite
def raw_answers(draw: st.DrawFn) -> dict:
    """A DetectionResult as the model could write it: any category, any model, any hint. Not yet checked
    against the Detector's rules."""
    found = draw(st.lists(identifiers, max_size=4))
    values = [identifier.value for identifier in found]
    candidate = st.builds(
        Candidate,
        brand=st.none() | free_text,
        model=st.none() | st.sampled_from(values or [""]) | printed,
        category=free_text,
        evidence=st.lists(free_text, min_size=1, max_size=2),
    )
    answer = DetectionResult.model_validate(
        {
            "candidates": draw(st.lists(candidate, min_size=1, max_size=3)),
            "identifiers": found or None,
            "label_found": draw(st.booleans()),
            "refilm_hint": draw(st.none() | free_text),
            "visible_condition": draw(st.none() | free_text),
            "frames_used": draw(frame_numbers),
        }
    )
    return answer.model_dump(mode="json", by_alias=True)


def ruled(answer: dict) -> dict:
    """The answer with the problems of rules.problems repaired: what a stage passes on to settle."""
    fixed = copy.deepcopy(answer)
    values = {identifier["value"] for identifier in fixed.get("identifiers") or []}
    for candidate in fixed["candidates"]:
        candidate["category"] = candidate["category"].strip() or "device"
        if candidate["model"] not in values:
            candidate["model"] = None
    if not fixed["label_found"] and not (fixed["refilm_hint"] or "").strip():
        fixed["refilm_hint"] = "Hold the label closer."
    return fixed


# Property 2: a model number is read, never guessed (requirement 2.1)


@given(answer=raw_answers())
def test_a_model_that_is_no_identifiers_value_is_a_problem__detector_2_1(answer):
    values = {identifier["value"] for identifier in answer.get("identifiers") or []}
    guessed = [c for c in answer["candidates"] if c["model"] is not None and c["model"] not in values]
    reported = [line for line in rules.problems(answer) if "is not the value of any identifier" in line]
    assert len(reported) == len(guessed)


# Property 4: a candidate always has a category (requirement 3.1)


@given(answer=raw_answers())
def test_a_blank_category_is_a_problem__detector_3_1(answer):
    blank = [c for c in answer["candidates"] if not c["category"].strip()]
    reported = [line for line in rules.problems(answer) if "has no category" in line]
    assert len(reported) == len(blank)


# Property 5: no readable label needs a refilm hint (requirement 5.1)


@given(answer=raw_answers())
def test_a_missing_label_needs_a_hint_and_only_then__detector_5_1(answer):
    wanted = not answer["label_found"] and not (answer["refilm_hint"] or "").strip()
    assert any("refilm_hint" in line for line in rules.problems(answer)) is wanted


# Property 3: code settles the answer and changes only what it decides (requirements 2.2, 7.2)


@given(answer=raw_answers(), ocr=ocr_tables)
def test_settling_keeps_what_the_model_wrote_and_does_not_touch_its_input__detector_2_2__detector_7_2(
    answer, ocr
):
    answer = ruled(answer)
    before = copy.deepcopy(answer)
    settled = rules.settle(answer, ocr)
    assert answer == before
    assert settled["candidates"] == before["candidates"]
    assert (settled["label_found"], settled.get("refilm_hint")) == (
        before["label_found"],
        before["refilm_hint"],
    )
    kept = [(i["value"], i["frames"]) for i in before.get("identifiers") or []]
    assert [(i["value"], i["frames"]) for i in settled.get("identifiers", [])] == kept


@given(answer=raw_answers(), ocr=ocr_tables, replay=st.booleans())
def test_settling_twice_gives_the_same_answer__detector_7_1(answer, ocr, replay):
    once = rules.settle(ruled(answer), ocr, replay=replay)
    assert rules.settle(once, ocr, replay=replay) == once


# Property 6: the OCR table decides ocr_agrees (requirements 4.1, 4.2, 4.3)


@given(answer=raw_answers(), ocr=ocr_tables, claim=st.booleans())
def test_the_ocr_table_alone_decides_ocr_agrees__detector_4_1__detector_4_2(answer, ocr, claim):
    answer = ruled(answer)
    for identifier in answer.get("identifiers") or []:
        identifier["ocr_agrees"] = claim
    settled = rules.settle(answer, ocr)
    for identifier in settled.get("identifiers", []):
        assert identifier["ocr_agrees"] is rules.ocr_read(identifier["value"], ocr)


@given(
    head=st.text(alphabet=string.ascii_uppercase + string.digits, max_size=6),
    tail=st.text(alphabet=string.ascii_uppercase + string.digits, max_size=6),
    around=st.text(alphabet=string.ascii_uppercase + " :;/", max_size=6),
)
@example(head="WD5000A", tail="KX", around="")
def test_a_value_with_an_unreadable_character_never_agrees__detector_4_3(head, tail, around):
    value = f"{head}?{tail}"
    assert rules.ocr_read(value, [f"{around} {value} {around}"]) is False


@given(separators=st.text(alphabet=" :;,/()[]", max_size=5))
def test_a_value_made_of_separators_never_agrees__detector_4_3(separators):
    assert rules.ocr_read(separators, [f"MDL {separators} WD5000AAKX"]) is False


# Property 7: frames_used holds every frame an identifier cites (requirement 7.1)


@given(answer=raw_answers(), ocr=ocr_tables)
def test_every_cited_frame_is_in_frames_used_and_the_models_list_comes_first__detector_7_1(answer, ocr):
    answer = ruled(answer)
    settled = rules.settle(answer, ocr)
    cited = {frame for identifier in settled.get("identifiers", []) for frame in identifier["frames"]}
    assert cited <= set(settled["frames_used"])
    assert settled["frames_used"][: len(answer["frames_used"])] == answer["frames_used"]
    assert len(settled["frames_used"]) == len(answer["frames_used"]) + len(cited - set(answer["frames_used"]))


# Property 1: the settled answer always passes the JSON Schema (requirements 1.1, 1.6, 5.2)


@hypothesis_settings(max_examples=100, deadline=None)
@given(answer=raw_answers(), ocr=ocr_tables, replay=st.booleans())
def test_a_settled_answer_that_follows_the_rules_passes_the_schema__detector_1_1__detector_1_6(
    answer, ocr, replay
):
    answer = ruled(answer)
    assert rules.problems(answer) == []
    validate("detection_result", rules.settle(answer, ocr, replay=replay))


# Property 10: an FCC ID has the shape of one (requirements 8.1, 8.2, 8.3)

GRANTEE_CODES = st.text(alphabet=string.ascii_uppercase + string.digits, min_size=3, max_size=3) | st.text(
    alphabet=string.ascii_uppercase + string.digits, min_size=5, max_size=5
)
PRODUCT_CODES = st.builds(
    str.__add__,
    st.text(alphabet=string.ascii_uppercase + string.digits, min_size=1, max_size=1),
    st.text(alphabet=string.ascii_uppercase + string.digits + "-", max_size=13),
)
UL_FILE_NUMBERS = st.text(alphabet=string.digits, min_size=1, max_size=8).map("E{}".format)


@given(grantee=GRANTEE_CODES, product=PRODUCT_CODES, case=st.sampled_from([str, str.lower]))
def test_a_grantee_code_with_a_product_code_is_an_fcc_id__detector_8_1(grantee, product, case):
    value = case(grantee + product)
    if rules.UL_FILE_NUMBER.fullmatch((grantee + product).replace("-", "")):
        return  # a UL file number is decided by requirement 8.2
    assert rules.fcc_id_shaped(value)


@given(number=UL_FILE_NUMBERS, dash=st.sampled_from(["", "-", " "]))
@example(number="E64383", dash="")
def test_a_ul_file_number_is_not_an_fcc_id__detector_8_2(number, dash):
    assert not rules.fcc_id_shaped(number[0] + dash + number[1:])


@given(value=st.text(alphabet=string.ascii_uppercase + string.digits, min_size=0, max_size=3))
def test_a_value_too_short_for_a_grantee_and_a_product_code_is_not_an_fcc_id__detector_8_1(value):
    assert not rules.fcc_id_shaped(value)


@given(value=st.text(alphabet=string.ascii_uppercase + string.digits, min_size=20, max_size=30))
def test_a_value_too_long_for_an_fcc_id_is_not_one__detector_8_1(value):
    assert not rules.fcc_id_shaped(value)


@given(value=printed.filter(lambda v: not rules.fcc_id_shaped(v)), kind=st.sampled_from(Type), ocr=ocr_tables)
def test_only_an_fcc_id_without_the_shape_changes_type__detector_8_3(value, kind, ocr):
    answer = ruled(
        {
            "candidates": [{"brand": None, "model": value, "category": "adapter", "evidence": ["frame 1"]}],
            "identifiers": [{"type": kind.value, "value": value, "frames": [1], "ocr_agrees": False}],
            "label_found": True,
            "frames_used": [1],
        }
        | {"refilm_hint": None, "visible_condition": None}
    )
    settled = rules.settle(answer, ocr)
    expected = "other" if kind is Type.fcc_id else kind.value
    assert [i["type"] for i in settled["identifiers"]] == [expected]
    assert settled["candidates"][0]["model"] == value  # the candidate still rests on its identifier
    assert rules.problems(settled) == []
    validate("detection_result", settled)


@given(grantee=GRANTEE_CODES, product=PRODUCT_CODES)
def test_an_fcc_id_with_the_shape_keeps_its_type__detector_8_3(grantee, product):
    value = grantee + product
    if rules.UL_FILE_NUMBER.fullmatch(value.replace("-", "")):
        return
    found = [{"type": "fcc_id", "value": value, "frames": [], "ocr_agrees": False}]
    answer = {"candidates": [], "identifiers": found, "label_found": True, "frames_used": []}
    assert rules.settle(answer, [])["identifiers"][0]["type"] == "fcc_id"


# Property 8 and 9: the request (requirements 6.1, 6.2, 6.3, 6.5, 6.6)

boxes = st.lists(st.integers(0, 2000), min_size=4, max_size=4)


@st.composite
def hostile_indices(draw: st.DrawFn) -> dict:
    """An index with up to 30 crops of one region: the media stage never writes one, and the Detector reads
    it from storage all the same."""
    frames = [
        {
            "index": number,
            "t_seconds": 0.0,
            "bucket": 0,
            "sharpness": draw(st.floats(0, 1000)),
            "key": "f.jpg",
        }
        for number in draw(st.lists(st.integers(0, 30), unique=True, max_size=14))
    ]
    region = (draw(st.integers(0, 30)), draw(boxes))
    crops = [
        {"frame": frame, "box": box, "rotated_180": draw(st.booleans()), "key": "c.jpg"}
        for frame, box in [region] * draw(st.integers(0, 30))
    ]
    return {"video_sha256": VIDEO, "ffmpeg_filter": FILTER, "frames": frames, "crops": crops, "ocr": []}


@given(index=hostile_indices())
def test_a_request_holds_at_most_20_images_whatever_the_index_says__detector_6_3(index):
    blocks = request.blocks(index, request.local_loader(Path("/nonexistent")))
    assert sum(isinstance(block, llm.Image) for block in blocks) <= MAX_IMAGE_BLOCKS
    prompt = Prompt(1, "sonnet-5.5", "medium", "adaptive", 16000, "Identify the device.")
    canonical_request(Call("detector", prompt, tuple(blocks), {}))


@given(index=hostile_indices())
def test_no_two_images_of_a_request_share_an_identity__detector_6_6(index):
    blocks = request.blocks(index, request.local_loader(Path("/x")))
    identities = [block.identity for block in blocks if isinstance(block, llm.Image)]
    assert len(set(identities)) == len(identities)


@given(
    known=st.lists(st.integers(0, 500), min_size=1, max_size=9, unique=True),
    cited=st.lists(st.integers(-3, 12), min_size=1, max_size=6),
)
def test_cited_frames_become_positions_only_when_all_fit_else_stay__detector_9_1__detector_9_2__detector_9_3(
    known, cited
):
    answer = {
        "candidates": [],
        "label_found": True,
        "frames_used": [],
        "identifiers": [{"type": "model", "value": "M1", "frames": cited, "ocr_agrees": False}],
    }
    out = rules.settle(answer, [], known_frames=known)["identifiers"][0]["frames"]
    assert len(out) == len(cited)
    if set(cited) & set(known) or not (
        set(cited) <= set(range(1, len(known) + 1)) or set(cited) <= set(range(len(known)))
    ):
        assert out == cited
    else:
        assert set(out) <= set(known)
