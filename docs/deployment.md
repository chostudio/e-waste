# Deployment and model costs

This is the v2 plan. It follows decisions D1–D10 in [docs/research/README.md](research/README.md), and the rules in [.kiro/steering/deploy.md](../.kiro/steering/deploy.md) and [.kiro/steering/tech.md](../.kiro/steering/tech.md). The background is in research reports [08](research/08-openshift.md), [09](research/09-agents-llm.md) and [15](research/15-reuse-deploy.md).

## Summary

- **Develop for free on a laptop** with Podman and `compose.yaml`, in replay mode, so no model calls are paid for.
- **Build and show OpenShift in the Red Hat Developer Sandbox,** which is free: Deployments, Routes, the Blender Job and, once written, one Tekton pipeline. Record the video there.
- **Serve judges from one EC2 VM.** The rules say judges must be able to use the app free of charge until 29 January 2027. One x86-64 instance runs the app under Podman Quadlet, with Caddy in front. It comes up in two phases (revised 2026-12-01):
  - **Phase 1, the only one planned in detail, serves the recorded demo-drive job.** The job replays, so it costs no model call. The VM runs Postgres, Redis, the API, four workers and Caddy, builds its two images itself, and needs nothing from AWS but the machine and its address. It costs about **$133** on `t3.large` or **$256** on `t3.xlarge` from 1 December 2026 to 30 January 2027.
  - **Phase 2 would serve a job from a judge's own video.** Such a job fails today, because two stages, `researcher` and `ideator`, are stand-ins. Phase 2 adds a bucket, an instance role, a live model and Blender, and is worth building only when those stages exist.
- **ROSA is optional and lasts one day** (about $27), for the interview story and B-roll. Create it only after the credit check below.
- **Keep the stack small.** Postgres and Redis run as containers next to the app. In phase 2, S3 holds video, frames and models, and SSM Parameter Store holds secrets; in phase 1 the VM has no object storage and generates its own secrets.
- **Run the agents on Amazon Nova 2 Lite first, and on Claude where a stage needs more** (D6; "Before the first Claude call on Bedrock" below). The team's account can call Nova today and cannot call Claude. A full job on Claude costs about $0.45 to $0.76. Record/replay keeps development spend near zero.

## Environments

| Environment | Where | Cost | Use |
|---|---|---|---|
| Local | Podman with `compose.yaml` (Postgres, Redis, a SeaweedFS S3 gateway, the API, four Celery workers, the Vite dev server). No Blender runs under compose, so only the pre-baked demo model is available. OpenShift Local is optional, on the MacBook only and only on AC power: it needs 4 physical cores, 10.5 GB of free memory and 35 GB of disk. | Free | Daily development. `LLM_PROVIDER` defaults to `replay`. |
| Sandbox | Red Hat Developer Sandbox (OpenShift), with `deploy/openshift/overlays/sandbox` | Free. It is a 30-day trial, and pods are deleted after 12 hours of running, so they restart. One project with a fixed set of tools. Podman Desktop's docs give 14 GB RAM and 40 GB storage; Red Hat's FAQ gives no figures. | Deployments, Routes, Blender Job, a Tekton pipeline once written; recording the video. Nothing has run there yet. |
| Judges | One EC2 instance (x86-64) on AlmaLinux 9, running Podman Quadlet units from `deploy/vm/` and Caddy: `t3.xlarge` (4 vCPU, 16 GiB) while the images are built on it and its memory use is unmeasured, `t3.large` (2 vCPU, 8 GiB) if that proves enough. See [deploy/vm/README.md](../deploy/vm/README.md). Nothing has run there yet. | About $4.27 a day on `t3.xlarge`, $2.22 on `t3.large`: $256 or $133 for 1 December 2026 to 30 January 2027 | The public URL that judges use. Phase 1: the recorded demo-drive job only, in replay, with no model call. A job from a judge's own video is phase 2. |
| ROSA (optional) | ROSA with hosted control planes, two default `m7i.xlarge` workers, for one day, with `deploy/openshift/overlays/rosa` | About $1.14 an hour, so about $27 for 24 hours. About $14 of that is the ROSA fee. | Interview story (STS, EgressFirewall) and B-roll |

**How the VM's price adds up.** The window from 1 December 00:00 to 30 January 00:00 is 1,440 hours (60 days); a month is 730 hours.

| Item | `t3.large`, 40 GB | `t3.xlarge`, 60 GB |
|---|---|---|
| Compute: 1,440 h × $0.0832 or $0.1664 | $119.81 | $239.62 |
| EBS gp3: GB × $0.08 × 1,440/730 | $6.31 | $9.47 |
| Elastic IP: 1,440 h × $0.005 | $7.20 | $7.20 |
| Data out, within the free 100 GB a month | $0 | $0 |
| **Total** | **$133.32** | **$256.29** |
| A day | $2.22 | $4.27 |

Four notes on that price:

- **The window moved.** The earlier plan counted 4 December to 29 January (1,368 hours, $126.66 on `t3.large`). The VM now starts on 1 December, because the Devpost form on 3 December needs its URL, and it is taken down on 30 January.
- **The rates are those of the price read of 2026-11-30** for `us-west-2` (the hosting research of that day), which found the earlier ones unchanged. They were not read again for this revision.
- **An outside health check adds about $2.** A Route 53 HTTPS health check is $1.00 a month ($1.97 for the window, from the same read). The VM needs one: see the last item of "Record and replay" below.
- **T3 instances run in Unlimited mode by default.** Sustained CPU above the baseline costs $0.05 per vCPU-hour: at most $2.40 a day on `t3.large` and $4.80 on `t3.xlarge`. A replayed demo job uses almost no CPU. In phase 2 the CPU would go to each job's ffmpeg and Blender work, and nobody has measured that.

Arm64 instances are cheaper, but Blender ships Linux builds for x86-64 only, and the pinned ffmpeg build is x86-64. Nobody has measured whether 8 GiB is enough for the eight containers, or for a Blender run next to them. That is why the VM starts as `t3.xlarge`; after `free -m` under use it can go down to `t3.large` with a stop and a start.

**Why the Sandbox cannot host judges.** The trial ends after 30 days, but the app has to stay up for 60 days. Red Hat may change the trial length for some users, but that is not a promise. Nobody has checked whether the URL survives a new trial.

### Why judges do not get ROSA

The smallest ROSA cluster with hosted control planes costs about **$1.14 an hour**: $0.592 of ROSA fees plus $0.5465 of AWS infrastructure (two `m7i.xlarge` workers, EBS, a NAT gateway, a load balancer, public IPv4). Keeping it up for the 1,368 hours from 4 December to 29 January costs about **$1,557**. Covering only the judging period, 16 December to 29 January, still costs $1,229.58. The VM costs $133 to $256 for its whole window. OpenShift is worth it for building, learning and the video (at $0 to $27), but not as the judges' host.

### Credits: check before you spend

- **AWS promotional credits exclude AWS Marketplace charges** unless AWS authorizes them.
  - The ROSA service fee is billed through Marketplace.
  - Claude on Bedrock is billed through Marketplace too.
  - So by default, neither may be covered.
- **Read each credit's "Applicable products"** under Billing → Credits. That field lists what the credit pays for.
- **AWS Activate credits are different.** Their terms let them pay Marketplace charges for third-party models on Bedrock.
- **A free-plan account cannot use other promotional credits.** Upgrade the account to the paid plan first.
- **Test with one cheap call.** Make one Haiku call in week 1 (D6). Then check Billing → Credits for the Marketplace line within 48 hours.
- **If the credits do not cover ROSA, skip the ROSA day,** or have the team agree to pay its fee (about $14) in cash. Nothing the rules require depends on ROSA.

## Status: judges' VM, phase 1 (2026-12-03)

Phase 1 is running. `scripts/vm-push.sh` and `scripts/vm-up.sh` ran unchanged: both images built on the instance and every unit started on the first run, so no script needed a fix.

| Item | Value |
|---|---|
| URL | https://184-34-7-253.sslip.io (sslip.io name of the Elastic IP; Caddy gets its certificate on ports 80 and 443, so no domain is needed) |
| Instance | `i-0a7a91f02a8854052`, `t3.xlarge`, AlmaLinux 9.9 (`ami-0a55be06d6c77718e`), 60 GiB gp3, us-west-2, IMDSv2 required, hop limit 2, no instance role |
| Address | Elastic IP `184.34.7.253` |
| Security group | `sg-0794d835dfba56a29`: 80 and 443 open to the world, 22 from one /32 only |
| Login | `ec2-user` with the `e-waste-judges` key |
| Tags | `Project=e-waste` |
| Mode | `LLM_PROVIDER=replay`, `BLENDER_RUNNER=none`; the recorded demo job only |
| Memory after start | 1.7 GiB used of 15.5 GiB with all eight containers up, so `t3.large` is likely enough (not measured under load) |
| Cost | `t3.xlarge`, 60 GiB: about $4.27 a day, $256 for 1 December to 30 January, about $130 from 4 December to 29 January. `t3.large` is about half the compute. |

Checks from outside, 2026-12-03:

- `GET /` answered `200 text/html`.
- `GET /api/health` answered `200 {"status":"ok"}`.
- `POST /api/jobs/demo` created a job with `replay: true`. Polling it and posting the recorded inputs at each pause took it through `researching`, `awaiting_product_confirm`, `awaiting_build_choice` to `ready` in 13 s, with ten artifacts.
- The on-host hourly check also passed: `reached ready in 16 s`.

Not done: a reboot test, a phone test (iOS AR Quick Look, Android Scene Viewer), the Route 53 health check, the machine image of step 10 in `deploy/vm/README.md`, and a move to `t3.large`. Teardown on 2027-01-30 follows step 12 of that README, plus the security group and key pair.

## What runs where

Three UBI images are written for OpenShift and the VM alike. None has been built yet, on any machine. The VM's phase 1 uses the first two and builds them itself (`scripts/vm-up.sh`):

- `e-waste-app` runs the API and every Celery queue; the command picks the role. It also runs the migrations and the S3 fetch and upload steps of the Blender Job, and it carries `schemas/`, `templates/` and `fixtures/`.
- `e-waste-web` is the Vite build of the client served by Caddy, which proxies `/api/*`, `/admin/*` and `/static/*` to the API on the same origin.
- `e-waste-blender` runs the bpy worker. On the VM it belongs to phase 2.

The diagram and the table show the full design. On the VM, S3, Bedrock, SSM and the Blender worker are phase 2: phase 1 has none of them.

```mermaid
flowchart LR
    subgraph Phone["Phone browser"]
        APP["Mobile web app<br/>React · Vite · r3f · drei"]
    end

    subgraph Host["App host: OpenShift Sandbox or the judges' VM"]
        CAD["e-waste-web: Caddy + client build<br/>behind the web Route on OpenShift<br/>TLS itself on the VM"]
        WEB["Django + DRF<br/>gunicorn, WSGI"]
        CEL["Celery workers<br/>default · research · modeling · housekeeping"]
        BL["Blender bpy worker<br/>Job on OpenShift<br/>one-shot container on the VM"]
        RD[("Redis")]
        PG[("Postgres")]
    end

    subgraph AWS["AWS"]
        S3[("S3<br/>video · frames · glb · usdz")]
        BR["Amazon Bedrock<br/>Nova 2 Lite · Claude"]
        SSM["SSM Parameter Store<br/>/app/e-waste/*"]
    end

    APP -- "API calls and status polling" --> CAD
    CAD -- "/api/* · /admin/* · /static/*" --> WEB
    APP -- "presigned PUT/GET" --> S3
    WEB --> PG
    WEB --> RD
    CEL --> RD
    CEL --> PG
    CEL -- "live jobs only" --> BR
    CEL -- "ScenePlan · StepGraph · envelope" --> BL
    BL -- "both GLBs · USDZ · thumbnail · manifest.json" --> S3
    SSM -. "VM, phase 2: ewaste-secrets.service at start" .-> WEB
    SSM -. "VM, phase 2: ewaste-secrets.service at start" .-> CEL
    LAP["Laptop: oc create secret<br/>(Sandbox only)"]
    LAP -. "e-waste-env Secret" .-> WEB
    LAP -. "e-waste-env Secret" .-> CEL
```

| Workload | OpenShift (Sandbox, ROSA day) | Judges' VM | Notes |
|---|---|---|---|
| Web client (static build) | Deployment, Service and the app's public Route with edge TLS (`deploy/openshift/base/web.yaml`); the image's own Caddyfile (`deploy/containers/Caddyfile.web`) serves plain HTTP on 8080 | `caddy.container` runs the `e-waste-web` image with `deploy/vm/Caddyfile` mounted over its own, adding TLS for `SITE_HOST` | Same origin means no CORS setup and no CDN bill. The presigned S3 PUT still needs a CORS rule on the bucket. A stored model is served from S3 through presigned URLs, so the upload sets its Content-Type (`model/vnd.usdz+zip`, `model/gltf-binary`). The demo's model is served by the API (`/api/demo/model/`), which sets the same types; the VM's Caddyfile sets them once more for any `.usdz` or `.glb` path. |
| Django API | Deployment + Service + its own Route (`deploy/openshift/base/api.yaml`), with a readiness probe on `GET /api/health` | `api.container`, health-checked on `GET /api/health` every 30 seconds | WSGI only. **No Channels or daphne in v1** (D7): the client polls a job-status endpoint. Run migrations once per release, as a separate step, because migrations running in parallel might corrupt the database: `deploy/openshift/templates/migrate-job.yaml` on OpenShift, a one-off `podman run ... migrate` on the VM, which `scripts/vm-up.sh` runs at every deploy. |
| Celery workers: `default`, `research`, `modeling`, `housekeeping` | Four Deployments (`deploy/openshift/base/workers.yaml`) | `worker-default`, `worker-research`, `worker-modeling` and `worker-housekeeping` Quadlet units. All four run in phase 1: the demo job passes through the first three queues, and the fourth runs the sweep and the watchdog. | One chain per automatic segment, stopping at each human pause. The research tools (`search`, `fetch_page`, `fetch_image`) run in our code behind the SSRF guard. A NetworkPolicy blocks egress to `169.254.169.254/32` for every pod in the namespace (`deploy/openshift/base/deny-metadata.yaml`). |
| Blender worker | One Job per model from `deploy/openshift/templates/blender-job.yaml`: `activeDeadlineSeconds: 600`, `backoffLimit: 0`, `ttlSecondsAfterFinished`, CPU and memory requests and limits. A fetch step copies the job's input from S3, Blender runs with no Secret and no S3 client, and an upload step copies its output back. The `modeling` service account has a Role that can create Jobs (`deploy/openshift/base/rbac.yaml`). | Phase 1: none. `BLENDER_RUNNER=none`, and the demo job hands out the model baked into `fixtures/demo/model/`. Phase 2: one short-lived container per model, which the modeling worker starts through the Podman socket and shares a named volume with (`deploy/vm/phase2/worker-modeling.container`; never run against Podman). | Headless (`blender -b`), CPU only. Check frames use Cycles on CPU, because EEVEE needs a GPU. It runs a ScenePlan with fixed code and never runs model-written Python. |
| Redis | Deployment + Service (`deploy/openshift/base/redis.yaml`) | `redis.container` | Celery broker. No ElastiCache. |
| Postgres | A Deployment with a 2Gi PVC and the `Recreate` strategy (`deploy/openshift/base/postgres.yaml`). Sandbox pods are deleted every 12 hours, so the data directory lives on the PVC. Report 15 gives the Sandbox tier 80Gi of PVCs (tier assignment unverified). | `postgres.container` with a named volume | Jobs and artifacts must survive pod restarts and redeploys. No RDS: RDS plus ElastiCache would add about $46 over the window (2 × $0.016 × 1,440 h). On the VM in phase 1 the database holds only demo jobs, which are removed within a day, so it has no backup; a nightly `pg_dump` to S3 belongs to phase 2, and no unit for it exists. |
| Object storage | S3 | Phase 1: none. Phase 2: S3 | Reached through presigned URLs. Locally, the SeaweedFS S3 gateway in `compose.yaml` stands in. Without storage the API cannot delete a job and the sweep deletes nothing, because both clear a job's stored objects first; on the VM `ewaste-demo-prune` removes old demo jobs instead (`deploy/vm/README.md`). The demo job itself stores nothing while `fixtures/demo/media/` does not exist; once it does, the demo job needs storage too. |

## Red Hat technologies to use

These are cheap to adopt, and each one is easy to explain in an interview.

- **OpenShift:** the Developer Sandbox, plus the optional ROSA day. Manifests use Kustomize: `deploy/openshift/base` plus two overlays, `overlays/sandbox` (the `:sandbox` images) and `overlays/rosa` (the base unchanged, on `:prod`). `oc` applies a kustomization natively, so there is no Helm.
- **Podman:** local build, run and smoke tests (`compose.yaml`), and Quadlet units on the judges' VM.
  - Quadlet units are systemd services with `Restart=always`. The VM builds its own images (`localhost/e-waste-app:prod`, `localhost/e-waste-web:prod`) with `scripts/vm-up.sh`, so nothing is pulled from a registry of ours and nothing updates by itself: a deploy is a push of the checkout and that script again.
  - Following CI instead (`AutoUpdate=registry`, `podman-auto-update.timer`, and `ewaste-blender-pull.timer` for the Blender image, which no unit runs) needs images in a registry. None has been pushed, and this is not planned (`deploy/vm/README.md`, "Phase 2").
  - Podlet can turn `compose.yaml` into Quadlet files. Review its output.
  - The VM is x86-64 and builds for itself, so no image is cross-built on an Apple Silicon Mac. Building one there for the VM would need `--platform linux/amd64`.
- **Red Hat UBI images:** free, redistributable base images for our three images.
  - `deploy/containers/Containerfile.app` builds on `ubi9/python-312` and installs Python dependencies from `backend/uv.lock` with uv. Files are owned `1001:0`, and the image runs as `USER 1001`.
  - **ffmpeg** is not in the UBI repositories. The app image copies `ffmpeg` and `ffprobe` from a pinned FFmpeg-Builds `linux64-lgpl` static archive (the `FFMPEG_URL` and `FFMPEG_SHA256` build arguments) and checks its SHA-256 at build time. EPEL's `ffmpeg-free` has limited codecs. We only decode video, so the LGPL build should be enough (inference in report 15; not legal advice). Mirror the archive, because FFmpeg-Builds keeps monthly builds for two years only.
  - `deploy/containers/Containerfile.web` builds the client on `ubi9/nodejs-22` and serves it from `ubi9/ubi-minimal` with the Caddy binary copied from the official Caddy image, pinned by digest.
  - `deploy/containers/Containerfile.blender` unpacks the official Blender 5.2 x86-64 tarball onto UBI 9, with the X11 and Mesa libraries Blender loads, and checks its SHA-256.
  - Postgres and Redis run upstream Docker Hub images (`postgres:17`, `redis:7`) in `compose.yaml`, `deploy/vm/quadlet/` and `deploy/openshift/base/`, and so does SeaweedFS, which runs only locally. Report 15's reuse table proposes the sclorg `postgresql-container` image for the database on the VM and in the Sandbox; its catch is a Red Hat registry login.
  - The images carry no secrets, so they can be public on Quay.io (free for public repositories). None has been pushed there yet.
- **OpenShift Pipelines (Tekton) + Buildah:** Pipelines is preinstalled in the Sandbox. No pipeline is in the repo yet.
  - Start from the tutorial pipeline in the GitHub repository openshift/pipelines-tutorial (https://github.com/openshift/pipelines-tutorial, file `01_pipeline/04_pipeline.yaml`), which uses the `git-clone` and `buildah` tasks. It is not a folder in this repo; our manifests are in `deploy/openshift/`.
  - Replace its manifest step with `oc apply -k` on the sandbox overlay, and add a pytest task that runs in replay mode.
  - Nobody has tested Buildah in the Sandbox yet.
- **GitHub Actions + Buildah:** `.github/workflows/images.yml` builds the three images with `redhat-actions/buildah-build` and pushes them to Quay.io, on every merge to `main` that touches their sources and on a manual run from any branch. Every build is tagged with the commit SHA and `:sandbox`; only builds from `main` also get `:prod`, which the base and `rosa` overlays run. An image whose sources do not exist yet is skipped with a notice. The judges' VM does not use these images: it builds its own, so it waits neither for a merge to `main` nor for a registry account.
- **Optional: OpenShift GitOps (Argo CD),** on ROSA or OpenShift Local only. It is expected to need cluster-admin (inference in report 08), and Sandbox users hold only namespaced `edit` rights. Syncing `deploy/` takes about half a day, and it pays off only if you recreate ROSA clusters.

- **Optional: observability (OpenTelemetry, MLflow, Tempo, Grafana),** proposed in [agentic-design.md](agentic-design.md#observability-on-the-red-hat-stack). Ship the built-in `AgentRun` table and Django admin view first; add the OpenTelemetry collector and one MLflow container on the Sandbox for the video; run Tempo and Grafana only on OpenShift if time allows. None of it is on the judges' VM until its memory use is measured next to Blender. MLflow in OpenShift AI is developer preview and the Sandbox may not offer OpenShift AI, so upstream MLflow in a container is the fallback.

OpenShift AI with vLLM is dropped. At $0.45 to $0.76 a job, self-hosting a model saves nothing, and a GPU node burns credits fast.

### OpenShift gotcha: containers run as a random user ID

OpenShift runs containers as an arbitrary non-root UID in group 0. Every directory the app writes to must be owned by the root group and be group-writable. The fix in a Containerfile is `chown -R 1001:0 <dir> && chmod -R g=u <dir>`, then `USER 1001`. All three Containerfiles do this.

Blender needs two more settings, because upstream Blender images usually assume root:

- **`BLENDER_USER_RESOURCES`** moves Blender's user config out of `$HOME/.config/blender/5.2/`.
- **`TMPDIR`** sets where Blender writes temporary files. Blender ignores it unless the directory already exists (report 06, [30]).

`Containerfile.blender` points them at `/work/blender-user` and `/work/tmp` and creates both. The Job template mounts an `emptyDir` at `/work`, and the mount hides the directories the image created there. We assume Blender settles both paths during its own startup, before it runs `worker.py`, so the worker script could not recreate them in time (inference; not tested). So the image's entrypoint, `deploy/containers/blender-entrypoint.sh`, runs `mkdir -p "$TMPDIR" "$BLENDER_USER_RESOURCES"` and then hands over to `blender`, and the Job template relies on it. Mounting `emptyDir` volumes at `/work/tmp` and `/work/blender-user` themselves would also work, because a mount point always exists; report 06 suggests pointing both at a group-writable `emptyDir`.

## AWS account conventions

These follow the shared deploy account's rules.

- **IAM.** App roles go under the `/app/` path, with the `app-workload-boundary` permissions boundary attached. Each environment gets AWS access its own way:
  - **Judges' VM:** none in phase 1, which calls no AWS service. In phase 2, an EC2 instance role. There are no access keys on the VM in either phase.
  - **ROSA day:** STS pod identity. Annotate the service account with `eks.amazonaws.com/role-arn`, and pods get temporary credentials. The `rosa` overlay leaves that annotation for the day itself, once the IAM role exists.
  - **Sandbox:** a shared cluster that Red Hat runs. Its pods get their settings from an `e-waste-env` Secret that a team member creates from a laptop (see below). How Sandbox pods get AWS credentials is still open. If they need keys, scope them to this app's bucket and models, and keep them out of the repo.
- **Secrets and config.** They are never in the repo, the images, `.kiro/settings/mcp.json` or the fixtures. The plan of record keeps them in SSM Parameter Store under `/app/e-waste/`; `deploy/vm/README.md` lists every parameter.
  - **On the VM in phase 1,** there is no SSM. `scripts/vm-up.sh` generates the two secrets the demo needs (the Django key and the database password) on the instance and writes them to `/etc/e-waste/app.env` with mode 0600, without printing them. That takes the instance role off the path to a public URL.
  - **On the VM,** `ewaste-secrets.service` is a plain systemd oneshot unit, not a Quadlet file. It lives in `deploy/vm/systemd/`, apart from the Quadlet files, and is installed to `/etc/systemd/system/` (`deploy/vm/README.md` gives the reason, which the research does not cover). It runs `/usr/local/libexec/ewaste-secrets` (source: `deploy/vm/ewaste-secrets`). In phase 1 that is `ewaste-secrets check`: the file must exist, be private and name what the units need. In phase 2 it is `ewaste-secrets ssm`, which first reads `/app/e-waste/*` with `get-parameters-by-path` using the instance role and writes the file. Every unit that reads the file requires the oneshot unit, so it runs first.
  - **In the Sandbox,** users hold namespaced `edit` rights (report 15; the tier assignment is unverified), so they cannot install External Secrets Operator (inference). Create the `e-waste-env` Secret from a laptop instead. No script for it exists yet. The command is `oc create secret generic e-waste-env --from-env-file=<file outside the repo>`, and that file holds the run-time names in `.env.example`, with real values.
  - **On ROSA,** External Secrets Operator can be installed from OperatorHub.
  - The iFixit API key is one of these secrets. It must be in place before anonymous access ends on 1 January 2027. There are test outages on 1, 8 and 15–16 December.
- **Least privilege:**
  - **Celery workers that call Claude:**
    - `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream` on the inference profiles the backend calls (`global.anthropic.claude-*-5-5`) and on the foundation models behind them. That is what `AnthropicBedrock` uses on the `bedrock-runtime` endpoint. Nobody has checked which ARN forms a policy needs for a global profile (unverified).
    - `bedrock-mantle:CreateInference` is not needed: the backend does not call the Mantle endpoint (see the options table below).
    - Read and write on the e-waste S3 bucket. Nothing more.
  - **The first call to each Claude model** needs `aws-marketplace:Subscribe`. An admin makes that call once. App roles do not need Marketplace permissions after the model is enabled. The account also needs a valid payment method for Marketplace purchases.
  - **The Blender container** gets no credentials at all. The step that uploads its files (the Job's upload step on OpenShift, the modeling worker on the VM) needs write access only to the job prefixes of the bucket: the stage stores a model under `jobs/<job id>/model/` (`backend/agents/bpy_worker/`), and deleting a job removes it, so the role needs Get, Put and Delete there.
  - **The VM's instance role** (phase 2) also gets `ssm:GetParametersByPath` on `arn:aws:ssm:*:*:parameter/app/e-waste/*`, `kms:Decrypt` on the parameter key, and `sns:Publish` on the hourly check's alert topic. This comes from `deploy/vm/README.md`; the research does not cover it, and nobody has checked the action names or the resource ARN form (unverified). Test it with the real instance role in week 1.
- **Instance metadata on the VM.** Phase 1 attaches no role, so there are no credentials to reach or to protect; the instance is launched with IMDSv2 required and a hop limit of 2, ready for phase 2, where the question below opens. With the IMDS hop limit at 1, containers on a bridged network cannot reach the instance role. That protects it from the research worker, which fetches arbitrary pages. But it also leaves the containers that call Bedrock and S3 without credentials. There are two options, and neither is tested yet:
  - **Raise the hop limit to 2, and block `169.254.169.254` for the research worker only.** Today every unit in `deploy/vm/quadlet/` shares `ewaste.network`, so a rule on that network would also cut off the API and the other workers, which need Bedrock and S3. This option needs a separate Quadlet network for `worker-research` (for example `research.network`), or an nftables rule matched on that container's address. And if the Researcher's own model calls run on that worker too, blocking the metadata service takes away its Bedrock credentials as well. It would then need scoped keys anyway, or the fetch tools would need a container of their own.
  - **Pass scoped keys to the containers that need them.**

Before any paid step, run the credit check in [Credits: check before you spend](#credits-check-before-you-spend). Check EC2, EBS and the Elastic IP (the judges' VM), Bedrock and S3 one by one. Do not assume one credit balance covers every service or every Marketplace offer.

### Running Blender in the cloud

The cloud has no MCP server for Blender (D3). The MCP for Blender add-on has three problems:

- It refuses to serve commands under `blender -b`.
- Its socket has no authentication.
- Its telemetry may be used to train AI models.

So the add-on stays on laptops, inside Kiro only. In `.kiro/settings/mcp.json` it is committed with `"disabled": true`, and the `blender-dev` custom agent in `.kiro/agents/` brings it for local work.

In the cloud, the Modeler agent writes a typed ScenePlan (JSON), not Python. The modeling worker starts one short-lived Blender run per model: a Job on OpenShift, or a one-shot container on the VM (phase 2; phase 1 runs no Blender). That run does the following:

1. Runs the image's entrypoint, which creates the two directories above and starts `blender -b --factory-startup --python-exit-code 1 --python worker.py -- <in_dir> <out_dir>` with the fixed worker script.
2. Reads `scene_plan.json`, `step_graph.json`, `verified_product.json` and, when the category template names a dimension table, `dimensions.json` from `<in_dir>`, plus any cached tool assets from the image.
3. Writes a static GLB with one named node per part, an exploded GLB, an exploded USDZ, a thumbnail and `manifest.json` to `<out_dir>`.
4. Exits.

On OpenShift, the Job's fetch step fills `<in_dir>` from S3 and its upload step copies `<out_dir>` to the bucket. On the VM, the modeling worker writes `<in_dir>` to a named volume it shares with the Blender container and uploads `<out_dir>` itself. The viewer builds the step animations, the ghosting and the exploded view at runtime. On OpenShift, the Job's `activeDeadlineSeconds` caps its runtime and its limits cap CPU and memory. The NetworkPolicy keeps it away from the metadata service, and the pod mounts no service-account token.

Before relying on this for the demo, verify the exact Blender image in the Sandbox. Also check two things nobody has measured: how long the roughly 1 GB image takes to pull, and how long Blender takes to start.

## Agents: paying as little as possible for models

### What won't work

**Kiro credits.** They pay for building the app with Kiro (the IDE and agent). They are not an inference API the deployed app can call, so the pipeline's own agents need a separate model provider. What Kiroween judges look at is how Kiro was used: the `/.kiro` directory must be committed at the repo root, not listed in `.gitignore`.

### Options, best first

| Option | Cost to you | Quality for this pipeline | Notes |
|---|---|---|---|
| **Claude on Amazon Bedrock** | AWS credits *if* they cover Marketplace charges; otherwise cash | Best: vision, tool use, long multi-step agent runs | **Endpoint and client.** Use the Anthropic Python SDK's `AnthropicBedrock` client on the `bedrock-runtime` endpoint (Bedrock's `InvokeModel` API), with a global inference profile as the model id, for example `global.anthropic.claude-opus-5-5`. It has the same `messages.create` interface as the first-party client, and AWS recommends this endpoint. Anthropic recommends the Messages API endpoint (Mantle, `AnthropicBedrockMantle`) for new projects, but it cannot serve this pipeline: AWS's model cards (read 2026-11-22) list Mantle for Haiku 5.5 and Sonnet 5.5 only in `us-gov-west-1`, and for Opus 5.5 in `us-east-1`, `ap-southeast-4` and `us-gov-west-1`. On `bedrock-runtime` the three 5.5 models have no in-Region id in `us-west-2`, so the id is a `global.` profile or a `us.` one, which costs 10% more. The backend was changed from Mantle to this on 2026-11-22 (`backend/agents/llm/providers.py`); no call has been made on either endpoint.<br/>**Billing.** AWS bills Claude on Bedrock through AWS Marketplace, so run the credit check above.<br/>**Access.** The 5.5 models are not on Anthropic's list of models open to every Bedrock customer. "Before the first Claude call on Bedrock" below says what the account needs.<br/>**Credentials.** The client takes them from what you pass in, then `AWS_BEARER_TOKEN_BEDROCK`, then the standard AWS credential chain. |
| **Anthropic's own API** | Cash, at the same prices as Bedrock's global endpoint | Same models | No training on API data by default. Anthropic's startup program is closed to new applications. |
| **Claude Platform on AWS** | Billed by AWS through Marketplace, so it has the same credit question | Same models, with the full Claude API feature set | Anthropic runs it and AWS bills for it. |
| **Amazon Nova 2 Lite on Bedrock** | $0.30 input and $2.50 output per MTok (global). It is not sold through Marketplace, so ordinary credits are more likely to cover it. | Three text stages passed their rules on 2026-11-28, with factual slips in the wording; not tested on images | The fallback in D6, and the team's first choice since 2026-11-22 (below) |

**Dropped:**

- **Free API tiers on judging day.** Rate limits can break a live demo. On the Gemini free tier, human reviewers may read your inputs and outputs.
- **Self-hosted open models** (OpenShift AI with vLLM). At $0.45 to $0.76 a job, they save nothing.

### Before the first Claude call on Bedrock

Checked in the AWS console on 2026-11-22, signed in to the team's account as an IAM user, Region `us-west-2`. No Claude model has been called yet. Each of these three stops a call on its own:

1. **Anthropic's use case form.** The Bedrock console says: "Anthropic requires first-time customers to submit use case details before invoking a model, once per account or once at the organization's management account. The information you submit will be shared with Anthropic." The form asks for a company name, its website, an industry, who the users are, and a description of at most 500 characters. It had not been sent for the account. It is under Model catalog → "Submit use case details". The answers describe the account owner's company, so the owner sends it or agrees to its text.
2. **The token quota.** Service Quotas → Amazon Bedrock has two quotas for each model: "Cross-region model inference tokens per minute" and "Global cross-region model inference tokens per minute". For Haiku 5.5, Sonnet 5.5 and Opus 5.5 the account's applied value was 0 for both, against AWS defaults of 10,000,000, 6,000,000 and 30,000,000. Every Claude model from Opus 4.7 on showed 0. Haiku 4.5 (5,000,000), Sonnet 4.6 (6,000,000) and Opus 4.6 (3,000,000) had their quota. The quotas are adjustable at account level ("Request increase at account level" on that page). How long AWS takes to answer is not known.
3. **Permissions.** The caller needs `bedrock:InvokeModel` (see "Least privilege" above), and the first call to each model needs `aws-marketplace:Subscribe`. The IAM user could not read its own policies, so only a call shows whether it may invoke a model.

**Credentials on a laptop without an access key.** The Bedrock console's "API keys" page makes a short-term key. It lasts as long as the console session, 12 hours at most, and carries the signed-in user's permissions. The SDK reads it from `AWS_BEARER_TOKEN_BEDROCK`. It works for Bedrock only: S3 still needs AWS credentials.

**What the team does meanwhile (decided 2026-11-22).** The pipeline runs on Amazon Nova 2 Lite first: `LLM_PROVIDER=nova` (`backend/agents/llm/nova.py`). Chris's reasons: it works on the account today, it is Amazon's own model in an Amazon hackathon, and it is cheap ($0.30 per million input tokens and $2.50 per million output tokens on the global profile, with reasoning billed as output). A test in the Bedrock playground got an answer from it that day. Three things to know about it:

- It has no Bedrock structured outputs, so the answer's schema goes as the input schema of one forced tool. AWS advises tool schemas no deeper than two levels; ours are deeper.
- Its reasoning stops at "medium" here. "high" must be sent without a token ceiling, which this project does not do.
- AWS's model card says "EOL no sooner than: Dec 02, 2026". The app must run until 2027-01-29, so watch for a retirement notice.

**The first run (2026-11-28).** The backend's model layer sent the demo requests of `teardown`, `manual` and `modeler` to Nova 2 Lite, one stage at a time, and all three answers passed the stage's rules and the JSON Schema: `teardown` after its repair retry, `modeler` after a fix to the provider. The whole run was 7 calls, 44,970 input and 81,079 output tokens, $0.22. `docs/research/nova-run-2026-11-28/` has the recorded answers and the full account. What it means for the choice of model:

- Reasoning and a forced tool choice work together.
- Nova sent one nested object as a string in every Modeler answer; the provider now reads it (`nova.unwrapped`). The deeper schemas otherwise came back well formed.
- About nine tenths of the output tokens were reasoning, so a call costs $0.02 to $0.08, and the Manual and the Modeler ended within 1,500 tokens of their ceilings. A call that reaches its ceiling has no answer and is still paid for.
- The rules passed answers with wrong facts in them: the manual's steps say to unscrew "clockwise". The stage rules check an answer's structure, not its mechanics.
- Not tested: the Detector on a video's frames, stages that build on each other's answers, and a second run of the same request.

A stage that needs more than Nova gives goes to Claude. On this account that means the use case form first, and then either the 5.5 quota or the stand-ins `BEDROCK_MODEL_IDS` names (Sonnet 4.6 and Opus 4.6 have quota; `backend/README.md`). Anthropic's own API (`LLM_PROVIDER=anthropic`, cash, the same models and prices) stays the last resort.

### What Bedrock does not have

- **No server-side web tools and no image URLs.** Bedrock has no server-side web search or web fetch, no Files API, no Message Batches API and no image URLs. So the Researcher's `search`, `fetch_page` and `fetch_image` tools run in our code. Images go to the model as base64, at most 5 MB each and 20 image blocks per request.
- **Structured outputs and strict tools do work on Bedrock.** Call `client.messages.parse()` with the stage's Pydantic model, and allow one repair retry. Leave `tool_choice` on auto: Opus 5.5 rejects a forced tool choice.
- **Data retention.** Set Bedrock's data-retention mode to zero retention (`none`).
  - In that mode, no request or response data is written to durable storage by AWS or shared with the model provider.
  - In the default mode, AWS may keep data for safety and abuse prevention.
  - Nobody has checked whether Sonnet and Opus 5.5 on Bedrock allow `none`.

### How much a job costs

A full run (detect → verify → teardown → about 3 ideation turns → manual → modeling) is roughly **150k to 250k tokens**, mostly input. Most of that should come from the Researcher's search results, the Detector's image frames and the Ideator chat. Under D3 the Modeler emits one typed ScenePlan and has no tool loop. The 150k–250k figure predates D3, when a Modeler tool loop was counted as the main cost, so the real number may be lower. Nobody has measured it, so log `usage` (including thinking tokens) for every stage.

**Prices, in USD per million tokens.** Bedrock's global endpoint costs the same as Anthropic's own API. Regional endpoints cost 10% more.

| Model | Input | Output | 5-min cache write | Cache read |
|---|---|---|---|---|
| Opus 5.5 | $4 | $20 | $5 | $0.20 |
| Sonnet 5.5 | $2 | $10 | $2.50 | $0.10 |
| Haiku 5.5 (prompts up to 100k tokens) | $0.10 | $0.50 | $0.125 | $0.01 |

Haiku prompts over 100k tokens cost five times as much, so keep triage requests small.

Which model each stage uses (from `docs/architecture.md`):

- **Haiku 5.5:** only small triage calls.
- **Sonnet 5.5:** Detector, Researcher and Teardown.
- **Opus 5.5:** Ideator and Manual.

The first row of the cost table below uses report 09's assumed mix: 6% of tokens on Haiku, 80% on Sonnet and 14% on Opus. Report 09 assumed those shares for the model assignment in an older version of this page, in which Haiku handled frame triage and detection, so they are not derived from the stage list above. With the Detector now on Sonnet and the Manual on Opus, the Haiku share is probably lower and the Opus share is unknown. The range should stay close, since all-Sonnet costs $0.41 to $0.70, but re-derive the shares from the logged `usage` once the stages run. The table also assumes 90% input and 10% output. "Cached" means 70% of input is a cache read, 10% a cache write and 20% uncached.

| Model mix | 150k tokens | 150k, cached | 250k tokens | 250k, cached |
|---|---|---|---|---|
| Report 09 mix (6% H, 80% S, 14% O) | $0.45 | $0.27 | $0.76 | $0.45 |
| All Sonnet | $0.42 | $0.25 | $0.70 | $0.41 |
| All Opus | $0.84 | $0.49 | $1.40 | $0.82 |

- **A full 250k-token job costs about $0.45 with caching and $0.76 without,** on report 09's mix.
- **100 development runs without replay cost $45 (cached) to $76 (uncached).** Add 10% on a regional endpoint. If everything ran on Opus, they would cost $140.
- **The global inference profile should bill at the global price.** The backend calls `bedrock-runtime` with `global.` model ids; a `us.` profile adds 10%. Check on the bill that the first test call was charged at the global rate.
- **Thinking tokens bill as output.** At 25% output, report 09's mix costs $1.08 a job.
- **Changing `effort` in the middle of a conversation clears the prompt cache.** The Ideator keeps one model and one effort level for the whole chat. Three Opus ideation turns cost about $0.11.
- **Images cost tokens every time they are sent.** Twelve 1920x1080 frames add 32,292 tokens. Downscale overview frames before sending: a 1456x819 frame costs 1,560 tokens instead of 2,691, and `.kiro/steering/tech.md` sets 1280 px on the long edge. Label crops stay at full resolution, because small text needs the pixels.
- **Prompt caching works on Bedrock.** Mark the system prompt and tool definitions for caching: they are the same on every call.

### Record and replay (the biggest saving)

- **Every agent call goes through one function,** `llm.run(stage, inputs, output_model, *, replay=False)`, in `backend/agents/llm/` (`.kiro/steering/structure.md`). `LLM_PROVIDER` picks the provider: `nova`, `bedrock`, `anthropic` or `replay`. Each stage's `run.py` passes `replay=job.replay`. Its spec input is `docs/kiro-inputs/llm-replay.md`.
- **In replay mode, each stage's output comes from a stored fixture** instead of a model call. Every tool and lookup (`search`, `fetch_page`, `fetch_image`, `reverse_image`, the FCC and UPC lookups, the iFixit client) returns its record from `fixtures/tools/<tool>/` too, so replay makes no network call. Development, tests, CI and frontend work all run in replay mode, so they cost nothing.
  - `compose.yaml` defaults to `replay`.
- **The judges' VM serves the demo job in replay, and nothing live in phase 1.**
  - Its Quadlet units set `LLM_PROVIDER=replay`. A judge who films their own device gets no run yet: on 2026-12-01 the `researcher` and `ideator` stages are stand-ins that fail any job but the demo (`STAGE_STANDINS`; `backend/README.md`, "Not built yet"; `safety` left that list the same day), and the phase-1 VM has no storage for the video. Replay could not serve a judge's own device either, because a request with no recorded fixture raises an error.
  - Phase 2 sets `LLM_PROVIDER=nova`. The account cannot call Claude today (the use case form and the quota, above), so `bedrock` is not a value the VM can run with.
  - The recorded demo-drive job is always available. `POST /api/jobs/demo` creates a job from the recorded demo video and sets its `replay` flag on the server; that job reads its fixtures and tool records whatever `LLM_PROVIDER` says, so it spends no model tokens and makes no outside calls. No other request sets the flag.
  - The endpoint is public, with no admin login. It takes no upload and no free input, and the pause endpoints of a demo job accept only the recorded inputs in `fixtures/demo/inputs.json`, so the flag can only ever replay the recorded video. The fixtures ship in the app image, which copies `fixtures/`.
- **Fixtures are keyed by the SHA-256 of the canonical request.** That is provider-independent JSON with sorted keys. Its fields follow report 09 §6, plus the stage, and three additions of ours that replace outside content by its identity: the crop box of a label crop, the iFixit guide id and revision, and the tool call behind a result.
  - the stage and the prompt version;
  - the logical model name (not the provider's model ID, which differs between Bedrock and the first-party API), the effort and thinking settings, and `max_tokens`;
  - the system prompt;
  - the tool definitions and the output schema;
  - the messages, with outside content replaced by its identity:
    - a frame or label crop taken from the user's video: the SHA-256 of (video hash, ffmpeg settings, frame index), as in report 09, plus the crop box for a crop (our addition). JPEG bytes can change between ffmpeg versions (inference in report 09).
    - iFixit guide content: its `(guideid, revisionid)` (our addition), so a new guide revision changes the key and changed guide text alone does not;
    - the result of a tool call or code lookup, fetched images included: the SHA-256 of (tool name, canonical arguments) (our addition);
    - any other image, such as a label photo the user sends: the SHA-256 of its bytes.

  Timestamps, region, provider and auth are left out. A missing fixture raises an error that names the stage and the key. This list matches requirement 4 of `docs/kiro-inputs/llm-replay.md`.
- **Record a new fixture only when a prompt or schema changes.** That run is `manage.py record_stage <job id> <stage>` with a live provider and `LLM_RECORD=1`; it makes a real model call and writes the fixture plus a tool record for every tool call and lookup. The `replay-on-prompt-change` hook reruns a stage's replay tests when its `prompt.md` changes, and the missing-fixture error names the hash to re-record.
- **Fixtures contain no iFixit text.** iFixit's terms forbid storing its content or building datasets from it, and raw responses may be cached for at most 24 hours. The live request may carry guide text to the model, but the recorder refuses to write a fixture or tool record whose stored content contains text from an iFixit response that the request carried. The iFixit tool record holds references only: ids, authors, license, links, step and line ids, the `tools[]` names, and which lines carry a caution. Build the demo hard drive's fixtures from our own teardown photos and wording.
- **Test the provider adapters with VCR.py and pytest-recording.** Turn on body matching, because VCR ignores the request body by default. Filter out the `authorization`, `x-amz-date` and `x-amz-security-token` headers.
- **Record the full demo run in advance.** That is the hard drive run (every stage, two ideation rounds, every tool record and the recorded pause inputs) and the two backup devices, plus the pre-baked static GLB, exploded GLB and USDZ. The video uses these fixtures, so it does not depend on Bedrock or the network. If Bedrock fails while judges are testing, the demo-drive job keeps working, because it never calls Bedrock; jobs on a judge's own device fail until Bedrock is back. A replayed stream arrives all at once, so add short fake delays for the demo.
- **The VM's own check drives the demo job every hour.** `ewaste-daily-check.timer` (hourly since 2026-12-01; the name stayed) runs `deploy/vm/ewaste-daily-check` against the public URL: it starts the job with `POST /api/jobs/demo`, posts the next recorded input at each pause, and waits for `ready`. Any other end, or a job that stops moving for 10 minutes, fails the unit. The job replays, so the check spends no model tokens, and it uses one of the 20 demo jobs an hour that one address may start. See [deploy/vm/README.md](../deploy/vm/README.md).
  - **It cannot notice a dead VM.** The check runs on the VM it checks, so a VM that is down sends nothing. An outside check has to cover that: a Route 53 health check on `https://<host>/api/health` with an alarm that mails the owner, set up in the console.
  - **In phase 1 a failed check mails nobody.** The failure is in the journal and in `systemctl --failed`. Publishing it to an SNS topic needs the instance role and the `aws` command, which are phase 2.
