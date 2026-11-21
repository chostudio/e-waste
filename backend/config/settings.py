"""Settings, read from the environment (.env.example lists the variables).

With no environment at all the project still starts: SQLite in this folder and no broker. Tests rely on that.
"""

import os
from pathlib import Path

import dj_database_url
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
DEFAULT_STANDINS = "media,researcher,teardown,safety,ideator,manual,modeler,bpy_worker"
STAGE_STANDINS = frozenset(_names(os.environ.get("STAGE_STANDINS", DEFAULT_STANDINS)))

# Model calls (agents/llm/). bedrock or anthropic call the model; replay reads fixtures and calls nothing.
# A job with its replay flag set replays whatever this says.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "replay")
# 1: store every successful live call as a fixture. Recording is a deliberate human step.
LLM_RECORD = os.environ.get("LLM_RECORD") == "1"
# The Bedrock client's region; credentials come from the AWS credential chain.
AWS_REGION = os.environ.get("AWS_REGION", "")
# Replay fixtures (fixtures/<stage>/), tool records (fixtures/tools/<tool>/) and the demo's recorded media.
FIXTURES_ROOT = DATA_ROOT / "fixtures"
