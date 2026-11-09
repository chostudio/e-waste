# Reuse for deployment: templates, the judges' VM and CI

## TL;DR

- **Judges' host: one x86_64 `t3.large` (2 vCPU, 8 GiB) on AlmaLinux 9 with Podman Quadlet and Caddy, about $127 for 4 December to 29 January**, not the $290 from round 1 [1][2][3]. Arm64 is out: Blender ships Linux builds for x86-64 only [4][5].
- **Images:** `ubi9/python-312` with the sclorg pattern (`chown 1001:0`, `USER 1001`); one image runs gunicorn and both Celery queues [6][7][8].
- **ffmpeg:** copy a pinned static LGPL build from FFmpeg-Builds; EPEL's `ffmpeg-free` has limited codecs [9][10][11].
- **VM runtime:** Quadlet units are systemd services with restart and `podman auto-update`; Podlet generates them from `compose.yaml` [12][13][14][15].
- **OpenShift:** Kustomize overlays plus the Tekton pipeline from `openshift/pipelines-tutorial` [16][17].
- **Client:** serve the Vite build from the API's Caddy (same origin, $0); CloudFront's $0 plan is the fallback [18][19].
- **Secrets:** a systemd oneshot pulls `/app/e-waste/*` from SSM with the instance role; External Secrets Operator only on ROSA [20][21][22].

## Findings

### 1. UBI 9 Python images and Containerfiles

- The sclorg README for `ubi9/python-312` gives the Dockerfile: copy as root, `chown -R 1001:0`, then `USER 1001` [6]. OpenShift's rule is the same: writable paths owned by group 0 and group-writable [23]. A 3.14 builder exists as `python:3.14-ubi9` [24]; a UBI 9 Python 3.13 image does not (catalog lookup, unverified).
- With Django and gunicorn in `requirements.txt`, the image starts gunicorn by itself [7]. Set `DISABLE_MIGRATE` and migrate once: parallel migrations "might corrupt your database" [25].
- `sclorg/django-ex` is CC0 [26] but stops at Django 4.2; 5.2 is "TBD" [27]. Reference only.
- cookiecutter-django runs `celeryworker` from the Django service with another command [8]; do the same with `celery -A config worker -Q research` and `-Q modeling` (inference).
- **Blender stays separate.** Each `bpy` wheel supports one Python (5.2.3: 3.13) [4], which UBI 9 lacks, so use the official tarball with its bundled Python (inference).

### 2. ffmpeg for a UBI image

| Source | Facts | Verdict |
|---|---|---|
| EPEL 9 `ffmpeg-free` | 7.1.5-3.el9 [28], GPL-3.0-or-later [29], "limited in the number of codecs" [9]. H.264 goes through `libopenh264`, with "a dummy implementation and a real one" [30]; decoders come from a legally reviewed allowlist [31] with no `hevc` entry (inference). EPEL on UBI has failed on CodeReady Builder dependencies [32]. | Avoid |
| RPM Fusion | Needs EPEL first [33], so the same gap (inference). | Avoid |
| FFmpeg-Builds | Static, RHEL 8 / glibc 2.28 and newer [10]; `lgpl` drops only GPL-only libraries such as x264 [11]; monthly builds kept two years [34]. | **Adopt**, checksum-pinned |

FFmpeg is LGPL, but "If those parts get used the GPL applies to all of FFmpeg" [35]; we only decode, so `lgpl` suffices (inference). FFmpeg cannot say whether it uses patented algorithms [36]. Ship the binary unmodified with its license file and call it as a subprocess (inference; not legal advice).

### 3. The judges' VM: size and price

| Option | Spec | Rate | 1,368 h |
|---|---|---|---|
| `t3.large` | 2 vCPU, 8 GiB, x86 | $0.0832/h [1] | $113.82 |
| `m7i.large` | 2 vCPU, 8 GiB, x86 | $0.1008/h [37] | $137.89 |
| `t3.xlarge` | 4 vCPU, 16 GiB, x86 | $0.1664/h [38] | $227.64 |
| `t4g.large` | 2 vCPU, 8 GiB, arm64 | $0.0672/h [39] | $91.93, no Blender |

Rates are each page's cheapest region; confirm `us-west-2` (unverified).

**Re-derived total (t3.large).** 4 December 00:00 to 29 January 24:00 is 57 days = 1,368 h (56 days if the end date is excluded).

- Compute: 1,368 × $0.0832 = $113.82.
- EBS: 40 GB × $0.08 [2] × (1,368 / 730) months = $6.00.
- Elastic IP: 1,368 × $0.005 [3] = $6.84.
- Data out: $0 within the free 100 GB a month [40].
- **Total: $126.66** (m7i.large $150.73; t3.xlarge $240.48).

T3 runs Unlimited by default [41] with a 30% baseline [42]; surplus is $0.05 per vCPU-hour [43]. A 50% average adds 0.20 × 2 × $0.05 × 1,368 = $27.36; flat out, $95.76; replayed demo runs keep it near zero (inference). Lightsail's 8 GB bundle is $44 a month with IPv4 [44], about $88, but IAM-role support is unverified. AlmaLinux AMIs are free [45].

**Skip RDS and ElastiCache:** $0.016/h each [46][47], so 2 × 1,368 × $0.016 = $43.78 extra. Run both as containers with a nightly `pg_dump` to S3 (inference).

### 4. One VM with Podman: Quadlet over compose

- Quadlet files become systemd services at boot [12]; `[Service]` and `[Install]` pass through, so `Restart=always` works [13]. Logs go to journald (inference); `EnvironmentFile=` feeds settings [48].
- `AutoUpdate=registry` needs a fully qualified image [49]; `podman-auto-update.timer` pulls daily [14]. CI pushes `:prod` and the VM follows.
- Podlet turns a compose file into Quadlet files [15]. podman-compose is one Python script [50]: keep it for Mac development.
- `podman kube play` runs Deployment and Job YAML [51], but not Routes or NetworkPolicies; plain units are clearer (inference).
- **TLS:** Caddy issues certificates once DNS points at the VM and ports 80/443 are open [52]; without a domain, `<ip>.sslip.io` works over HTTP-01 [53].

### 5. Static client hosting

| Option | Cost | API CORS |
|---|---|---|
| API's Caddy | $0 | none; `handle` blocks split `/api/*` from files [18] |
| S3 + CloudFront | $0 plan [19]: 1M requests, 100 GB [54] | needed |
| GitHub Pages | $0, 100 GB soft limit [55] | needed |
| Cloudflare Pages | $0, 25 MiB per asset [56] | needed |

Cross-origin clients need `django-cors-headers` [57]; the presigned S3 PUT needs a bucket CORS rule in every option [58].

### 6. OpenShift manifests and the Sandbox

- **Kustomize, not Helm:** `oc` applies kustomizations natively [16]; the Sandbox has Helm charts [59], but we template nothing.
- **Route:** an Ingress with `tls: [{}]` becomes an edge Route on the default certificate [60].
- **Blender Job:** `activeDeadlineSeconds` caps the Job [61]; `ttlSecondsAfterFinished` removes it [62].
- **Metadata:** pods allow all egress until an Egress policy selects them [63]; see the deny rule below.
- **Sandbox limits** (upstream `base1ns` tier; assignment unverified): long-running pods share 3 CPU of requests [64] and 30Gi [65]; containers without requests get 10m/64Mi [66], so set them; 80Gi of PVCs [67]; idling at 12 hours [68]. Users hold namespaced `edit` [69], so no operators or EgressFirewall (inference).

### 7. CI/CD

- **Tekton:** Pipelines is preinstalled in the Sandbox [70]; the tutorial pipeline pulls `git-clone` and `buildah` via `resolver: cluster` [17]. Add a replay-mode pytest task.
- **GitHub Actions:** `buildah-build` (v3.1.0, MIT) builds OCI images [71]; `push-to-registry` pushes. Public repos run free [72]; while private, GitHub Free's $12 [73] at $0.006/minute [74] is 2,000 minutes a month.
- **Registry:** Quay.io is free for public repositories [75]; GHCR is free for now [76]. Quay for the Red Hat story.

### 8. Secrets

- Standard SSM parameters are free [20]; `get-parameters-by-path` reads the hierarchy [77] using the instance role's temporary credentials [21].
- IMDS hop limit 1 hides the role from bridged containers [78], which protects it from the research worker but leaves Bedrock and S3 callers without credentials (inference).
- ESO is GA [79] and reads Parameter Store [80], installed from OperatorHub on ROSA [22]; with `edit` the Sandbox cannot install it (inference), so create that Secret from a laptop script.

## Reuse table

Last update: GitHub `pushed_at` or release date, read 2026-11-08.

| Need | Template or project | URL | License | Last update | How we use it | Risk |
|---|---|---|---|---|---|---|
| App image | sclorg `s2i-python-container` | github.com/sclorg/s2i-python-container | Apache-2.0 | 2026-10-14 | Dockerfile pattern | no Python 3.13 |
| Django sample | `sclorg/django-ex` 4.2.x | github.com/sclorg/django-ex | CC0 | 2025-01-15 | wsgi layout | Django 4.2 |
| Compose shape | cookiecutter-django | github.com/cookiecutter/cookiecutter-django | BSD-3-Clause | 2026-11-09 | worker by command | Jinja, Traefik |
| Quadlet units | Podlet | github.com/containers/podlet | MPL-2.0 | 2026-10-08 | generate, hand-edit | review output |
| Local dev | podman-compose | github.com/containers/podman-compose | GPL-2.0 | 2026-11-03 | Mac only | not production |
| TLS and static | Caddy | github.com/caddyserver/caddy | Apache-2.0 | 2026-11-09 | Caddyfile below | needs DNS name |
| ffmpeg | FFmpeg-Builds `linux64-lgpl` | github.com/FFmpeg-Builds/FFmpeg-Builds | MIT; LGPL binary | 2026-11-08 | `COPY` into image | builds expire |
| Postgres | sclorg `postgresql-container` | github.com/sclorg/postgresql-container | Apache-2.0 | 2026-10-27 | VM and Sandbox DB | Red Hat registry login |
| Kustomize | django-keel | github.com/CuriousLearner/django-keel | MIT | 2026-11-02 | overlay layout | generator |
| Tekton | `openshift/pipelines-tutorial` | github.com/openshift/pipelines-tutorial | Apache-2.0 | 2026-08-24 | `04_pipeline.yaml` | Sandbox buildah untested |
| Image CI | `redhat-actions/buildah-build` | github.com/redhat-actions/buildah-build | MIT | 2026-08-23 | build, push | push action from 2021 |
| ROSA secrets | External Secrets Operator | github.com/external-secrets/external-secrets | Apache-2.0 | 2026-11-05 | ROSA day | not in Sandbox |
| Blender image | BlenderKit `headless-blender-container` | github.com/BlenderKit/headless-blender-container | none | 2026-06-25 | read only | no license |

## Implications for e-waste

**Adopt:** `ubi9/python-312` and the sclorg pattern, FFmpeg-Builds `lgpl`, Quadlet with Caddy and auto-update on a `t3.large`, Kustomize, the tutorial pipeline, buildah-build to Quay. **Adapt:** cookiecutter-django's worker-by-command, Podlet output, django-keel's overlays. **Avoid:** EPEL/RPM Fusion ffmpeg, arm64, RDS/ElastiCache, Helm, ESO in the Sandbox, podman-compose in production.

Files: `deploy/containers/Containerfile.{app,blender}`, `compose.yaml`, `deploy/vm/{quadlet/,Caddyfile,ewaste-secrets}`, `deploy/openshift/{base,overlays/sandbox,overlays/rosa,templates}`, `.tekton/pipeline.yaml` (from `04_pipeline.yaml`, `apply-manifests` replaced by `oc apply -k`), `.github/workflows/images.yml`.

```dockerfile
# deploy/containers/Containerfile.app: API and both Celery queues
FROM registry.access.redhat.com/ubi9/ubi-minimal AS ffmpeg
ARG FFMPEG_URL     # pinned monthly FFmpeg-Builds linux64-lgpl asset
ARG FFMPEG_SHA256
RUN microdnf install -y tar xz && curl -fsSLo /f.tar.xz "$FFMPEG_URL" \
 && echo "$FFMPEG_SHA256  /f.tar.xz" | sha256sum -c && mkdir /ff \
 && tar -xJf /f.tar.xz -C /ff --strip-components=1
FROM registry.access.redhat.com/ubi9/python-312
USER 0
COPY --from=ffmpeg /ff/bin/ffmpeg /ff/bin/ffprobe /usr/local/bin/
COPY . /opt/app-root/src
RUN chown -R 1001:0 /opt/app-root/src && chmod -R g=u /opt/app-root/src
USER 1001
RUN pip install --no-cache-dir -r requirements.txt && python manage.py collectstatic --noinput
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8080", "--workers", "2"]
```

```ini
# /etc/containers/systemd/worker-research.container (api, postgres, redis, caddy alike)
[Unit]
Requires=ewaste-secrets.service redis.service
After=ewaste-secrets.service redis.service
[Container]
Image=quay.io/ORG/e-waste-app:prod
AutoUpdate=registry
Network=ewaste.network
EnvironmentFile=/etc/e-waste/app.env
Exec=celery -A config worker -Q research -c 2
[Service]
Restart=always
[Install]
WantedBy=multi-user.target
```

```sh
# /usr/local/libexec/ewaste-secrets, run by ewaste-secrets.service (oneshot, UMask=0077)
aws ssm get-parameters-by-path --path /app/e-waste/ --recursive --with-decryption \
  --query 'Parameters[].[Name,Value]' --output text \
  | sed -E 's#^/app/e-waste/##; s#\t#=#' > /etc/e-waste/app.env
```

```caddyfile
{$SITE_HOST} {
  encode
  handle /api/* {
    reverse_proxy 127.0.0.1:8080
  }
  handle {
    root * /srv/client
    try_files {path} /index.html
    file_server
  }
}
```

```yaml
# templates/blender-job.yaml (the modeling worker's ServiceAccount needs a Role to create Jobs)
apiVersion: batch/v1
kind: Job
metadata: {generateName: blender-}
spec:
  activeDeadlineSeconds: 600
  ttlSecondsAfterFinished: 3600
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: blender
        image: quay.io/ORG/e-waste-blender:prod
        resources: {requests: {cpu: 500m, memory: 1Gi}, limits: {cpu: "2", memory: 3Gi}}
---
# base/deny-metadata.yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: deny-metadata}
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress: [{to: [{ipBlock: {cidr: 0.0.0.0/0, except: [169.254.169.254/32]}}]}]
```

```yaml
# .github/workflows/images.yml
on: {push: {branches: [main]}}
jobs:
  app:
    runs-on: ubuntu-24.04
    steps:
    - uses: actions/checkout@v4
    - id: build
      uses: redhat-actions/buildah-build@v3
      with: {image: e-waste-app, tags: "${{ github.sha }} prod", containerfiles: deploy/containers/Containerfile.app}
    - uses: redhat-actions/push-to-registry@v2
      with: {image: "${{ steps.build.outputs.image }}", tags: "${{ steps.build.outputs.tags }}", registry: quay.io/ORG, username: "${{ secrets.QUAY_USER }}", password: "${{ secrets.QUAY_TOKEN }}"}
```

## Risks and open questions

- **Phone codecs:** iPhone HEVC (unverified) needs a decoder `ffmpeg-free` lacks; test the static build on real uploads in week 1.
- **8 GiB headroom** for a Blender Job plus six services is unmeasured; the fallback `t3.xlarge` costs $113.82 more.
- **Credentials in containers:** raise the hop limit to 2 and block 169.254.169.254 for the research network with nftables, or pass scoped keys [78]. Untested.
- **Sandbox:** buildah, NetworkPolicy under `edit`, and which quota counts Job pods are unverified; the tier template is upstream `master`.
- **Third parties until 29 January:** sslip.io and FFmpeg-Builds. Mirror the tarball; consider a cheap domain (price unverified).

## Sources

1. Vantage: t3.large. https://instances.vantage.sh/aws/ec2/t3.large
2. AWS: EBS pricing. https://aws.amazon.com/ebs/pricing/
3. AWS: VPC pricing. https://aws.amazon.com/vpc/pricing/
4. PyPI: bpy. https://pypi.org/project/bpy/
5. Blender: 5.2 release directory. https://download.blender.org/release/Blender5.2/
6. sclorg: Python 3.12 container README. https://raw.githubusercontent.com/sclorg/s2i-python-container/master/3.12/README.md
7. sclorg: Python 3.12 container README. https://raw.githubusercontent.com/sclorg/s2i-python-container/master/3.12/README.md
8. cookiecutter-django: docker-compose.production.yml. https://raw.githubusercontent.com/cookiecutter/cookiecutter-django/main/%7B%7Bcookiecutter.project_slug%7D%7D/docker-compose.production.yml
9. Fedora Packages: ffmpeg-free. https://packages.fedoraproject.org/pkgs/ffmpeg/ffmpeg-free/
10. FFmpeg-Builds README. https://raw.githubusercontent.com/FFmpeg-Builds/FFmpeg-Builds/master/README.md
11. FFmpeg-Builds README. https://raw.githubusercontent.com/FFmpeg-Builds/FFmpeg-Builds/master/README.md
12. Podman: podman-systemd.unit(5). https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html
13. Podman: podman-systemd.unit(5). https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html
14. Podman: podman-auto-update(1). https://docs.podman.io/en/latest/markdown/podman-auto-update.1.html
15. GitHub: containers/podlet. https://github.com/containers/podlet
16. Kubernetes: Kustomize. https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/
17. openshift/pipelines-tutorial 04_pipeline.yaml. https://raw.githubusercontent.com/openshift/pipelines-tutorial/master/01_pipeline/04_pipeline.yaml
18. Caddy: Common Caddyfile patterns. https://caddyserver.com/docs/caddyfile/patterns
19. AWS: CloudFront pricing. https://aws.amazon.com/cloudfront/pricing/
20. AWS: Systems Manager pricing. https://aws.amazon.com/systems-manager/pricing/
21. AWS: IAM roles for EC2. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html
22. Red Hat Cloud Experts: ESO on ROSA (2026-09-27). https://cloud.redhat.com/experts/rosa/eso/
23. openshift-docs: image creation guidelines. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/images-create-guide-openshift.adoc
24. sclorg: Python 3.14 container README. https://raw.githubusercontent.com/sclorg/s2i-python-container/master/3.14/README.md
25. sclorg: Python 3.12 container README. https://raw.githubusercontent.com/sclorg/s2i-python-container/master/3.12/README.md
26. sclorg: django-ex README. https://raw.githubusercontent.com/sclorg/django-ex/master/README.md
27. sclorg: django-ex README. https://raw.githubusercontent.com/sclorg/django-ex/master/README.md
28. Fedora Packages: ffmpeg-free. https://packages.fedoraproject.org/pkgs/ffmpeg/ffmpeg-free/
29. Fedora Packages: ffmpeg-free. https://packages.fedoraproject.org/pkgs/ffmpeg/ffmpeg-free/
30. Fedora: ffmpeg.spec (epel9). https://src.fedoraproject.org/rpms/ffmpeg/raw/epel9/f/ffmpeg.spec
31. Fedora: ffmpeg enable_decoders (epel9). https://src.fedoraproject.org/rpms/ffmpeg/raw/epel9/f/enable_decoders
32. Red Hat Bugzilla 2138455. https://bugzilla.redhat.com/show_bug.cgi?id=2138455
33. RPM Fusion: Configuration. https://rpmfusion.org/Configuration
34. FFmpeg-Builds README. https://raw.githubusercontent.com/FFmpeg-Builds/FFmpeg-Builds/master/README.md
35. FFmpeg: Legal. https://ffmpeg.org/legal.html
36. FFmpeg: Legal. https://ffmpeg.org/legal.html
37. Vantage: m7i.large. https://instances.vantage.sh/aws/ec2/m7i.large
38. Vantage: t3.xlarge. https://instances.vantage.sh/aws/ec2/t3.xlarge
39. Vantage: t4g.large. https://instances.vantage.sh/aws/ec2/t4g.large
40. AWS: EC2 On-Demand pricing. https://aws.amazon.com/ec2/pricing/on-demand/
41. AWS: burstable unlimited mode. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html
42. AWS: burstable unlimited mode. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html
43. AWS: EC2 On-Demand pricing. https://aws.amazon.com/ec2/pricing/on-demand/
44. AWS: Lightsail pricing. https://aws.amazon.com/lightsail/pricing/
45. AlmaLinux wiki: AWS AMIs. https://wiki.almalinux.org/cloud/AWS.html
46. Vantage: db.t4g.micro. https://instances.vantage.sh/aws/rds/db.t4g.micro
47. Vantage: cache.t4g.micro. https://instances.vantage.sh/aws/elasticache/cache.t4g.micro
48. Podman: podman-systemd.unit(5). https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html
49. Podman: podman-systemd.unit(5). https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html
50. podman-compose README. https://raw.githubusercontent.com/containers/podman-compose/main/README.md
51. Podman: podman-kube-play(1). https://docs.podman.io/en/latest/markdown/podman-kube-play.1.html
52. Caddy: Automatic HTTPS. https://caddyserver.com/docs/automatic-https
53. sslip.io. https://sslip.io/
54. AWS: CloudFront pricing. https://aws.amazon.com/cloudfront/pricing/
55. GitHub Docs: Pages limits. https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits
56. Cloudflare: Pages limits. https://developers.cloudflare.com/pages/platform/limits/
57. PyPI: django-cors-headers. https://pypi.org/project/django-cors-headers/
58. AWS: S3 CORS. https://docs.aws.amazon.com/AmazonS3/latest/userguide/cors.html
59. Red Hat: Developer Sandbox FAQ. https://developers.redhat.com/developer-sandbox/FAQ
60. openshift-docs: edge route via Ingress. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/nw-ingress-edge-route-default-certificate.adoc
61. Kubernetes: Jobs. https://kubernetes.io/docs/concepts/workloads/controllers/job/
62. Kubernetes: Jobs. https://kubernetes.io/docs/concepts/workloads/controllers/job/
63. Kubernetes: Network Policies. https://kubernetes.io/docs/concepts/services-networking/network-policies/
64. host-operator: base1ns ns_dev.yaml. https://raw.githubusercontent.com/codeready-toolchain/host-operator/master/deploy/templates/nstemplatetiers/base1ns/ns_dev.yaml
65. host-operator: base1ns ns_dev.yaml. https://raw.githubusercontent.com/codeready-toolchain/host-operator/master/deploy/templates/nstemplatetiers/base1ns/ns_dev.yaml
66. host-operator: base1ns ns_dev.yaml. https://raw.githubusercontent.com/codeready-toolchain/host-operator/master/deploy/templates/nstemplatetiers/base1ns/ns_dev.yaml
67. host-operator: base1ns ns_dev.yaml. https://raw.githubusercontent.com/codeready-toolchain/host-operator/master/deploy/templates/nstemplatetiers/base1ns/ns_dev.yaml
68. host-operator: base1ns cluster.yaml. https://raw.githubusercontent.com/codeready-toolchain/host-operator/master/deploy/templates/nstemplatetiers/base1ns/cluster.yaml
69. host-operator: base1ns spacerole_admin.yaml. https://raw.githubusercontent.com/codeready-toolchain/host-operator/master/deploy/templates/nstemplatetiers/base1ns/spacerole_admin.yaml
70. Red Hat: Using OpenShift Pipelines (2024-04-23). https://developers.redhat.com/learn/openshift/using-openshift-pipelines
71. redhat-actions/buildah-build README. https://raw.githubusercontent.com/redhat-actions/buildah-build/main/README.md
72. GitHub Docs: Actions billing. https://docs.github.com/en/billing/concepts/product-billing/github-actions
73. GitHub Docs: Actions billing. https://docs.github.com/en/billing/concepts/product-billing/github-actions
74. GitHub Docs: Actions billing. https://docs.github.com/en/billing/concepts/product-billing/github-actions
75. Red Hat: Reintroducing Quay.io (2023-04-10). https://www.redhat.com/en/blog/reintroducing-quay.io-welcome
76. GitHub Docs: Packages billing. https://docs.github.com/en/billing/concepts/product-billing/github-packages
77. AWS CLI: ssm get-parameters-by-path. https://docs.aws.amazon.com/cli/latest/reference/ssm/get-parameters-by-path.html
78. AWS: Access instance metadata. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instancedata-data-retrieval.html
79. Red Hat: Introducing ESO for OpenShift (2025-11-11). https://developers.redhat.com/articles/2025/11/11/introducing-external-secrets-operator-openshift
80. ESO: AWS Parameter Store provider. https://external-secrets.io/latest/provider/aws-parameter-store/
