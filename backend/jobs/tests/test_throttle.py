"""Rate limits on job creation per client IP, a safeguard from the code review of 2026-11-20.

The judges' VM drives one demo job a day from its own address (infra spec input, requirement 10); no other
client may be able to use up that budget, and no call after the creation may be refused.
"""

import pytest
from rest_framework.test import APIClient

from jobs.models import Job
from jobs.throttles import JobCreateThrottle

pytestmark = pytest.mark.django_db(transaction=True)

VISITOR, VM = "203.0.113.5", "198.51.100.7"
DAY = 24 * 3600


def demo(api: APIClient, **headers) -> int:
    return api.post("/api/jobs/demo", {}, format="json", **headers).status_code


def test_demo_jobs_are_limited_per_client_address__review_rate_limit(settings):
    settings.DEMO_JOB_RATE = "2/hour"
    visitor, other = APIClient(REMOTE_ADDR=VISITOR), APIClient(REMOTE_ADDR=VM)
    assert [demo(visitor) for _ in range(3)] == [201, 201, 429]
    refused = visitor.post("/api/jobs/demo", {}, format="json")
    assert int(refused["Retry-After"]) > 0
    assert demo(other) == 201


def test_uploads_have_a_limit_of_their_own__review_rate_limit(settings):
    settings.UPLOAD_JOB_RATE = "1/hour"
    api = APIClient(REMOTE_ADDR=VISITOR)
    assert [api.post("/api/jobs", {}, format="json").status_code for _ in range(2)] == [201, 429]
    assert demo(api) == 201


def test_live_jobs_stop_at_a_daily_cap_for_all_clients_together__spend_cap(settings):
    settings.LIVE_JOBS_PER_DAY = 2
    answers = [APIClient(REMOTE_ADDR=f"203.0.113.{n}").post("/api/jobs", {}, format="json") for n in range(3)]
    assert [a.status_code for a in answers] == [201, 201, 429]
    assert "sample" in answers[2].json()["error"]
    assert Job.objects.count() == 2
    assert demo(APIClient(REMOTE_ADDR=VISITOR)) == 201, "the recorded demo is not part of the live cap"


def test_a_client_over_its_limit_can_still_drive_the_job_it_has__review_rate_limit(settings):
    settings.DEMO_JOB_RATE = "1/hour"
    api = APIClient(REMOTE_ADDR=VM)
    doc = api.post("/api/jobs/demo", {}, format="json").json()
    assert demo(api) == 429
    assert all(api.get(f"/api/jobs/{doc['id']}").status_code == 200 for _ in range(30))
    for entry in doc["recorded_inputs"]:
        response = api.post(f"/api/jobs/{doc['id']}{entry['endpoint']}", entry["body"], format="json")
        assert response.status_code == 200, response.json()
    assert api.delete(f"/api/jobs/{doc['id']}").status_code == 204


def test_other_clients_cannot_spend_the_daily_checks_budget__review_rate_limit(monkeypatch):
    """At the default rates: whatever a visitor does, the VM's one demo job a day is created."""
    clock = [1_000_000.0]
    monkeypatch.setattr(JobCreateThrottle, "timer", lambda self: clock[0])
    visitor, vm = APIClient(REMOTE_ADDR=VISITOR), APIClient(REMOTE_ADDR=VM)
    for _ in range(3):
        answers = [demo(visitor) for _ in range(100)]
        assert 429 in answers, "the default rate must limit a client that keeps creating jobs"
        assert demo(vm) == 201
        clock[0] += DAY


def test_with_no_proxy_the_header_is_ignored_and_the_peer_address_counts__review_rate_limit(settings):
    """NUM_PROXIES=0 (scripts/staging.sh): DRF's get_ident answers REMOTE_ADDR, so a client cannot pick its
    own address by sending X-Forwarded-For."""
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "NUM_PROXIES": 0}
    settings.DEMO_JOB_RATE = "1/hour"
    api = APIClient(REMOTE_ADDR=VISITOR)
    assert demo(api, HTTP_X_FORWARDED_FOR="1.1.1.1") == 201
    assert demo(api, HTTP_X_FORWARDED_FOR="2.2.2.2") == 429
    assert demo(APIClient(REMOTE_ADDR=VM), HTTP_X_FORWARDED_FOR="1.1.1.1") == 201


def test_an_address_put_in_front_of_the_proxys_cannot_escape_the_limit__review_rate_limit(settings):
    """Caddy appends the real client address to X-Forwarded-For; anything before it is the client's own."""
    settings.DEMO_JOB_RATE = "1/hour"
    api = APIClient(REMOTE_ADDR="10.89.0.2")  # Caddy's address on the container network
    assert demo(api, HTTP_X_FORWARDED_FOR=f"1.2.3.4, {VISITOR}") == 201
    assert demo(api, HTTP_X_FORWARDED_FOR=f"5.6.7.8, {VISITOR}") == 429
    assert demo(api, HTTP_X_FORWARDED_FOR=VM) == 201
