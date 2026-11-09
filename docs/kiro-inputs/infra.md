# Spec input: infra

Paste the section below into a new Kiro spec (design-first) named `infra`. The steering file `.kiro/steering/deploy.md` holds the decisions. `docs/research/15-reuse-deploy.md` has starter snippets for every file below.

---

Build the deployment for three environments:

- local Podman;
- the Red Hat Developer Sandbox (OpenShift);
- one EC2 VM for judges.

All three run the same UBI 9 images.

**Requirements (EARS).**

1. THE repo SHALL build two images with Podman and Buildah:
   - `Containerfile.app` on `ubi9/python-312`, with the pinned LGPL static ffmpeg, files owned `1001:0`, `USER 1001`;
   - `Containerfile.blender`, the official Blender 5.2 tarball on UBI 9 with its X and Mesa libraries.
2. THE images SHALL run unchanged as an arbitrary UID in group 0.
3. `compose.yaml` SHALL start postgres, redis, the API and the three Celery queues locally, with `LLM_PROVIDER=replay` by default.
4. THE OpenShift manifests SHALL use Kustomize: a base plus `sandbox` and `rosa` overlays. They SHALL include:
   - a Route with TLS;
   - a NetworkPolicy denying egress to `169.254.169.254/32`;
   - a Role that lets the modeling worker create Jobs;
   - a Blender Job template with `activeDeadlineSeconds: 600` and resource limits.
5. THE Tekton pipeline SHALL clone, build with Buildah, push to Quay.io and `oc apply -k` the sandbox overlay.
6. A GitHub Actions workflow SHALL build both images with `redhat-actions/buildah-build` and push them on every merge to main.
7. THE VM SHALL run Quadlet units with `Restart=always` and `AutoUpdate=registry`, and Caddy serving the client and proxying `/api/*`. A oneshot unit SHALL pull secrets from SSM with the instance role.
8. NO secret SHALL appear in images, the repo or manifests.
9. THE judges' VM SHALL stay up from 2026-12-04 to 2027-01-29, with a daily health check of the demo job in replay mode.

**Out of scope.** Helm. External Secrets Operator in the Sandbox. RDS and ElastiCache.
