"""Property: no request other than POST /api/jobs/demo produces a job with `replay` set.

Orchestrator spec input, requirement 11 and its property list. The upload API is the new way to create a
job, so the property is tested over random sequences of every route, with bodies that ask for replay.
"""

import pytest
from django.core.cache import caches
from hypothesis import HealthCheck, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st
from rest_framework.test import APIClient

from jobs.models import Job

pytestmark = pytest.mark.django_db

NO_JOB = "00000000-0000-4000-8000-000000000000"
json_values = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=6),
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(st.text(max_size=6), inner, max_size=3),
    max_leaves=6,
)
FIELDS = ["replay", "status", "candidate_index", "idea_id"]
bodies = st.one_of(
    st.just({"replay": True}),
    st.dictionaries(st.sampled_from(FIELDS), json_values, max_size=3),
    json_values,
)
ACTIONS = ["create", "demo", "uploaded", "confirm", "inventory", "choose", "get", "delete", "reboot"]
steps = st.lists(st.tuples(st.sampled_from(ACTIONS), bodies, st.integers(0, 9)), min_size=1, max_size=8)


@hypothesis_settings(
    max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(steps)
def test_no_request_but_post_demo_produces_a_job_with_replay__orchestrator_11(sequence):
    caches["throttle"].clear()
    api = APIClient()
    made, made_by_demo = [], set()
    for action, body, pick in sequence:
        target = made[pick % len(made)] if made else NO_JOB
        if action in ("create", "demo"):
            response = api.post("/api/jobs" if action == "create" else "/api/jobs/demo", body, format="json")
            assert response.status_code == 201
            made.append(response.json()["id"])
            if action == "demo":
                made_by_demo.add(made[-1])
        elif action == "get":
            api.get(f"/api/jobs/{target}")
        elif action == "delete":
            api.delete(f"/api/jobs/{target}")
        else:
            api.post(f"/api/jobs/{target}/{action}", body, format="json")

    existing = {str(pk) for pk in Job.objects.filter(pk__in=made).values_list("id", flat=True)}
    replayed = {str(pk) for pk in Job.objects.filter(pk__in=made, replay=True).values_list("id", flat=True)}
    assert replayed == made_by_demo & existing
