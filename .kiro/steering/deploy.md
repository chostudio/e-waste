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
| Judges | one EC2 `t3.large` (x86-64, AlmaLinux 9), Podman Quadlet and Caddy | the public URL, 2026-12-04 to 2027-01-29, about $127; live model calls on the D6 provider |
| ROSA (optional) | one day only, after checking that credits cover it | interview story and B-roll |

The Sandbox ends a trial after 30 days and restarts pods every 12 hours, so the judges' URL lives on the VM.

## Model calls per environment

- **Local and CI** default to `LLM_PROVIDER=replay` and spend nothing. Recording a fixture is a deliberate run with a live provider and `LLM_RECORD=1`.
- **The judges' VM** sets `LLM_PROVIDER` in every app unit to the live provider chosen under D6: `bedrock` unless the week-1 credit check says otherwise. A judge who films their own device gets a live run, at about $0.45 to $0.76 a job.
- **The recorded demo-drive job is always available in replay**, so judges can try the app without spending. `POST /api/jobs/demo` creates a job from the recorded demo video and sets the job's replay flag on the server; `llm.run` then reads fixtures for that job, and every tool and lookup its recorded result, whatever `LLM_PROVIDER` says. A client can never set the flag on its own upload. The endpoint is public, with no admin login: it takes no upload and no free input, so the flag can only ever replay the recorded video. The fixtures, the tool records and the recorded pause inputs (`fixtures/demo/inputs.json`) ship in the app image or in S3.
- **The daily health check** drives that demo job against the public URL: it creates the job, posts the next recorded input at each pause (`/confirm`, `/inventory`, `/ideate`, `/choose`), and waits for `ready`. It spends no model tokens and makes no outside calls.

## Images

- `deploy/containers/Containerfile.app` builds from `registry.access.redhat.com/ubi9/python-312`. Files are owned `1001:0` with `chmod -R g=u`, and the image runs as `USER 1001`. That one image runs gunicorn and every Celery queue (`default`, `research`, `modeling`); the command decides which. Python dependencies come from `backend/uv.lock`, because uv manages the backend: install them with uv, or export a `requirements.txt` from the lock at build time.
- ffmpeg comes from a pinned FFmpeg-Builds `linux64-lgpl` static archive, checked against its SHA-256 at build time. EPEL's `ffmpeg-free` lacks the codecs phone videos need.
- `deploy/containers/Containerfile.web` builds the web client with `npm ci` and Vite on `ubi9/nodejs-22`, then serves the build with Caddy on `ubi9/ubi-minimal`, as `USER 1001` on port 8080. The Caddy binary comes from the official Caddy image, pinned by tag and digest; bump both together. The baked `deploy/containers/Caddyfile.web` proxies `/api/*`, `/admin/*` and `/static/*` to `$API_UPSTREAM`, so OpenShift's web Route is one origin. On the judges' VM the same image runs as `caddy.container`, with `deploy/vm/Caddyfile` mounted over the baked one to add TLS.
- `deploy/containers/Containerfile.blender` unpacks the official Blender tarball onto UBI 9. See `blender.md`.
- `.github/workflows/images.yml` builds the three images (`e-waste-app`, `e-waste-web`, `e-waste-blender`) with Buildah and pushes them to Quay.io. A push to main tags each with the commit SHA, `:sandbox` and `:prod`; a manual run from another branch tags the SHA and `:sandbox` only, so `:prod` and the judges' VM stay as they are.
- Images are public on Quay.io and carry no secrets.

## VM (judges)

- Quadlet units in `/etc/containers/systemd/` run api, worker-default, worker-research, worker-modeling, postgres, redis and caddy, with `Restart=always` and `AutoUpdate=registry`.
- Caddy, from the `e-waste-web` image, serves the built web client and proxies `/api/*` to gunicorn on the same origin. There is no CORS and no CDN cost.
- Health checks call `GET /api/health`, which answers 200 while Django is up and writes nothing.
- A oneshot unit pulls `/app/e-waste/*` from SSM Parameter Store with the instance role into `/etc/e-waste/app.env` (mode 0600). No access keys live on the VM.

## OpenShift

- Kustomize: `deploy/openshift/base` plus two overlays, `overlays/sandbox` for the Developer Sandbox and `overlays/rosa` for the optional ROSA day. Both overlays apply the same base and add only what their cluster needs.
- The API's readiness probe uses `GET /api/health`.
- A NetworkPolicy in every namespace denies egress to `169.254.169.254/32`, so the research workers cannot reach the cloud metadata service.
- Blender runs as a Job with `activeDeadlineSeconds: 600`, `backoffLimit: 0`, `ttlSecondsAfterFinished` and CPU/memory limits.
- The Tekton pipeline uses the `git-clone` and `buildah` tasks, then `oc apply -k`.

## Secrets

Secrets live in SSM Parameter Store under `/app/e-waste/` and nowhere else: not in the repo, the images, `mcp.json` or fixtures.
