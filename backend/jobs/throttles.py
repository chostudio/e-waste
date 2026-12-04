"""Rate limits on job creation per client IP, a safeguard from the code review of 2026-11-20.

Only the two requests that create a job are limited. Polling, the pause endpoints and deletion are not, so a
client that got its job never runs into the limit. Each rate is a setting read on every request ("20/hour").
"""

from django.conf import settings
from django.core.cache import caches
from django.utils import timezone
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


def within_daily_cap() -> bool:
    """Count one more live job for today (UTC) across all clients; False once LIVE_JOBS_PER_DAY is passed.

    Each live job calls Nova and costs money, and the per-address limits do not bound the total, so this caps
    the day's spend. The count lives in the throttle cache (Redis on the VM), where `incr` is atomic.
    """
    cache = caches["throttle"]
    key = f"live_jobs:{timezone.now().date().isoformat()}"
    cache.add(key, 0, timeout=2 * 24 * 3600)
    return cache.incr(key) <= settings.LIVE_JOBS_PER_DAY


class DemoJobThrottle(JobCreateThrottle):
    scope = "demo_job"
    rate_setting = "DEMO_JOB_RATE"


class UploadJobThrottle(JobCreateThrottle):
    scope = "upload_job"
    rate_setting = "UPLOAD_JOB_RATE"
