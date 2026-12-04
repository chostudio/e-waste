"""The Detector stage (.kiro/specs/detector/): example tests; the property tests are in test_properties.py."""

import base64
import json
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st
from pydantic import ValidationError

from agents import llm
from agents.detector import request, rules
from agents.detector import run as run_module
from agents.detector.run import Detection, MediaNotReady, prompt_inputs, run
from agents.llm import providers
from agents.llm.canonical import MAX_IMAGE_BLOCKS, Call, Prompt, canonical_request
from agents.llm.tests.helpers import FakeClient, detections
from agents.researcher import gather
from agents.tools import web
from jobs import demo
from jobs.models import Job
from jobs.tests.s3 import mocked_bucket
from jobs.validation import validate

EXAMPLE = demo.recorded_output("detection_result")
VIDEO = "5" * 64
FILTER = "fps=4,scale='min(1920,iw)':-2"
INDEX = {
    "video_sha256": VIDEO,
    "ffmpeg_filter": FILTER,
    "frames": [
        {"index": 4, "t_seconds": 1.0, "bucket": 1, "sharpness": 310.5, "key": "f_004.jpg"},
        {"index": 13, "t_seconds": 3.25, "bucket": 3, "sharpness": 402.0, "key": "f_013.jpg"},
    ],
    "ranked": [],
    "crops": [
        {"frame": 13, "box": [410, 220, 380, 60], "rotated_180": False, "key": "c_1.jpg"},
        {"frame": 13, "box": [410, 220, 380, 60], "rotated_180": True, "key": "c_1_r.png"},
    ],
    "ocr": [{"frame": 13, "box": [430, 230, 300, 40], "text": "MDL: WD5000AAKX", "confidence": 0.97}],
}


def with_example(**changes) -> dict:
    return json.loads(json.dumps(EXAMPLE)) | changes


@pytest.fixture
def recorded_media(settings, tmp_path) -> Path:
    """A demo media folder like the one the media stage will record (media requirement 9)."""
    settings.FIXTURES_ROOT = tmp_path
    media = tmp_path / "demo" / "media"
    media.mkdir(parents=True)
    (media / "media_index.json").write_text(json.dumps(INDEX))
    for key in ("f_004.jpg", "f_013.jpg", "c_1.jpg", "c_1_r.png"):
        (media / key).write_bytes(f"jpeg bytes of {key}".encode())
    return media


# Requirement 1: the demo job and a request with frames


def test_the_demo_job_replays_the_seeded_example__detector_1_4():
    """The committed seeded fixture (`seed_fixture detector`) is the demo's answer."""
    assert run(Job(replay=True), {}) == {"detection_result": EXAMPLE}


def test_without_recorded_media_the_request_says_nothing_was_extracted__detector_1_3(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    assert prompt_inputs(Job(replay=True), {}) == [llm.Text(request.NO_IMAGES), llm.Text(request.NO_OCR)]


def test_frames_and_crops_reach_the_model_labelled_and_in_base64__detector_6_4__detector_6_5(
    recorded_media, settings, monkeypatch
):
    client = FakeClient(Detection.model_validate(EXAMPLE))
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(providers, "make_client", lambda call: client)
    llm.run("detector", prompt_inputs(Job(replay=True), {}), Detection)
    content = client.calls[0]["messages"][0]["content"]
    texts = [block["text"] for block in content if block["type"] == "text"]
    assert texts == [
        "2 overview frames and 2 label crop images follow, each after a line that names it.",
        "frame 4, t=1.0s",
        "frame 13, t=3.2s",
        "label crop 1: frame 13, box 410,220,380,60",
        "label crop 1: frame 13, box 410,220,380,60, rotated 180 degrees",
        f"{request.OCR_HEADER}\nframe 13 | 430,230,300,40 | MDL: WD5000AAKX | 0.97",
    ]
    images = [block["source"] for block in content if block["type"] == "image"]
    assert [source["type"] for source in images] == ["base64"] * 4
    assert [source["media_type"] for source in images] == ["image/jpeg"] * 3 + ["image/png"]
    assert base64.b64decode(images[3]["data"]) == (recorded_media / "c_1_r.png").read_bytes()
    # Each image comes right after the line that names it.
    kinds = [block["type"] for block in content]
    assert kinds == ["text", "text", "image", "text", "image", "text", "image", "text", "image", "text"]


def test_every_image_identity_comes_from_its_video_filter_frame_and_box__detector_6_6(recorded_media):
    def identities(index) -> list[str]:
        loader = request.local_loader(recorded_media)
        return [block.identity for block in request.blocks(index, loader) if isinstance(block, llm.Image)]

    same = identities(INDEX)
    assert identities(json.loads(json.dumps(INDEX))) == same
    for other in (INDEX | {"video_sha256": "6" * 64}, INDEX | {"ffmpeg_filter": "fps=2"}):
        assert not set(identities(other)) & set(same)


def test_a_replay_job_with_recorded_media_replays_its_own_fixture__detector_1_4(recorded_media):
    answer = with_example()
    answer["identifiers"][0]["ocr_agrees"] = False
    llm.seed(llm.make_call("detector", prompt_inputs(Job(replay=True), {}), Detection), answer)
    payload = run(Job(replay=True), {})["detection_result"]
    # OCR read WD5000AAKX, so code sets the agreement the answer left out (requirement 4).
    assert payload == EXAMPLE


def test_a_job_whose_media_stage_stored_no_index_cannot_be_detected__detector_1_5(settings):
    with mocked_bucket(settings), pytest.raises(MediaNotReady, match="stored no frame index"):
        run(Job(replay=False), {})


# Requirements 2, 3, 5: rules a live answer must follow, or it gets the repair retry


def test_a_model_number_must_be_read_from_an_identifier__detector_2_1():
    guessed = with_example()
    guessed["candidates"][0]["model"] = "WD5000AAKS"
    with pytest.raises(ValidationError, match="not the value of any identifier"):
        Detection.model_validate(guessed)
    unread = with_example(identifiers=[])
    with pytest.raises(ValidationError, match="never from appearance alone"):
        Detection.model_validate(unread)


def test_an_unreadable_character_is_kept_as_a_question_mark__detector_2_2():
    partial = with_example()
    partial["identifiers"][0]["value"] = partial["candidates"][0]["model"] = "WD5000A?KX"
    assert Detection.model_validate(partial).candidates[0].model == "WD5000A?KX"


def test_a_candidate_always_has_a_category__detector_3_1__detector_3_2():
    blank = with_example()
    blank["candidates"][0]["category"] = "  "
    with pytest.raises(ValidationError, match="has no category"):
        Detection.model_validate(blank)
    unknown_brand = with_example(identifiers=[], label_found=False, refilm_hint="Hold the label closer.")
    unknown_brand["candidates"][0] |= {"brand": None, "model": None}
    assert Detection.model_validate(unknown_brand).candidates[0].category == "3.5in SATA hard drive"


def test_no_readable_label_is_a_normal_answer_with_a_refilm_hint__detector_5_1__detector_5_2():
    no_label = with_example(identifiers=[], label_found=False, refilm_hint=None)
    no_label["candidates"][0]["model"] = None
    with pytest.raises(ValidationError, match="refilm_hint"):
        Detection.model_validate(no_label)
    no_label["refilm_hint"] = "Hold the label 10 cm from the camera and keep it still for 2 seconds."
    settled = rules.settle(Detection.model_validate(no_label).model_dump(mode="json", exclude_unset=True), [])
    validate("detection_result", settled)
    assert (settled["label_found"], settled["refilm_hint"]) == (False, no_label["refilm_hint"])


# Requirement 4: OCR agreement


@pytest.mark.parametrize(
    ("value", "ocr", "agrees"),
    [
        ("WD5000AAKX", ["MDL: WD5000AAKX"], True),
        ("WD5000AAKX", ["mdl wd5000aakx 500GB"], True),
        ("2AB12-XYZ", ["FCC ID: 2AB12-XYZ"], True),
        ("ST 3500418AS", ["Model ST 3500418AS"], True),
        ("WD5000AAKX", ["WD5000AAKX-00ERMA0"], False),
        ("WD5000AAKX", ["WD5000AAK"], False),
        ("WD5000A?KX", ["WD5000AAKX"], False),
        ("WD5000A?KX", ["WD5000A?KX"], False),
        ("WD5000AAKX", [], False),
    ],
)
def test_ocr_agrees_when_ocr_read_the_same_identifier__detector_4_1__detector_4_2__detector_4_3(
    value, ocr, agrees
):
    answer = with_example()
    answer["identifiers"][0] |= {"value": value, "ocr_agrees": False}
    answer["candidates"][0]["model"] = value
    settled = rules.settle(answer, ocr)
    assert settled["identifiers"][0]["ocr_agrees"] is agrees


@pytest.mark.parametrize("claimed", [True, False])
def test_with_an_ocr_table_the_table_decides_ocr_agrees_in_both_directions__detector_4_2(claimed):
    """A string OCR did not read must not keep the model's claim that it did; one OCR read agrees whatever
    the model said."""
    answer = with_example()
    answer["identifiers"] = [
        {"type": "model_number", "value": "WD5000AAKX", "frames": [13], "ocr_agrees": claimed},
        {"type": "part_number", "value": "WCC2E7654321", "frames": [13], "ocr_agrees": claimed},
    ]
    settled = rules.settle(answer, ["MDL: WD5000AAKX", "WD-WCC2E7"])
    assert [identifier["ocr_agrees"] for identifier in settled["identifiers"]] == [True, False]


def test_a_replay_job_without_ocr_rows_keeps_the_models_ocr_agrees__detector_4_4():
    """The demo's request carries no OCR rows, and its seeded answer is hand-written (the demo chain)."""
    answer = with_example()
    assert rules.settle(answer, [], replay=True)["identifiers"] == answer["identifiers"]


@pytest.mark.parametrize("claimed", [True, False])
def test_a_live_job_whose_ocr_read_nothing_gets_ocr_agrees_false__detector_4_2(claimed):
    """No OCR text means OCR agrees with no identifier, whatever the model said."""
    answer = with_example()
    for identifier in answer["identifiers"]:
        identifier["ocr_agrees"] = claimed
    settled = rules.settle(answer, [])
    assert settled["identifiers"]
    assert [identifier["ocr_agrees"] for identifier in settled["identifiers"]] == [False] * len(
        settled["identifiers"]
    )


tokens = st.text(alphabet="ABCDEFGHJKMNPRSTWXYZ0123456789-", min_size=1, max_size=10)


@given(value=tokens, before=st.lists(tokens, max_size=3), after=st.lists(tokens, max_size=3))
def test_an_identifier_ocr_read_among_other_text_agrees__detector_4_1(value, before, after):
    answer = with_example()
    answer["identifiers"][0] |= {"value": value, "ocr_agrees": False}
    ocr_text = " ".join([*before, f"MDL: {value.lower()};", *after])
    assert rules.settle(answer, ["unrelated text", ocr_text])["identifiers"][0]["ocr_agrees"] is True


# Properties: schema, frames_used, image count


@hypothesis_settings(max_examples=60, deadline=None)
@given(answer=detections(), ocr=st.lists(st.text(max_size=30), max_size=4))
def test_the_output_always_validates_against_the_schema__detector_1_1(answer, ocr):
    payload = rules.settle(answer.model_dump(mode="json", by_alias=True, exclude_unset=True), ocr)
    validate("detection_result", payload)
    assert 1 <= len(payload["candidates"]) <= 3


@hypothesis_settings(max_examples=60, deadline=None)
@given(answer=detections())
def test_every_identifier_frame_appears_in_frames_used__detector_7_1(answer):
    payload = rules.settle(answer.model_dump(mode="json", exclude_unset=True), [])
    for identifier in payload.get("identifiers", []):
        assert set(identifier["frames"]) <= set(payload["frames_used"])
    # Code only adds frames: the model's own list stays as it was, at the front.
    assert payload["frames_used"][: len(answer.frames_used)] == [frame.root for frame in answer.frames_used]


@st.composite
def media_indices(draw):
    frame_numbers = draw(st.lists(st.integers(0, 200), unique=True, max_size=30))
    frames = [
        {
            "index": number,
            "t_seconds": number / 4,
            "bucket": 0,
            "sharpness": draw(st.floats(0, 1000, allow_nan=False)),
            "key": f"f_{number:03d}.jpg",
        }
        for number in frame_numbers
    ]
    regions = draw(
        st.lists(
            st.tuples(
                st.integers(0, 200), st.lists(st.integers(0, 2000), min_size=4, max_size=4), st.booleans()
            ),
            max_size=12,
            unique_by=lambda region: (region[0], tuple(region[1])),
        )
    )
    crops = []
    for number, (frame, box, rotated) in enumerate(regions):
        crops.append({"frame": frame, "box": box, "rotated_180": False, "key": f"c_{number}.jpg"})
        if rotated:
            crops.append({"frame": frame, "box": box, "rotated_180": True, "key": f"c_{number}_r.png"})
    return {
        "video_sha256": VIDEO,
        "ffmpeg_filter": FILTER,
        "frames": frames,
        "ranked": [],
        # The index lists crops by region, but a copy may come after another region's crop.
        "crops": draw(st.permutations(crops)),
        "ocr": [],
    }


@given(index=media_indices())
def test_a_request_never_exceeds_20_image_blocks__detector_6_3(index):
    blocks = request.blocks(index, request.local_loader(Path("/nonexistent")))
    images = [block for block in blocks if isinstance(block, llm.Image)]
    assert len(images) <= MAX_IMAGE_BLOCKS
    assert len({image.identity for image in images}) == len(images), "two images share an identity"
    assert all(isinstance(blocks[blocks.index(image) - 1], llm.Text) for image in images)
    prompt = Prompt(1, "sonnet-5.5", "medium", "adaptive", 16000, "Identify the device.")
    canonical_request(Call("detector", prompt, tuple(blocks), Detection.model_json_schema()))


@given(index=media_indices())
def test_the_detector_sends_the_sharpest_frames_and_whole_label_regions__detector_6_1__detector_6_2(index):
    sent = request.frames(index)
    assert len(sent) == min(len(index["frames"]), request.MAX_FRAMES)
    assert [frame["index"] for frame in sent] == sorted(frame["index"] for frame in sent)
    dropped = [frame for frame in index["frames"] if frame not in sent]
    if sent and dropped:
        assert min(frame["sharpness"] for frame in sent) >= max(frame["sharpness"] for frame in dropped)
    sent_crops = [crop for _, crop in request.crops(index)]
    regions = {region(crop) for crop in sent_crops}
    assert len(regions) == min(request.MAX_CROP_REGIONS, len({region(crop) for crop in index["crops"]}))
    # A region that is sent is sent whole: its crop and its rotated copy.
    assert sent_crops == [crop for crop in index["crops"] if region(crop) in regions]


def region(crop) -> tuple:
    return crop["frame"], tuple(crop["box"])


# Requirement 1.2: one repair retry


def test_an_answer_that_breaks_a_rule_gets_one_repair_retry_that_names_the_rule__detector_1_2(
    recorded_media, settings, monkeypatch
):
    guessed = with_example()
    guessed["candidates"][0]["model"] = "WD5000AAKS"
    client = FakeClient(json.dumps(guessed), Detection.model_validate(EXAMPLE))
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(providers, "make_client", lambda call: client)
    assert llm.run("detector", prompt_inputs(Job(replay=True), {}), Detection) == Detection.model_validate(
        EXAMPLE
    )
    assert len(client.calls) == 2
    repair = client.calls[1]["messages"][0]["content"][-1]["text"]
    assert "not the value of any identifier" in repair


def test_a_second_answer_that_breaks_a_rule_fails_the_stage__detector_1_2(
    recorded_media, settings, monkeypatch
):
    guessed = json.dumps(with_example() | {"identifiers": []})
    client = FakeClient(guessed, guessed, Detection.model_validate(EXAMPLE))
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(providers, "make_client", lambda call: client)
    with pytest.raises(ValidationError, match="never from appearance alone"):
        llm.run("detector", prompt_inputs(Job(replay=True), {}), Detection)
    assert len(client.calls) == 2


# Requirements 2.3 and 5.3: what the prompt tells the model


def test_the_prompt_tells_the_model_to_copy_identifiers_exactly__detector_2_3():
    system = llm.load_prompt("detector").system
    for phrase in (
        "exactly as printed",
        "Write ? for each character you cannot read",
        "Never infer a model number",
        "A candidate's model must be exactly the value of one of your identifiers",
    ):
        assert phrase in system


def test_the_prompt_tells_the_model_what_to_answer_when_nothing_was_extracted__detector_5_3():
    system = llm.load_prompt("detector").system
    assert "no frames or crops were extracted" in system
    assert "set label_found to false, and give a refilm_hint" in system


# Requirement 6.4: no image over 5 MiB


def test_an_image_over_5_mib_stops_the_call_before_it_is_made__detector_6_4(
    recorded_media, settings, monkeypatch
):
    (recorded_media / "f_013.jpg").write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    client = FakeClient(Detection.model_validate(EXAMPLE))
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(providers, "make_client", lambda call: client)
    with pytest.raises(llm.LLMError, match="limit is"):
        llm.run("detector", prompt_inputs(Job(replay=True), {}), Detection)
    assert client.calls == []


# Requirement 8: a UL file number is not looked up as an FCC ID (eval problem 5)


def surestore_answer() -> dict:
    """The SureStore drive of the first eval run: `E64383` typed fcc_id, a UL file number."""
    answer = with_example()
    answer["identifiers"] = [
        {"type": "model_number", "value": "C3725S", "frames": [59], "ocr_agrees": True},
        {"type": "fcc_id", "value": "E64383", "frames": [86], "ocr_agrees": False},
    ]
    answer["candidates"][0] |= {"brand": "SureStore", "model": "C3725S"}
    return answer


def test_a_ul_file_number_typed_as_an_fcc_id_is_retyped_and_looked_up_nowhere__detector_8_3__detector_8_4(
    monkeypatch,
):
    def refuse(*args, **kwargs):
        raise AssertionError("an FCC lookup ran")

    monkeypatch.setattr(web, "fcc_lookup", refuse)
    settled = rules.settle(surestore_answer(), ["C3725S", "E64383"])
    assert [(i["type"], i["value"]) for i in settled["identifiers"]] == [
        ("model_number", "C3725S"),
        ("other", "E64383"),
    ]
    validate("detection_result", settled)
    assert gather.lookups(settled["identifiers"], ["SureStore"], first_source=1, replay=True) == []


def test_an_fcc_id_with_its_shape_is_still_looked_up__detector_8_4(monkeypatch):
    asked = []
    monkeypatch.setattr(
        web, "fcc_lookup", lambda value, replay: asked.append(value) or {"id": value, "found": False}
    )
    fcc = [{"type": "fcc_id", "value": "2AB12-XYZ", "frames": [1], "ocr_agrees": False}]
    answer = with_example(identifiers=fcc)
    answer["candidates"][0]["model"] = None
    settled = rules.settle(answer, [])
    assert gather.lookups(settled["identifiers"], [], first_source=1, replay=True)
    assert asked == ["2AB12-XYZ"]


def _cited(frames, used=()):
    return {
        "candidates": [],
        "label_found": True,
        "frames_used": list(used),
        "identifiers": [{"type": "model", "value": "M1", "frames": list(frames), "ocr_agrees": False}],
    }


def test_positions_become_frame_numbers__detector_9_1():
    settled = rules.settle(_cited([1, 3], used=[1]), [], known_frames=[0, 4, 8, 12])
    assert settled["identifiers"][0]["frames"] == [0, 8]
    assert settled["frames_used"] == [0, 8]


def test_zero_based_positions_become_frame_numbers__detector_9_1():
    settled = rules.settle(_cited([0, 3]), [], known_frames=[10, 20, 30, 40])
    assert settled["identifiers"][0]["frames"] == [10, 40]


def test_cited_numbers_that_fit_nothing_are_kept__detector_9_2():
    settled = rules.settle(_cited([2, 99], used=[2]), [], known_frames=[10, 20, 30])
    assert settled["identifiers"][0]["frames"] == [2, 99]
    assert settled["frames_used"] == [2, 99]


def test_a_real_frame_number_keeps_every_cited_number__detector_9_3():
    assert rules.settle(_cited([2, 10]), [], known_frames=[10, 20, 30])["identifiers"][0]["frames"] == [2, 10]


def test_no_known_frames_changes_nothing__detector_9_4():
    assert rules.settle(_cited([1, 2]), [])["identifiers"][0]["frames"] == [1, 2]


def test_positions_count_the_frames_the_model_was_shown_not_the_whole_index__detector_9_5(monkeypatch):
    # 12 frames, the 8 sharpest (100 to 107) are sent; position 9 is no frame the model saw.
    frames = [
        {"index": 100 + n, "t_seconds": 0.0, "bucket": 0, "sharpness": 100.0 - n, "key": f"f_{n}.jpg"}
        for n in range(12)
    ]
    index = {"video_sha256": VIDEO, "ffmpeg_filter": FILTER, "frames": frames, "crops": [], "ocr": []}
    monkeypatch.setattr(run_module, "media_index", lambda job: index)
    monkeypatch.setattr(run_module, "_blocks", lambda job, index: [])

    def cited_frames(*cited: int) -> list[int]:
        answer = with_example()
        answer["identifiers"][0]["frames"] = list(cited)
        monkeypatch.setattr(run_module.llm, "run", lambda *args, **kwargs: Detection.model_validate(answer))
        return run(Job(replay=False), {})["detection_result"]["identifiers"][0]["frames"]

    assert cited_frames(1, 8, 9) == [1, 8, 9]
    assert cited_frames(1, 8) == [100, 107]
