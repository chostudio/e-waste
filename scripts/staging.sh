#!/usr/bin/env bash
# A light staging copy with no containers: the API under gunicorn and the built web client under
# `vite preview`, both started from this checkout. For looking at the app on a tailnet, not for judges.
#
#   bash scripts/staging.sh <address to listen on> [web port] [api port]
#   bash scripts/staging.sh <tailscale ip>           # then open http://<that address>:18081
#
# What it is not: no Postgres (SQLite in backend/staging.sqlite3), no Redis and no worker (every Celery chain
# runs inside the request), no S3. The recorded demo job works; a job from an uploaded video does not.
# Stop it with: tmux kill-session -t ewaste-staging
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"
host="${1:?address to listen on, for example a Tailscale IP}"
web_port="${2:-18081}"
api_port="${3:-18080}"

(cd backend && uv sync -q \
  && DATABASE_URL="sqlite:///$root/backend/staging.sqlite3" uv run -q python manage.py migrate --noinput | tail -1)
(cd web && npm ci --silent && npm run build | tail -1)

tmux kill-session -t ewaste-staging 2>/dev/null || true
# The API listens on loopback only; the web server is the one door, and it proxies /api.
tmux new-session -d -s ewaste-staging -n api \
  "cd '$root/backend' && CELERY_TASK_ALWAYS_EAGER=1 LLM_PROVIDER=replay \
   DATABASE_URL='sqlite:///$root/backend/staging.sqlite3' \
   uv run gunicorn config.wsgi --bind 127.0.0.1:$api_port --workers 2 --timeout 60 2>&1 | tee '$root/backend/staging-api.log'"
tmux new-window -t ewaste-staging -n web \
  "cd '$root/web' && API_PROXY_TARGET=http://127.0.0.1:$api_port \
   __VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS=\$(hostname -f 2>/dev/null || hostname) \
   npx vite preview --host '$host' --port $web_port --strictPort 2>&1 | tee '$root/web/staging-web.log'"
echo "staging: http://$host:$web_port (tmux session ewaste-staging)"
