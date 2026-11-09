---
inclusion: fileMatch
fileMatchPattern: ["deploy/**", "**/Containerfile*", "compose.yaml", ".tekton/**", ".github/workflows/**"]
---

# Deploy

Background: `docs/research/08-openshift.md` and `docs/research/15-reuse-deploy.md`.

## Where things run

| Environment | Where | Purpose |
|---|---|---|
| Local | Podman and `compose.yaml` on a laptop | daily development, replay mode |
| Sandbox | Red Hat Developer Sandbox (OpenShift) | Deployments, Route, Blender Job, one Tekton pipeline; the video |
| Judges | one EC2 `t3.large` (x86-64, AlmaLinux 9), Podman Quadlet and Caddy | the public URL, 2026-12-04 to 2027-01-29, about $127 |
| ROSA (optional) | one day only, after checking that credits cover it | interview story and B-roll |

The Sandbox ends a trial after 30 days and restarts pods every 12 hours, so the judges' URL lives on the VM.

## Images

- `deploy/containers/Containerfile.app` builds from `registry.access.redhat.com/ubi9/python-312`. Files are owned `1001:0` with `chmod -R g=u`, and the image runs as `USER 1001`. That one image runs gunicorn and every Celery queue (`default`, `research`, `modeling`); the command decides which.
- ffmpeg comes from a pinned FFmpeg-Builds `linux64-lgpl` static archive, checked against its SHA-256 at build time. EPEL's `ffmpeg-free` lacks the codecs phone videos need.
- `deploy/containers/Containerfile.blender` unpacks the official Blender tarball onto UBI 9. See `blender.md`.
- Images are public on Quay.io and carry no secrets.

## VM (judges)

- Quadlet units in `/etc/containers/systemd/` run api, worker-default, worker-research, worker-modeling, postgres, redis and caddy, with `Restart=always` and `AutoUpdate=registry`.
- Caddy serves the built web client and proxies `/api/*` to gunicorn on the same origin. There is no CORS and no CDN cost.
- A oneshot unit pulls `/app/e-waste/*` from SSM Parameter Store with the instance role into `/etc/e-waste/app.env` (mode 0600). No access keys live on the VM.

## OpenShift

- Kustomize: `deploy/openshift/base` plus `overlays/sandbox` and `overlays/rosa`.
- A NetworkPolicy in every namespace denies egress to `169.254.169.254/32`, so the research workers cannot reach the cloud metadata service.
- Blender runs as a Job with `activeDeadlineSeconds: 600`, `backoffLimit: 0`, `ttlSecondsAfterFinished` and CPU/memory limits.
- The Tekton pipeline uses the `git-clone` and `buildah` tasks, then `oc apply -k`.

## Secrets

Secrets live in SSM Parameter Store under `/app/e-waste/` and nowhere else: not in the repo, the images, `mcp.json` or fixtures.
