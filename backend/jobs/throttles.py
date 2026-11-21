"""Rate limits on job creation per client IP, a safeguard from the code review of 2026-11-20.

Only the two requests that create a job are limited. Polling, the pause endpoints and deletion are not, so a
client that got its job never runs into the limit. Each rate is a setting read on every request ("20/hour").
"""

from django.conf import settings
from django.core.cache import caches
from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle


class JobCreateThrottle(SimpleRateThrottle):
    rate_setting = ""

    def __init__(self) -> None:
        # Counts live in the "throttle" cache: Redis when there is one, so every gunicorn worker shares them.
        self.cache = caches["throttle"]
        super().__init__()

    def get_rate(self) -> str:
        return getattr(settings, self.rate_setting)

    def get_cache_key(self, request: Request, view: object) -> str:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class DemoJobThrottle(JobCreateThrottle):
    scope = "demo_job"
    rate_setting = "DEMO_JOB_RATE"


class UploadJobThrottle(JobCreateThrottle):
    scope = "upload_job"
    rate_setting = "UPLOAD_JOB_RATE"
