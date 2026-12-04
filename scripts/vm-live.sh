#!/usr/bin/env bash
# Live mode of the judges' host: a judge's own video runs through the real stages, on top of phase 1.
# Run it on the instance after scripts/vm-up.sh, in the same checkout:
#
#   sudo bash scripts/vm-live.sh            # the model provider follows the instance role (below)
#   sudo PROVIDER=replay bash scripts/vm-live.sh
#
# What it adds, all on this host:
# - an object store (SeaweedFS, deploy/vm/live/seaweedfs.container) with its own random keys, which the
#   browser reaches over TLS on s3.<SITE_HOST> (deploy/vm/live/Caddyfile.s3);
# - Blender: the e-waste-blender image built here, and the modeling worker starting one Blender container per job
#   through the Podman socket (deploy/vm/phase2/worker-modeling.container's settings, as a drop-in);
# - a live model: LLM_PROVIDER=nova in the five app units when the instance has a role, else replay.
# Phase-1 files stay as they are. Each app unit gets a drop-in, <unit>.container.d/live.conf, that adds
# /etc/e-waste/live.env and, when present, /etc/e-waste/keys.env (search keys, written by the owner by hand).
# Safe to run again; vm-up.sh runs it at its end whenever live.env exists. Rollback: deploy/vm/README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
repo="$PWD"
# shellcheck source=scripts/vm-lib.sh
. scripts/vm-lib.sh

app_env="$etc_dir/app.env"
live_env="$etc_dir/live.env"
keys_env="$etc_dir/keys.env"
s3_config="$etc_dir/s3.json"
app_image=localhost/e-waste-app:prod
web_image=localhost/e-waste-web:prod
blender_image=localhost/e-waste-blender:prod
bucket=e-waste-jobs
app_names="api worker-default worker-research worker-housekeeping worker-modeling"

preflight "$repo"
[ -f "$app_env" ] || die "no $app_env: run scripts/vm-up.sh first"
host=$(site_host "$app_env")
s3_host="s3.$host"

# The instance role, read through IMDSv2. With one, boto3 finds Bedrock credentials by itself.
role=""
if token=$(curl -fsS -m 3 -X PUT http://169.254.169.254/latest/api/token \
  -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' 2> /dev/null); then
  role=$(curl -fsS -m 3 -H "X-aws-ec2-metadata-token: $token" \
    http://169.254.169.254/latest/meta-data/iam/security-credentials/ 2> /dev/null || true)
fi
provider="${PROVIDER:-}"
if [ -z "$provider" ]; then
  if [ -n "$role" ]; then provider=nova; else provider=replay; fi
fi
case "$provider" in
  nova | bedrock | replay) ;;
  *) die "PROVIDER must be nova, bedrock or replay, not $provider" ;;
esac
if [ "$provider" != replay ] && [ -z "$role" ]; then
  die "PROVIDER=$provider needs an instance role with bedrock:InvokeModel; this instance has none"
fi
say "Model provider: $provider${role:+ (instance role $role)}"
# LIVE_UPLOADS=1 lets visitors upload their own video, capped by LIVE_JOBS_PER_DAY (default 40) in the backend.
live_uploads="${LIVE_UPLOADS:-}"
case "$live_uploads" in
  "" | 0) live_uploads="" ;;
  1) [ "$provider" != replay ] || die "LIVE_UPLOADS=1 needs a live model provider, and this host replays" ;;
  *) die "LIVE_UPLOADS must be 1 or unset, not $live_uploads" ;;
esac
if [ -n "$live_uploads" ]; then say "Visitor uploads: on"; else say "Visitor uploads: off"; fi

say "Object store keys"
s3_key=$(kept "$live_env" S3_ACCESS_KEY_ID)
s3_secret=$(kept "$live_env" S3_SECRET_ACCESS_KEY)
[ -n "$s3_key" ] || s3_key=$(random_hex | cut -c1-20)
[ -n "$s3_secret" ] || s3_secret=$(random_hex)
write_private "$live_env" << EOF
# Written by scripts/vm-live.sh. Read after app.env, so a name here wins.
S3_BUCKET=$bucket
S3_ENDPOINT_URL=http://s3:8333
S3_PUBLIC_ENDPOINT_URL=https://$s3_host
S3_ACCESS_KEY_ID=$s3_key
S3_SECRET_ACCESS_KEY=$s3_secret
UPLOAD_CORS_ORIGINS=https://$host
# Phase 1 hides the metadata service; live mode needs it for the instance role.
AWS_EC2_METADATA_DISABLED=false
EOF
write_private "$s3_config" << EOF
{"identities": [{"name": "app", "credentials": [{"accessKey": "$s3_key", "secretKey": "$s3_secret"}],
  "actions": ["Admin", "Read", "Write", "List", "Tagging"]}]}
EOF
# The store's container runs as its own user and must read the file it is given.
chmod 0644 "$s3_config"

say "Blender image"
if ! podman image exists "$blender_image"; then
  blender_sha=$(sed -n 's/^BLENDER_SHA256=//p' .env.example)
  [ -n "$blender_sha" ] || die ".env.example has no BLENDER_SHA256"
  podman build --ignorefile deploy/vm/containerignore -f deploy/containers/Containerfile.blender \
    --build-arg "BLENDER_SHA256=$blender_sha" -t "$blender_image" .
fi
systemctl enable --now podman.socket

say "Drop-ins for the app units"
for name in $app_names; do
  install -d -m 0755 "$quadlet_dir/$name.container.d"
  {
    echo "# Written by scripts/vm-live.sh: live mode over the phase-1 unit."
    echo "[Container]"
    echo "EnvironmentFile=$live_env"
    if [ -f "$keys_env" ]; then echo "EnvironmentFile=$keys_env"; fi
    echo "Environment=LLM_PROVIDER=$provider"
    if [ -n "$live_uploads" ]; then echo "Environment=LIVE_UPLOADS=1"; fi
    if [ "$name" = worker-modeling ]; then
      echo "Environment=BLENDER_RUNNER=podman"
      echo "Environment=CONTAINER_HOST=unix:///run/podman/podman.sock"
      echo "Environment=BLENDER_IMAGE=$blender_image"
      echo "Environment=BLENDER_WORK_VOLUME=models"
      echo "Volume=models:/work/models"
      echo "Volume=/run/podman/podman.sock:/run/podman/podman.sock"
      echo "SecurityLabelDisable=true"
      echo "[Unit]"
      echo "Requires=podman.socket"
      echo "After=podman.socket"
    fi
  } > "$quadlet_dir/$name.container.d/live.conf"
done
install -m 0644 deploy/vm/live/seaweedfs.container "$quadlet_dir/"

say "Caddy: the site and $s3_host"
{
  cat deploy/vm/Caddyfile
  sed -e "s/S3_HOST/$s3_host/" -e "s/SITE_HOST/$host/" deploy/vm/live/Caddyfile.s3
} > "$etc_dir/Caddyfile.new"
podman run --rm -e "SITE_HOST=$host" -v "$etc_dir/Caddyfile.new:/etc/caddy/Caddyfile:ro,Z" "$web_image" \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile > /dev/null \
  || die "Caddy rejects the live Caddyfile ($etc_dir/Caddyfile.new)"
mv -f "$etc_dir/Caddyfile.new" "$etc_dir/Caddyfile"
chmod 0644 "$etc_dir/Caddyfile"
relabel "$etc_dir" "$quadlet_dir"
systemctl daemon-reload
quadlet_ready seaweedfs.service

say "Starting the object store"
systemctl start seaweedfs.service
wait_for "the object store answers" 40 podman exec api curl -sS -o /dev/null --max-time 3 http://s3:8333/ \
  || die "SeaweedFS did not come up: journalctl -u seaweedfs -n 50"
env_args=(--env-file "$app_env" --env-file "$live_env")
podman run --rm --network systemd-ewaste "${env_args[@]}" "$app_image" python manage.py ensure_bucket \
  || die "the bucket could not be made: journalctl -u seaweedfs -n 50"

say "Restarting the API, the workers and Caddy"
units=""
for name in $app_names; do units="$units $name.service"; done
# shellcheck disable=SC2086
systemctl restart $units caddy.service
wait_for "the API answers inside its container" 40 \
  podman exec api curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:8080/api/health \
  || die "the API did not answer on /api/health"
# shellcheck disable=SC2086
for name in $units caddy.service; do
  wait_for "$name is running" 10 systemctl is-active --quiet "$name" \
    || die "$name does not stay up: journalctl -u ${name%.service} -n 50"
done
wait_for "https://$s3_host answers" 40 curl -sS -o /dev/null --max-time 5 "https://$s3_host/" \
  || die "Caddy serves no certificate for $s3_host yet: journalctl -u caddy -n 50"

say "Live mode is up: https://$host (store https://$s3_host, provider $provider)"
podman ps --format '{{.Names}}\t{{.Status}}'
