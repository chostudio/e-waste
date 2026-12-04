"""Settings, read from the environment (.env.example lists the variables).

With no environment at all the project still starts: SQLite in this folder and no broker. Tests rely on that.
"""

import os
import shlex
from pathlib import Path

import dj_database_url
from celery.schedules import crontab
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/ in a checkout, /opt/app-root/src in the image
# The folder that holds schemas/, templates/ and fixtures/: next to BASE_DIR in both layouts.
DATA_ROOT = Path(os.environ.get("DATA_ROOT") or BASE_DIR.parent)


def _names(value: str) -> list[str]:
    return [name.strip() for name in value.split(",") if name.strip()]


DEBUG = os.environ.get("DJANGO_DEBUG") == "1"
# Nothing the API stores is signed with this key (no sessions, no cookies), so a per-process random key is a
# safe fallback when the variable is unset. Every deployment sets it.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or get_random_secret_key()
# Health probes reach the API by pod IP or 127.0.0.1, and Caddy or the OpenShift Route has already routed by
# host name before a request gets here. The API builds no absolute URLs from the Host header.
ALLOWED_HOSTS = _names(os.environ.get("DJANGO_ALLOWED_HOSTS", "*"))

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "rest_framework",
    "jobs",
]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware"]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False

DATABASE_URL = os.environ.get("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'dev.sqlite3'}"
DATABASES = {"default": dj_database_url.parse(DATABASE_URL)}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

USE_TZ = True
TIME_ZONE = "UTC"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# JSON in, JSON out, and no accounts: the job id in the URL is the only secret in v1.
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}

CELERY_BROKER_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
CELERY_TASK_DEFAULT_QUEUE = "default"
CELERY_TASK_IGNORE_RESULT = True
# Set to 1 to run each chain inside the request, with no broker and no worker.
CELERY_TASK_ALWAYS_EAGER = os.environ.get("CELERY_TASK_ALWAYS_EAGER") == "1"

# Stages that have no implementation yet. A stand-in stores the stage's recorded output for the demo-drive job
# and fails any other job (docs/kiro-inputs/SLICE.md, S1). Removing a name switches that stage to
# agents/<name>/run.py.
# `safety` left the list on 2026-12-01: agents/safety/ runs the rule table on every job and calls no model
# (backend/README.md, "The safety stage"). `researcher` and `ideator` left it on 2026-12-03
# (agents/researcher/, agents/ideator/), so no stage is a stand-in by default.
DEFAULT_STANDINS = ""
STAGE_STANDINS = frozenset(_names(os.environ.get("STAGE_STANDINS", DEFAULT_STANDINS)))

# Model calls (agents/llm/). bedrock and anthropic call Claude, nova calls Amazon Nova 2 Lite on Bedrock;
# replay reads fixtures and calls nothing.
# A job with its replay flag set replays whatever this says.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "replay")
# Stand-in models on Bedrock, for an account without quota for the 5.5 models: "logical name=Bedrock model id"
# pairs with commas between them, such as "sonnet-5.5=global.anthropic.claude-sonnet-4-6". Empty: no stand-in.
# A fixture recorded through a stand-in names the model that answered in its `model_id`.
BEDROCK_MODEL_IDS = os.environ.get("BEDROCK_MODEL_IDS", "")
# The `anthropic_version` a stand-in call carries. Bedrock takes the SDK's own default (2026-10-21) only for
# Claude 4.7 and later models, so a stand-in older than that needs "bedrock-2023-05-31".
BEDROCK_STANDIN_API_VERSION = os.environ.get("BEDROCK_STANDIN_API_VERSION", "")
# 1: let `manage.py record_stage` store its successful live calls as fixtures. A job never records.
LLM_RECORD = os.environ.get("LLM_RECORD") == "1"
# The Researcher's web search (agents/tools/web.py): "duckduckgo" (no key; its lite page, which may ask for a
# challenge from a busy address, then Bing) or "brave" (Brave Search API, needs BRAVE_API_KEY).
SEARCH_PROVIDER = os.environ.get("SEARCH_PROVIDER", "duckduckgo")
BRAVE_API_KEY = os.environ.get("BRAVE_API_KEY", "")
# Replay fixtures (fixtures/<stage>/), tool records (fixtures/tools/<tool>/) and the demo's recorded media.
FIXTURES_ROOT = DATA_ROOT / "fixtures"

# --- Uploads, object storage, the media stage, housekeeping and rate limits (second pass) ---

# Object storage over the S3 API: SeaweedFS in compose.yaml, Amazon S3 on the VM. Every object of a job lives
# under jobs/<job id>/ (jobs/storage.py). With no endpoint URL boto3 talks to Amazon S3, and with no keys it
# uses its own credential chain (the instance role on the VM).
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL") or None
# The endpoint the user's browser reaches for the presigned upload, when it differs from the API's own (in
# compose the API reaches http://s3:8333 and the browser http://127.0.0.1:8333).
S3_PUBLIC_ENDPOINT_URL = os.environ.get("S3_PUBLIC_ENDPOINT_URL") or S3_ENDPOINT_URL
S3_BUCKET = os.environ.get("S3_BUCKET", "e-waste-dev")
# Also the Bedrock client's region (agents/llm/providers.py).
AWS_REGION = os.environ.get("AWS_REGION", "us-west-2")
# The object store's own keys. S3_* wins, so a host with its own store (scripts/vm-live.sh) keeps the instance
# role for Bedrock: the AWS_* names would also be read by boto3's credential chain for every other client.
AWS_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID") or os.environ.get("AWS_ACCESS_KEY_ID") or None
AWS_SECRET_ACCESS_KEY = (
    os.environ.get("S3_SECRET_ACCESS_KEY") or os.environ.get("AWS_SECRET_ACCESS_KEY") or None
)
# Whether POST /api/jobs hands out upload URLs at all. Off unless set to 1: the web client's VITE_LIVE_UPLOADS
# only hides the button, so a public host that serves the recorded demo alone refuses uploads here.
LIVE_UPLOADS = os.environ.get("LIVE_UPLOADS") == "1"
# How long the presigned upload URL stays valid, and the largest video POST /uploaded accepts. A 30-second
# 4K60 HEVC phone clip is about 220 MB.
UPLOAD_URL_SECONDS = int(os.environ.get("UPLOAD_URL_SECONDS", "600"))
UPLOAD_MAX_BYTES = int(os.environ.get("UPLOAD_MAX_BYTES", str(300 * 1000 * 1000)))
# The media stage's ffmpeg. The app image has one on PATH; tests take imageio-ffmpeg's binary.
FFMPEG_BIN = os.environ.get("FFMPEG_BIN", "ffmpeg")

# The origins whose browsers may PUT the video to the bucket; `manage.py ensure_bucket` writes them into the
# bucket's CORS rule. Default: this site's own origin, else the Vite dev server.
SITE_HOST = os.environ.get("SITE_HOST", "")
UPLOAD_CORS_ORIGINS = _names(os.environ.get("UPLOAD_CORS_ORIGINS", "")) or (
    [f"https://{SITE_HOST}"] if SITE_HOST else ["http://localhost:5173", "http://127.0.0.1:5173"]
)
# How long a presigned URL of a stored model file stays valid (the status document's `files`). The client
# gets fresh ones with every status document. One signed with temporary credentials, such as the VM's instance
# role, also ends when those credentials do.
MODEL_URL_SECONDS = int(os.environ.get("MODEL_URL_SECONDS", "3600"))

# --- The bpy worker stage (agents/bpy_worker/; docs/kiro-inputs/bpy-worker.md, "Runner contract") ---

# How a job that is not the demo gets its 3D model. The demo job never needs a runner: it replays the model
# baked in fixtures/demo/model/.
#   none           no runner; the stage fails such a job and says so
#   local          BLENDER_COMMAND as a subprocess of the worker: a checkout with Blender or the bpy wheel
#   podman         one container from BLENDER_IMAGE through the Podman socket (the judges' VM)
#   openshift-job  not built; the stage refuses it
BLENDER_RUNNER = os.environ.get("BLENDER_RUNNER") or "none"
# The `local` runner's command; the stage appends `<in_dir> <out_dir>`. blender/README.md has the other form,
# for the bpy wheel: uv run --no-project --python 3.13 --with bpy==5.2.3 python <path to worker.py> --
BLENDER_COMMAND = os.environ.get("BLENDER_COMMAND") or (
    "blender -b --factory-startup --python-exit-code 1 --python "
    f"{shlex.quote(str(DATA_ROOT / 'blender' / 'worker.py'))} --"
)
# The longest one worker run may take, as the OpenShift Job's activeDeadlineSeconds. It must stay under
# CELERY_TASK_SOFT_TIME_LIMIT (780 s by default), which also covers the uploads after the run.
BLENDER_TIMEOUT_SECONDS = int(os.environ.get("BLENDER_TIMEOUT_SECONDS", "600"))
# Where the stage makes each run's folder. Unset: the system's temporary folder for `local`, and /work/models
# for `podman`, where the Quadlet unit mounts the volume below.
BLENDER_WORK_DIR = os.environ.get("BLENDER_WORK_DIR", "")
# The `podman` runner: the Blender image, the named volume it shares with the modeling worker (mounted at the
# same path on both sides), and the Podman socket. deploy/vm/quadlet/worker-modeling.container sets all three.
BLENDER_IMAGE = os.environ.get("BLENDER_IMAGE", "")
BLENDER_WORK_VOLUME = os.environ.get("BLENDER_WORK_VOLUME", "")
CONTAINER_HOST = os.environ.get("CONTAINER_HOST") or "unix:///run/podman/podman.sock"

# POST /inventory stores a new version each time; a job takes at most this many.
MAX_INVENTORY_VERSIONS = int(os.environ.get("MAX_INVENTORY_VERSIONS", "20"))
# POST /identify reruns the Researcher (a model call and a search) each time; a job takes at most this many.
MAX_IDENTIFICATIONS = int(os.environ.get("MAX_IDENTIFICATIONS", "3"))

# Housekeeping (jobs/housekeeping.py), run by Celery beat on its own `housekeeping` queue, whose one small
# worker also runs beat (`worker-housekeeping`; one beat per deployment). The sweep deletes raw videos 24
# hours after upload, demo jobs older than 24 hours and objects of deleted jobs. It runs once an hour, at a
# fixed minute, so no video outlives its 24 hours by more than an hour. A crontab entry fires even when the
# worker restarts more often than hourly, which an interval kept in a schedule file in /tmp does not.
# A stage that is running is stuck after STUCK_JOB_MINUTES, measured from its own start. A job waiting for a
# worker has made no progress yet: it is stuck after QUEUED_JOB_MINUTES, measured from its last update.
STUCK_JOB_MINUTES = int(os.environ.get("STUCK_JOB_MINUTES", "15"))
QUEUED_JOB_MINUTES = int(os.environ.get("QUEUED_JOB_MINUTES", "60"))
SWEEP_MINUTE = int(os.environ.get("SWEEP_MINUTE", "17"))
CELERY_BEAT_SCHEDULE = {
    "sweep-expired": {"task": "jobs.tasks.sweep_expired", "schedule": crontab(minute=SWEEP_MINUTE)},
    "fail-stuck-jobs": {"task": "jobs.tasks.fail_stuck_jobs", "schedule": 60.0},
}
# The housekeeping tasks do not share the media and model stages' two slots on `default`.
CELERY_TASK_ROUTES = {
    "jobs.tasks.sweep_expired": {"queue": "housekeeping"},
    "jobs.tasks.fail_stuck_jobs": {"queue": "housekeeping"},
}
# No task runs as long as the watchdog's limit: it is stopped (soft limit first, so the stage can fail the job
# with a reason) before the watchdog would fail the job under it.
CELERY_TASK_TIME_LIMIT = max(60, (STUCK_JOB_MINUTES - 1) * 60)
CELERY_TASK_SOFT_TIME_LIMIT = CELERY_TASK_TIME_LIMIT - min(60, CELERY_TASK_TIME_LIMIT // 2)
# A worker takes one task at a time, so a long stage does not hold back tasks queued behind it.
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

# Job creation per client IP (jobs/throttles.py). The VM's daily check makes one demo job a day, from its own
# address, so other clients cannot spend its budget. NUM_PROXIES=1: the client is the last X-Forwarded-For
# entry, the one Caddy writes; an address a client puts in front of it is ignored.
DEMO_JOB_RATE = os.environ.get("DEMO_JOB_RATE", "20/hour")
UPLOAD_JOB_RATE = os.environ.get("UPLOAD_JOB_RATE", "10/hour")
# Live (upload) jobs per UTC day, all clients together: each calls Nova and costs money (jobs/throttles.py).
LIVE_JOBS_PER_DAY = int(os.environ.get("LIVE_JOBS_PER_DAY", "40"))
REST_FRAMEWORK["NUM_PROXIES"] = int(os.environ.get("NUM_PROXIES", "1"))
# The throttle counts live in Redis when there is one, so every gunicorn worker sees the same count.
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "throttle": (
        {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": os.environ["REDIS_URL"]}
        if os.environ.get("REDIS_URL")
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "throttle"}
    ),
}
