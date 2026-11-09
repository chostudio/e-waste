# Spec input: infra

Paste the section below into a new Kiro spec (design-first) named `infra`. The steering file `.kiro/steering/deploy.md` holds the decisions. `docs/research/15-reuse-deploy.md` has starter snippets for every file below.

---

Build the deployment for three environments:

- local Podman;
- the Red Hat Developer Sandbox (OpenShift);
- one EC2 VM for judges.

All three run the same UBI 9 images.

**Requirements (EARS).**

1. THE repo SHALL build three images with Podman and Buildah:
   - `Containerfile.app` (`e-waste-app`) on `ubi9/python-312`, with the pinned LGPL static ffmpeg, files owned `1001:0`, `USER 1001`, and Python dependencies installed from `backend/uv.lock` (with uv, or through a `requirements.txt` exported from the lock at build time);
   - `Containerfile.web` (`e-waste-web`): the Vite build of `web/` (`npm ci` from `web/package-lock.json`) on `ubi9/nodejs-22`, served by Caddy on `ubi9/ubi-minimal` as `USER 1001` on port 8080. The Caddy binary comes from the official Caddy image, pinned by tag and digest. The baked `Caddyfile.web` serves the client and proxies `/api/*`, `/admin/*` and `/static/*` to `$API_UPSTREAM`, so the app is one origin with no CORS;
   - `Containerfile.blender` (`e-waste-blender`), the official Blender 5.2 tarball on UBI 9 with its X and Mesa libraries.
2. THE images SHALL run unchanged as an arbitrary UID in group 0.
3. `compose.yaml` SHALL start postgres, redis, the API and the three Celery queues locally, with `LLM_PROVIDER=replay` by default.
4. THE OpenShift manifests SHALL use Kustomize: a base plus a `sandbox` overlay for the Developer Sandbox and a `rosa` overlay for the optional ROSA day. They SHALL include:
   - a Route with TLS;
   - a readiness probe on `GET /api/health` for the API;
   - a NetworkPolicy denying egress to `169.254.169.254/32`;
   - a Role that lets the modeling worker create Jobs;
   - a Blender Job template with `activeDeadlineSeconds: 600` and resource limits.
5. THE Tekton pipeline SHALL clone, build the three images with Buildah, push them to Quay.io and `oc apply -k` the sandbox overlay.
6. A GitHub Actions workflow (`.github/workflows/images.yml`) SHALL build the three images with `redhat-actions/buildah-build` and push them to Quay.io:
   - on every push to main that touches their sources, tagged with the commit SHA, `sandbox` and `prod`;
   - on a manual run (`workflow_dispatch`) from another branch, tagged with the commit SHA and `sandbox` only, so `prod` and the judges' VM stay as they are.

   An image whose sources do not exist yet is skipped with a notice instead of failing the run.
7. THE VM SHALL run Quadlet units with `Restart=always` and `AutoUpdate=registry`, and Caddy from the `e-waste-web` image, with `deploy/vm/Caddyfile` mounted over the baked one to add TLS, serving the client and proxying `/api/*`. A oneshot unit SHALL pull secrets from SSM with the instance role.
8. NO secret SHALL appear in images, the repo or manifests.
9. THE judges' VM SHALL stay up from 2026-12-04 to 2027-01-29. Its app units SHALL set `LLM_PROVIDER` to the live provider chosen under D6 (`bedrock` unless the week-1 credit check says otherwise), so a judge's own device runs live.
10. A daily check on the VM SHALL drive the recorded demo-drive job against the public URL:
    - start it with `POST /api/jobs/demo`;
    - at each pause, post the next entry of the job's `recorded_inputs` to its endpoint (`/confirm`, `/inventory`, `/ideate` for each recorded round, `/choose`);
    - wait for `ready`, and alert on any other end or when the job stops moving for 10 minutes.

    That job replays its fixtures and tool records (the `orchestrator` spec input, requirement 11), so the check spends no model tokens and makes no outside calls.

**Out of scope.** Helm. External Secrets Operator in the Sandbox. RDS and ElastiCache.
