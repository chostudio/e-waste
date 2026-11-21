# Judges' VM

One EC2 `t3.large` (x86-64, 8 GiB) on AlmaLinux 9, about $127 for 4 December 2026 to 29 January 2027. Podman Quadlet runs every service as a systemd unit; Caddy, from the `e-waste-web` image, serves the client and terminates TLS. Secrets come from SSM Parameter Store through the instance role, so the VM holds no AWS keys.

## Files

| Source | Installed to | Kind |
|---|---|---|
| `deploy/vm/ewaste-secrets` | `/usr/local/libexec/ewaste-secrets` | script run by the secrets unit |
| `deploy/vm/ewaste-daily-check` | `/usr/local/libexec/ewaste-daily-check` | script run by the daily-check unit |
| `deploy/vm/systemd/*` | `/etc/systemd/system/` | plain systemd units: the secrets oneshot, and two timers with their services (Blender image pull, daily check) |
| `deploy/vm/quadlet/*` | `/etc/containers/systemd/` | Quadlet files; `systemctl daemon-reload` turns each `.container` into a `.service` |
| `deploy/vm/Caddyfile` | `/etc/e-waste/Caddyfile` | mounted over the web image's own Caddyfile |

The Quadlet generator reads only `/etc/containers/systemd/` and ignores `.service` files there, so the plain units live apart from the Quadlet files.

## Install

Put the parameters below in SSM first: the secrets unit fails without them, and every app unit requires it.

```bash
sudo dnf install -y podman awscli2 python3
sudo mkdir -p /etc/e-waste /etc/containers/systemd
sudo install -D -m 0755 deploy/vm/ewaste-secrets /usr/local/libexec/ewaste-secrets
sudo install -D -m 0755 deploy/vm/ewaste-daily-check /usr/local/libexec/ewaste-daily-check
sudo install -m 0644 deploy/vm/systemd/* /etc/systemd/system/
sudo install -m 0644 deploy/vm/quadlet/* /etc/containers/systemd/
sudo install -m 0644 deploy/vm/Caddyfile /etc/e-waste/Caddyfile
sudo systemctl daemon-reload

# Plain units: enable them. podman.socket lets the modeling worker start Blender containers.
# ewaste-blender-pull.timer pulls the Blender image daily; --now also pulls it once, before the first job.
sudo systemctl enable --now ewaste-secrets.service podman.socket podman-auto-update.timer ewaste-blender-pull.timer

# Quadlet units cannot be enabled: their [Install] section already starts them at boot. Start them now.
sudo systemctl start postgres.service redis.service
# Over TCP: on first start, the image's init server listens on the Unix socket only, then restarts.
until sudo podman exec postgres pg_isready -q -h 127.0.0.1; do sleep 2; done

# Migrations run once per release, as a separate step, before the API serves the new code.
# The Quadlet network ewaste.network is named systemd-ewaste in Podman.
sudo podman run --rm --network systemd-ewaste --env-file /etc/e-waste/app.env \
  quay.io/ORG/e-waste-app:prod python manage.py migrate --noinput

# The bucket's CORS rule lets the browser PUT the video from https://$SITE_HOST (or UPLOAD_CORS_ORIGINS); without
# it real S3 blocks every upload. The instance role needs s3:PutBucketCORS for this one command. If S3 refuses the
# call, the command prints a warning and exits 0: set the rule by hand then (PUT, header Content-Type).
sudo podman run --rm --network systemd-ewaste --env-file /etc/e-waste/app.env \
  quay.io/ORG/e-waste-app:prod python manage.py ensure_bucket

# worker-housekeeping runs the sweep and the watchdog, and Celery beat: exactly one such unit.
sudo systemctl start api.service worker-default.service worker-housekeeping.service worker-research.service worker-modeling.service caddy.service

# Once the public URL answers: run the check by hand, then enable its timer.
sudo systemctl start ewaste-daily-check.service && sudo systemctl enable --now ewaste-daily-check.timer
```

The client build ships inside the `e-waste-web` image, so nothing is built on the VM. `podman-auto-update.timer` pulls the image of each Quadlet unit daily (the app and web `:prod` images, `postgres:17`, `redis:7`) and restarts the units whose image changed. It cannot see the Blender image, which no unit runs: the modeling worker starts it per job. `ewaste-blender-pull.timer` pulls that one daily, so the next job uses it. A release with new migrations needs the `podman run ... migrate` line again.

`api.container` health-checks `GET /api/health` every 30 seconds. After three failures Podman kills the container and systemd starts it again. Check with `sudo podman healthcheck run api`.

## Parameters in SSM

Store each run-time name from `.env.example` under `/app/e-waste/<NAME>`, as a `SecureString` when it is a secret. `ewaste-secrets` writes them to `/etc/e-waste/app.env`. Values must be single-line.

| Name | Value on the VM |
|---|---|
| `DJANGO_SECRET_KEY` | long random string (secret) |
| `DJANGO_DEBUG` | `0` |
| `POSTGRES_DB` | database name, for example `ewaste` |
| `POSTGRES_USER` | database user, for example `ewaste` |
| `POSTGRES_PASSWORD` | random, URL-safe characters only (secret) |
| `DATABASE_URL` | `postgres://<POSTGRES_USER>:<POSTGRES_PASSWORD>@postgres:5432/<POSTGRES_DB>` (secret). The host is the `postgres` container. |
| `REDIS_URL` | `redis://redis:6379/0` |
| `S3_BUCKET` | the e-waste bucket |
| `AWS_REGION` | `us-west-2` |
| `IFIXIT_API_KEY` | iFixit API key (secret) |
| `TAVILY_API_KEY` | Tavily API key (secret) |
| `SITE_HOST` | the public host name Caddy gets a certificate for; `ensure_bucket` allows uploads from `https://<SITE_HOST>` |
| `UPLOAD_CORS_ORIGINS` | optional: comma-separated origins the bucket's CORS rule allows, instead of `https://<SITE_HOST>` |
| `ALERT_TOPIC_ARN` | VM only: the SNS topic the daily check publishes failures to, with an email subscription |

Leave out `S3_ENDPOINT_URL` (the VM uses real S3), `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` (the instance role supplies credentials), `LLM_PROVIDER` (the units set `bedrock`), and `FFMPEG_URL` and `FFMPEG_SHA256` (build arguments, used only where the image is built). Postgres reads the three `POSTGRES_*` values only when it first creates its volume; changing them later needs `ALTER ROLE` in the database as well.

## Instance role

Allow `ssm:GetParametersByPath` on `arn:aws:ssm:*:*:parameter/app/e-waste/*`, `kms:Decrypt` on the parameter key, `sns:Publish` on the alert topic, and the S3 and Bedrock permissions the backend needs (`s3:PutBucketCORS` and `s3:GetBucketCORS` on the bucket, for `ensure_bucket`). Nothing else.

## Daily check

`ewaste-daily-check.timer` runs `ewaste-daily-check` once a day at 14:00 UTC. It drives the recorded demo-drive job against `https://SITE_HOST`: it starts the job with `POST /api/jobs/demo`, posts the next entry of the job's `recorded_inputs` at each pause, and waits for `ready`. Any other end, or a job that stops moving for 10 minutes, publishes the reason to `ALERT_TOPIC_ARN` and fails the unit, so a dead VM is noticed before a judge does. The job replays its fixtures, so the check costs nothing. Read the last run with `journalctl -u ewaste-daily-check.service`.
