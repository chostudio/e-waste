"""POST /api/jobs/{id}/identify: the user types the model from the label (spec: identify-by-label)."""

import pytest
from django.conf import settings
from hypothesis import given
from hypothesis import strategies as st
from rest_framework.test import APIClient

from agents.researcher import label
from jobs import demo, pipeline, views
from jobs.models import Artifact, Job, Kind, State
from jobs.validation import validate

# transaction=True: a pause endpoint starts the next segment when its transaction commits.
pytestmark = pytest.mark.django_db(transaction=True)

DETECTION = demo.recorded_output(Kind.DETECTION_RESULT)
VERIFIED = demo.recorded_output(Kind.VERIFIED_PRODUCT)


@pytest.fixture
def api() -> APIClient:
    return APIClient()


@pytest.fixture
def queued(monkeypatch) -> list[tuple[str, int]]:
    """The segments the endpoint starts; none runs."""
    started: list[tuple[str, int]] = []
    monkeypatch.setattr(views, "start_segment", lambda job_id, segment: started.append((job_id, segment)))
    return started


def waiting(**fields) -> Job:
    job = Job.objects.create(status=State.AWAITING_PRODUCT_CONFIRM, **fields)
    job.add_artifact(Kind.DETECTION_RESULT, DETECTION)
    job.add_artifact(Kind.VERIFIED_PRODUCT, VERIFIED)
    return job


def stored(job: Job, kind: str) -> Artifact:
    artifact = job.latest(kind)
    assert artifact is not None, f"the job has no {kind} artifact"
    return artifact


def identify(api: APIClient, job: Job, body):
    return api.post(f"/api/jobs/{job.id}/identify", body, format="json")


def test_a_typed_model_is_stored_and_the_researcher_is_queued__identify_3_5__3_8(api, queued):
    job = waiting()
    response = identify(api, job, {"model_text": "  WD Caviar AC28400 "})
    assert response.status_code == 200
    # The state change is committed before the answer, and only the Researcher is queued.
    assert response.json()["status"] == "researching"
    assert queued == [(str(job.id), 4)]
    assert stored(job, Kind.USER_IDENTIFICATION).payload == {"model_text": "WD Caviar AC28400"}
    detection = stored(job, Kind.DETECTION_RESULT)
    assert detection.version == 2
    assert [c["model"] for c in detection.payload["candidates"]][:2] == ["WD Caviar AC28400", "WD5000AAKX"]
    validate(Kind.DETECTION_RESULT, detection.payload)


def test_the_researcher_rerun_brings_the_job_back_to_the_pause__identify_3_6__3_8(api, monkeypatch):
    seen = []
    real = pipeline.runner_for

    def runner_for(stage):
        if stage.name != "researcher":
            return real(stage)

        def researcher(job, inputs):
            seen.append(inputs)
            return {Kind.VERIFIED_PRODUCT: VERIFIED}

        return researcher

    monkeypatch.setattr(pipeline, "runner_for", runner_for)
    job = waiting()
    response = identify(api, job, {"model_text": "AC28400"})
    assert response.status_code == 200
    job.refresh_from_db()
    assert job.status == State.AWAITING_PRODUCT_CONFIRM
    assert [i[Kind.DETECTION_RESULT]["candidates"][0]["model"] for i in seen] == ["AC28400"]
    assert stored(job, Kind.VERIFIED_PRODUCT).version == 2
    assert [m["candidate_index"] for m in job.template_matches] == [0, 1]  # worked out again
    assert set(job.stages) == {"researcher"}  # no other stage ran


@pytest.mark.parametrize("state", [s for s in State if s != State.AWAITING_PRODUCT_CONFIRM])
def test_identify_is_refused_outside_the_product_pause__identify_3_1(api, queued, state):
    job = Job.objects.create(status=state)
    response = identify(api, job, {"model_text": "AC28400"})
    assert response.status_code == 409
    assert response.json() == {"error": f"/identify is not accepted while the job is {state}"}
    assert queued == [] and not job.artifacts.exists()


@pytest.mark.parametrize(
    "body",
    [
        [],
        {},
        {"model_text": None},
        {"model_text": 12345},
        {"model_text": ["AC28400"]},
        {"model_text": "ab"},
        {"model_text": "   a  "},
        {"model_text": "x" * 81},
        {"model_text": "AC28400\nrm -rf"},
        {"model_text": "AC\t28400"},
        {"model_text": "AC\x0028400"},
        {"model_text": "!!!!"},
        {"model_text": "AC28400", "extra": 1},
    ],
)
def test_a_bad_body_is_refused_and_the_job_keeps_waiting__identify_3_2(api, queued, body):
    job = waiting()
    response = identify(api, job, body)
    assert response.status_code == 400
    job.refresh_from_db()
    assert job.status == State.AWAITING_PRODUCT_CONFIRM
    assert queued == [] and job.latest(Kind.USER_IDENTIFICATION) is None
    assert stored(job, Kind.DETECTION_RESULT).version == 1


@pytest.mark.parametrize("text", ["abc", "x" * 80, "  AC28400  ", "WD Caviar AC28400-00RTT1", "Modèle 5000"])
def test_text_at_the_limits_is_accepted__identify_3_2(api, queued, text):
    assert identify(api, waiting(), {"model_text": text}).status_code == 200


@given(st.text(max_size=120))
def test_only_printable_text_of_3_to_80_characters_is_stored_stripped__identify_3_2(text):
    job = waiting()
    try:
        views._identify(job, {"model_text": text})
    except views.BadInput:
        stripped = text.strip()
        assert not (
            3 <= len(stripped) <= 80 and stripped.isprintable() and any(c.isalnum() for c in stripped)
        )
    else:
        assert stored(job, Kind.USER_IDENTIFICATION).payload == {"model_text": text.strip()}


def test_the_demo_job_refuses_identify__identify_3_3(api):
    response = api.post("/api/jobs/demo", {}, format="json")
    job_id = response.json()["id"]
    answer = api.post(f"/api/jobs/{job_id}/identify", {"model_text": "AC28400"}, format="json")
    assert answer.status_code == 400
    assert "recorded path" in answer.json()["error"]
    assert Job.objects.get(pk=job_id).status == State.AWAITING_PRODUCT_CONFIRM
    assert not Job.objects.get(pk=job_id).artifacts.filter(kind=Kind.USER_IDENTIFICATION).exists()


def test_a_job_takes_a_limited_number_of_typed_models__identify_3_4(api, queued, settings):
    assert settings.MAX_IDENTIFICATIONS == 3
    job = waiting()
    answers = []
    for n in range(4):
        # Each answer sends the job to `researching`; put it back to the pause as the stage would.
        Job.objects.filter(pk=job.pk).update(status=State.AWAITING_PRODUCT_CONFIRM)
        answers.append(identify(api, job, {"model_text": f"AC2840{n}"}))
    assert [a.status_code for a in answers] == [200, 200, 200, 409]
    assert "at most 3 typed models" in answers[3].json()["error"]
    assert job.artifacts.filter(kind=Kind.USER_IDENTIFICATION).count() == 3
    assert len(queued) == 3


def test_a_second_answer_replaces_the_typed_candidate__identify_3_7(api, queued):
    job = waiting()
    identify(api, job, {"model_text": "AC28400"})
    Job.objects.filter(pk=job.pk).update(status=State.AWAITING_PRODUCT_CONFIRM)
    identify(api, job, {"model_text": "WD Caviar 28400"})
    candidates = stored(job, Kind.DETECTION_RESULT).payload["candidates"]
    assert [c["model"] for c in candidates] == ["WD Caviar 28400", "WD5000AAKX"]
    assert label.typed_index(candidates) == 0
    assert settings.MAX_IDENTIFICATIONS >= 2
