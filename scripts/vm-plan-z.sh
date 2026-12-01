#!/usr/bin/env bash
# Plan Z for the judges' host: when the images do not build or the phase-1 units do not hold, serve the recorded
# demo job the one way this app has run so far, as scripts/staging.sh does: gunicorn from the checkout, every
# Celery chain inside the request, SQLite, replay, and the built client. Here Caddy stands in front for TLS, and
# systemd keeps both up across a restart of the machine. Run it on the same instance, in the pushed checkout:
#
#   sudo SITE_HOST=<the public host name> bash scripts/vm-plan-z.sh
#
# It needs neither of the two images this repository builds. It removes the phase-1 units (same ports) and
# leaves their database and images alone; scripts/vm-up.sh switches back. Safe to run again after a new push.
# When the client does not build on the instance either, build it on the laptop, push with
# `bash scripts/vm-push.sh <ssh host> --with-dist`, and add USE_PUSHED_DIST=1 to the command above.
# Never run: scripts/staging.sh has run, on a laptop and on a Linux server; this script has not.
set -euo pipefail
cd "$(dirname "$0")/.."
repo="$PWD"
# shellcheck source=scripts/vm-lib.sh
. scripts/vm-lib.sh

env_file="$etc_dir/planz.env"
opt=$root/opt/e-waste
data=$root/var/lib/e-waste
# The image deploy/containers/Containerfile.web builds the client in, and the uv its app image installs with.
node_image=registry.access.redhat.com/ubi9/nodejs-22
uv_package="uv==0.13.5"
caddy_image=$(sed -n 's/^Image=//p' deploy/vm/planz/planz-caddy.container)
# A mirror owned by root: the service's user only reads it.
copy() { rsync -a --delete --no-owner --no-group "$@"; }

preflight "$repo"
# The host name of an earlier phase-1 try on this instance serves when none is given.
host=$(SITE_HOST="${SITE_HOST:-$(kept "$etc_dir/app.env" SITE_HOST)}" site_host "$env_file")

say "Packages"
dnf install -y -q podman python3 python3.12 python3.12-pip rsync
command -v curl > /dev/null || dnf install -y -q curl
open_firewall
id ewaste > /dev/null 2>&1 || useradd --system --home-dir "$data" --shell /sbin/nologin ewaste
install -d -m 0755 "$etc_dir" "$quadlet_dir" "$unit_dir" "$libexec_dir" "$opt" "$opt/client"
install -d -m 0750 -o ewaste -g ewaste "$data"

say "Copying the backend and its data to $opt"
for folder in backend schemas templates fixtures; do
  copy --exclude .venv --exclude __pycache__ --exclude '*.sqlite3' --exclude staticfiles --exclude mutants \
    "$folder/" "$opt/$folder/"
done

say "Python 3.12 environment from backend/uv.lock"
[ -x "$opt/tools/bin/pip" ] || python3.12 -m venv "$opt/tools"
"$opt/tools/bin/pip" install -q "$uv_package"
UV_PROJECT_ENVIRONMENT="$opt/venv" UV_PYTHON=/usr/bin/python3.12 UV_PYTHON_DOWNLOADS=never \
  "$opt/tools/bin/uv" sync --locked --no-dev --project "$opt/backend"

if [ "${USE_PUSHED_DIST:-}" = 1 ]; then
  say "Taking the client build from web/dist"
  [ -f web/dist/index.html ] \
    || die "web/dist/index.html is not in this checkout: build on the laptop and push with --with-dist"
  copy web/dist/ "$opt/client/"
else
  say "Building the client in $node_image"
  copy --exclude node_modules --exclude dist web/ "$opt/web-build/"
  podman run --rm --user 0 --security-opt label=disable -v "$opt/web-build:/work" -w /work "$node_image" \
    sh -c 'npm ci && npm run build'
  copy "$opt/web-build/dist/" "$opt/client/"
fi

say "Writing $env_file"
secret_key=$(kept "$env_file" DJANGO_SECRET_KEY)
[ -n "$secret_key" ] || secret_key=$(random_hex)
write_private "$env_file" << EOF
# Written by scripts/vm-plan-z.sh. Plan Z: what scripts/staging.sh sets, for the recorded demo job only.
DJANGO_SECRET_KEY=$secret_key
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=$host,127.0.0.1,localhost
DATABASE_URL=sqlite:///$data/planz.sqlite3
CELERY_TASK_ALWAYS_EAGER=1
LLM_PROVIDER=replay
SITE_HOST=$host
AWS_EC2_METADATA_DISABLED=true
EOF

say "Migrating the SQLite database"
(
  set -a
  # shellcheck disable=SC1090
  . "$env_file"
  set +a
  cd "$opt/backend"
  runuser -u ewaste -- "$opt/venv/bin/python" manage.py migrate --noinput
)

say "Checking the Caddyfile with the stock Caddy image"
podman image exists "$caddy_image" || podman pull -q "$caddy_image"
install -m 0644 deploy/vm/planz/Caddyfile "$etc_dir/planz.Caddyfile.new"
podman run --rm -e "SITE_HOST=$host" --security-opt label=disable \
  -v "$etc_dir/planz.Caddyfile.new:/etc/caddy/Caddyfile:ro" "$caddy_image" \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile > /dev/null \
  || die "Caddy rejects deploy/vm/planz/Caddyfile; run the same command without the redirect to see why"
mv -f "$etc_dir/planz.Caddyfile.new" "$etc_dir/planz.Caddyfile"

say "Replacing the phase-1 units with Plan Z"
remove_phase1
install -m 0755 deploy/vm/ewaste-daily-check deploy/vm/ewaste-demo-prune "$libexec_dir/"
install -m 0644 deploy/vm/planz/ewaste-planz-api.service deploy/vm/planz/ewaste-planz-check.service \
  deploy/vm/planz/ewaste-planz-check.timer "$unit_dir/"
install -m 0644 deploy/vm/planz/planz-caddy.container "$quadlet_dir/"
relabel "$opt" "$libexec_dir" "$unit_dir" "$quadlet_dir"
systemctl daemon-reload
quadlet_ready planz-caddy.service
systemctl enable ewaste-planz-api.service
systemctl restart ewaste-planz-api.service planz-caddy.service
if ! wait_for "the API answers on loopback" 20 \
  curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:18080/api/health; then
  journalctl -u ewaste-planz-api -n 30 --no-pager >&2 || true
  die "gunicorn did not answer on /api/health"
fi

public_check "$host" ewaste-planz-check.service ewaste-planz-check.timer planz-caddy.service

say "Plan Z is up: https://$host"
systemctl is-active ewaste-planz-api.service planz-caddy.service ewaste-planz-check.timer
