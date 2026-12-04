#!/usr/bin/env bash
# Phase 1 of the judges' host: the recorded demo job on one AlmaLinux 9 x86-64 instance, with nothing from AWS
# but the machine. Run it on the instance, in the checkout that scripts/vm-push.sh copied there:
#
#   sudo SITE_HOST=<the public host name> bash scripts/vm-up.sh
#
# It installs Podman, builds the two images, writes /etc/e-waste/app.env (random secrets, never printed),
# installs and starts the units of deploy/vm/quadlet/ and deploy/vm/systemd/, and checks the site from outside.
# Safe to run again: after a new push it rebuilds, migrates and restarts; the secrets and the database stay, and
# SITE_HOST may be left out. deploy/vm/README.md has the steps before and after, and the rollback.
# Never run: no image of this repository has been built anywhere yet.
set -euo pipefail
cd "$(dirname "$0")/.."
repo="$PWD"
# shellcheck source=scripts/vm-lib.sh
. scripts/vm-lib.sh

env_file="$etc_dir/app.env"
app_image=localhost/e-waste-app:prod
web_image=localhost/e-waste-web:prod
app_units="api.service worker-default.service worker-research.service worker-modeling.service worker-housekeeping.service"

preflight "$repo"
host=$(site_host "$env_file")
ffmpeg_url=$(sed -n 's/^FFMPEG_URL=//p' .env.example)
ffmpeg_sha=$(sed -n 's/^FFMPEG_SHA256=//p' .env.example)
if [ -z "$ffmpeg_url" ] || [ -z "$ffmpeg_sha" ]; then
  die ".env.example has no FFMPEG_URL and FFMPEG_SHA256 for the app image's build"
fi
if [ -n "$(kept "$env_file" S3_BUCKET)" ]; then
  die "$env_file names a bucket: this host is past phase 1, and this script would take that away"
fi

say "Packages"
# aardvark-dns resolves the container names (postgres, redis, api) on the units' network.
dnf install -y -q podman aardvark-dns python3
command -v curl > /dev/null || dnf install -y -q curl
install -d -m 0755 "$etc_dir" "$quadlet_dir" "$unit_dir" "$libexec_dir"
open_firewall

# build <image> <Containerfile> [build arguments]: the image this build replaces stays as :previous, for the
# rollback in deploy/vm/README.md.
build() {
  local image=$1 file=$2 before
  shift 2
  say "Building $image (the first build downloads its base images and takes several minutes)"
  before=$(podman image inspect --format '{{.Id}}' "$image" 2> /dev/null || true)
  podman build --ignorefile deploy/vm/containerignore -f "$file" -t "$image" "$@" .
  if [ -n "$before" ] && [ "$before" != "$(podman image inspect --format '{{.Id}}' "$image")" ]; then
    podman tag "$before" "${image%:prod}:previous"
  fi
}
build "$app_image" deploy/containers/Containerfile.app \
  --build-arg "FFMPEG_URL=$ffmpeg_url" --build-arg "FFMPEG_SHA256=$ffmpeg_sha"
# LIVE_UPLOADS=1 shows the upload button; the backend half is set by vm-live.sh. Unset: the recorded demo only.
build "$web_image" deploy/containers/Containerfile.web --build-arg "VITE_LIVE_UPLOADS=${LIVE_UPLOADS:-}"

say "Checking the images against what the units start"
# curl is the API unit's health command; gunicorn and celery are what the units run.
podman run --rm "$app_image" sh -c 'for tool in curl gunicorn celery; do
  command -v "$tool" > /dev/null || { echo "the app image has no $tool" >&2; exit 1; }
done' || die "the app image lacks a command that api.container or a worker unit starts"
# Caddy must accept the Caddyfile before it replaces the one in use.
install -m 0644 deploy/vm/Caddyfile "$etc_dir/Caddyfile.new"
podman run --rm -e "SITE_HOST=$host" -v "$etc_dir/Caddyfile.new:/etc/caddy/Caddyfile:ro,Z" "$web_image" \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile > /dev/null \
  || die "Caddy rejects deploy/vm/Caddyfile; run the same command without the redirect to see why"
mv -f "$etc_dir/Caddyfile.new" "$etc_dir/Caddyfile"

say "Writing $env_file"
secret_key=$(kept "$env_file" DJANGO_SECRET_KEY)
db_password=$(kept "$env_file" POSTGRES_PASSWORD)
if [ -z "$db_password" ] && podman volume exists pgdata; then
  die "the database volume pgdata exists, but $env_file no longer has its password. The database holds only demo jobs: stop postgres.service, run 'podman volume rm pgdata', and run this script again."
fi
[ -n "$secret_key" ] || secret_key=$(random_hex)
[ -n "$db_password" ] || db_password=$(random_hex)
write_private "$env_file" << EOF
# Written by scripts/vm-up.sh. Phase 1: the recorded demo job only, and nothing from AWS.
# Run the script again to change SITE_HOST. The two secrets are kept from run to run.
DJANGO_SECRET_KEY=$secret_key
DJANGO_DEBUG=0
# 127.0.0.1 is the Host of the API container's own health check.
DJANGO_ALLOWED_HOSTS=$host,127.0.0.1,localhost
POSTGRES_DB=ewaste
POSTGRES_USER=ewaste
POSTGRES_PASSWORD=$db_password
DATABASE_URL=postgres://ewaste:$db_password@postgres:5432/ewaste
REDIS_URL=redis://redis:6379/0
SITE_HOST=$host
# No instance role in phase 1: a storage call fails at once instead of asking the metadata service first.
AWS_EC2_METADATA_DISABLED=true
EOF

say "Installing the units"
# Plan Z holds ports 80 and 443 when it ran before. It goes only now, with both images built and checked, so a
# build that fails leaves a running Plan Z alone.
remove_planz
install -m 0755 deploy/vm/ewaste-secrets deploy/vm/ewaste-daily-check deploy/vm/ewaste-demo-prune "$libexec_dir/"
install -m 0644 deploy/vm/systemd/ewaste-secrets.service deploy/vm/systemd/ewaste-daily-check.service \
  deploy/vm/systemd/ewaste-daily-check.timer "$unit_dir/"
install -m 0644 deploy/vm/quadlet/* "$quadlet_dir/"
relabel "$libexec_dir" "$unit_dir" "$quadlet_dir"
systemctl daemon-reload
# shellcheck disable=SC2086
quadlet_ready postgres.service redis.service caddy.service $app_units
# The same check the unit runs, here with its message on the terminal.
EWASTE_ENV_FILE="$env_file" "$libexec_dir/ewaste-secrets" check
systemctl enable --now ewaste-secrets.service

say "Starting Postgres and Redis"
# Pulled here, so a slow registry cannot run into systemd's start timeout.
for unit_file in postgres redis; do
  image=$(sed -n 's/^Image=//p' "deploy/vm/quadlet/$unit_file.container")
  podman image exists "$image" || podman pull -q "$image"
done
systemctl start postgres.service redis.service
# Over TCP: on first start the image's init server listens on the Unix socket only, then restarts.
wait_for "Postgres accepts connections" 40 podman exec postgres pg_isready -q -h 127.0.0.1 \
  || die "Postgres did not come up: journalctl -u postgres -n 50"

say "Migrating the database"
# Once per release, before the API serves the new code. Quadlet names the network of ewaste.network systemd-ewaste.
podman run --rm --network systemd-ewaste --env-file "$env_file" "$app_image" python manage.py migrate --noinput \
  || die "the migration failed, so the API and the workers were not restarted on the new image"

say "Starting the API, the four workers and Caddy"
# shellcheck disable=SC2086
systemctl restart $app_units caddy.service
if ! wait_for "the API answers inside its container" 40 \
  podman exec api curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:8080/api/health; then
  journalctl -u api -n 30 --no-pager >&2 || true
  die "the API did not answer on /api/health"
fi
for name in $app_units caddy.service; do
  wait_for "$name is running" 10 systemctl is-active --quiet "$name" \
    || die "$name does not stay up: journalctl -u ${name%.service} -n 50"
done

public_check "$host" ewaste-daily-check.service ewaste-daily-check.timer caddy.service

say "Phase 1 is up: https://$host"
podman ps --format '{{.Names}}\t{{.Status}}'
free -m | sed -n '1,2p'

# A host in live mode stays in it: vm-up.sh put back the phase-1 Caddyfile, and vm-live.sh adds the store again.
if [ -f "$etc_dir/live.env" ]; then
  bash scripts/vm-live.sh
fi
