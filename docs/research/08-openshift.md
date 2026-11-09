# OpenShift and Podman hosting: costed plan for the hackathon

## TL;DR

- The smallest ROSA cluster with hosted control planes costs about **$1.14 per hour**: about **$191 for a demo week** and **$55 for the 48-hour window in the brief**. About half of that is the ROSA fee, which is billed through AWS Marketplace [1][2][3].
- **There is no 48-hour window.** Lane 01 (`docs/research/01-hackathon.md`, not re-checked here) found that judges must be able to use the app until January 29, 2027. Keeping ROSA up from the December 4 submission until then costs about **$1,557**. One EC2 VM running Podman costs about **$290** for the same period [4].
- Standard AWS promotional credits do not pay AWS Marketplace charges unless AWS authorizes it [5]. Each credit's "Applicable products" field in the Billing console shows what it covers [6].
- The Developer Sandbox is free for 30 days [7], deletes pods after 12 hours [8] and has a fixed set of tools [9]. That is fine for development and recording, but it cannot host the judges' URL (inference).
- OpenShift Local runs on the MacBook but not on the VPS [10][11]. Blender's X11/GL libraries are in the UBI 9 repositories; ffmpeg is not (inference from repository metadata). AWS App Runner is closed to new customers [12].
- Recommendation: use OpenShift to build and learn (local and Sandbox, plus one optional ROSA day). Serve judges from one EC2 VM running the same UBI images with Podman.

## Findings

### 1. ROSA HCP: price components, smallest cluster, provisioning

- **Fees.** The hosted control plane costs $0.25 per cluster-hour [1]. Workers cost $0.171 per hour for every 4 vCPUs [2]. Both are metered through an AWS Marketplace SaaS product [3].
- **Smallest cluster.** It needs two EC2 instances [13]. The default worker is now m7i.xlarge [14]. There are no infrastructure nodes, so monitoring and the router share both workers with the app [15].
- **Other billable parts:**
  - a 300 GiB gp3 volume per node by default (75 GiB minimum) [16];
  - one ingress Network Load Balancer [17];
  - a NAT gateway in the reference VPC [18].
- **Provisioning.** AWS expects the cluster to be ready in about 10 minutes [19]. First you need service quotas [20], plus IAM roles, an OIDC config and a VPC. Allow half a day the first time (inference).
- **Version.** OpenShift 5.0 is now offered for new clusters [21].

### 2. Cost arithmetic (single AZ, two default workers)

| Item | Rate | Per hour |
|---|---|---|
| Control plane fee | $0.25/h [1] | $0.2500 |
| Worker fee, 2 × 4 vCPU | 2 × $0.171 [2] | $0.3420 |
| EC2, 2 × m7i.xlarge | 2 × $0.2016 [4] | $0.4032 |
| EBS, 2 × 300 GB | 600 × $0.08 / 730 h [22] | $0.0658 |
| NAT gateway | $0.045/h [23] | $0.0450 |
| Ingress NLB | about $0.0225/h (ELB example rate [24]; equal NLB rate is inference) | $0.0225 |
| Public IPv4, about 2 | 2 × $0.005 [25] | $0.0100 |
| **Total** | ROSA fees $0.592 + AWS infrastructure $0.5465 | **$1.1385** |

- **(a) One demo week:** 168 h × $1.1385 = **$191.27**. That is $99.46 of ROSA fees (168 × $0.592) plus $91.81 of infrastructure.
- **(b) 48-hour window:** 48 × $1.1385 = **$54.65**, of which $28.42 is ROSA fees. Adding 3 hours to create, deploy and smoke-test gives 51 × $1.1385 = **$58.06**.
- **(c) What the rules actually need:** the app has to stay up from December 4 to January 29, which is 57 days or 1,368 h. That costs 1,368 × $1.1385 = **$1,557.47**. Covering only the judging period (December 16 to January 29, 1,080 h) costs $1,229.58.
- **Rehearsal day:** 24 × $1.1385 = $27.32. Using 75 GiB volumes instead saves $0.049 per hour.
- **Excluded:** RDS, S3, Bedrock, NAT data ($0.045/GB [23]), LB capacity units, egress.

### 3. AWS credits

- **The terms.** Credits apply only to the services designated for that credit [26], and AWS Marketplace is excluded unless AWS authorizes it [5]. ROSA HCP is sold through Marketplace [3], so its fee is not covered by default (inference).
- **Claude on Bedrock.** Anthropic models need a payment method set up for AWS Marketplace purchases [27], so the same doubt applies. AWS Activate credits explicitly cover Bedrock third-party model spend [28].
- **How to check.** Open each credit under Billing → Credits and read "Applicable products" [6][29]. Then check credit usage the day after a small test charge.
- **Free account plan.** An account on the AWS free plan cannot use other promotional credits [30]. Upgrade it to the paid plan first.

### 4. Free options

- **Developer Sandbox.** It is a shared, multi-tenant cluster [31] with a pre-configured set of tools [9], including OpenShift AI and Dev Spaces [32]. OpenShift Pipelines is preinstalled [33].
  - Quota: Podman Desktop's docs give one project, 14 GB RAM and 40 GB storage [34]. The current Red Hat FAQ gives no RAM, CPU or storage figures.
  - **Unverified:** GitOps, WebSockets through its Routes, and Jobs.
- **OpenShift Local (CRC).** The OpenShift preset needs 4 physical cores, 10.5 GB of free memory and 35 GB of disk [10], and macOS 15 or later [35]. On the 18 GB MacBook it is workable only on AC power (inference). The MicroShift preset needs 2 cores and 4 GB [36].
  - The VPS cannot run it: CRC does not support nested virtualization [11], Ubuntu is not a supported host [37], and the VPS has only 7.6 GB of RAM.
- **OKD.** The installer is fully automated on AWS [38], but you run every node yourselves. One m7i.2xlarge single node ($0.4032/h [39]) plus a load balancer, NAT and disk is about $75 to $85 a week, with more effort than ROSA (inference; sizing unverified).

### 5. Podman, UBI, Blender, registries

- **Podman Desktop.** Install it from the .dmg, which its docs recommend over Homebrew [40]. On Apple Silicon the Podman machine runs applehv with Rosetta on by default [41]. Build `--platform linux/amd64` images [42] for the x86 workers.
- **Django and Celery.** The `ubi9/python-312` README shows a Dockerfile that owns the app as `1001:0` and runs it as `USER 1001` [43]. Use one image for gunicorn, daphne and Celery, with a different command for each.
- **Blender on UBI 9.** The UBI 9 repositories carry glibc 2.34 (Blender needs 2.28 or newer) and the X11/GL libraries an official build loads: libX11, libXi, libXxf86vm, libXfixes, libXrender, libxkbcommon, libSM, libICE, libepoxy and mesa-libGL/EGL. They do not carry ffmpeg (inference from repository metadata and Blender's requirements table).
- **Registries.** Quay.io is free for public repositories and paid for private ones [44]. ECR charges $0.10 per GB-month [45].

### 6. OpenShift specifics

- **Arbitrary UID.** Directories the app writes to must be owned by the root group and be group-writable [46]. For Blender, point `HOME`, its config and temp directories there (inference).
- **Routes and WebSockets.** Idle WebSocket tunnels last 1 hour by default [47], and the normal server timeout is 30 seconds [48]. Send a Channels heartbeat every 20 to 30 seconds (inference).
- **Jobs.** Give each Blender Job resource requests and limits, plus `activeDeadlineSeconds`, which caps the Job's total runtime [49].
- **Egress.** A NetworkPolicy `ipBlock` that allows `0.0.0.0/0` except `169.254.169.254/32` works in any namespace [50] (the rule is inference). EgressFirewall needs a cluster administrator [51], so it is not available in the Sandbox. New ROSA clusters require IMDSv2 [52], but that alone does not block pods, so keep the deny rule (inference).
- **Pod identity on ROSA.** Annotate the service account with `eks.amazonaws.com/role-arn` [53]; pods then get temporary STS credentials [54]. As `docs/deployment.md` plans.
- **Tekton and Argo CD effort for two people (inference):**
  - Tekton: Pipelines creates a `pipeline` service account that can build and push images [55]. One test-build-push pipeline takes about a day.
  - Argo CD: the GitOps operator creates its own namespace and instance [56]. Syncing `deploy/` takes half a day but needs cluster-admin (CRC or ROSA only), and pays off only if you recreate ROSA clusters.

### 7. Red Hat programs for students

- **ROSA hands-on experience:** a free 8-hour cluster in a Red Hat account [57].
- **Developer Subscription for Individuals:** no-cost RHEL on up to 16 systems [58].
- **Red Hat Academy:** works only through partner institutions [59]. Whether OSU is a partner is unverified.
- **OpenShift credits:** none found for students or hackathons.

### 8. Simple alternatives

| Option | Week (168 h) | 48 h | Effort (inference) |
|---|---|---|---|
| Developer Sandbox | $0 | $0 | 1 to 2 days the first time |
| One EC2 m7i.xlarge running Podman, 50 GB gp3, 1 IPv4: $0.2121/h [4][22][25] | $35.63 | $10.18 | half a day |
| ECS Fargate, 1.75 vCPU / 3.5 GB always on, plus ALB and 2 IPv4: about $0.119/h [60][24][25] | about $20 | about $5.70 | 1 to 2 days |
| ROSA HCP, minimum (§2) | $191.27 | $54.65 | 1 day, then about 1 hour per rebuild |

The Fargate rates work out to $0.0405 per vCPU-hour and $0.0044 per GB-hour [60]; the task sizes are assumptions. Over the 1,368 h from December 4 to January 29, the EC2 VM costs $290.15, Fargate about $163 and ROSA $1,557.

## Implications for e-waste

**Tiered plan.** This replaces the plan in `docs/deployment.md` → Summary.

1. **November 9 to 15: local only, $0.** Use Podman Desktop with UBI images in replay mode, and the CRC OpenShift preset only on AC power.
2. **November 16 to December 4: Developer Sandbox, $0.** Run the Deployments, Route, Blender Job and one Tekton pipeline there, and record the video there.
3. **Optional single ROSA day, about $27, before December 4.** Do it only after "Applicable products" shows ROSA, or after the team accepts about $14 of ROSA fees in cash. Use it for the interview story (STS, EgressFirewall) and B-roll.
4. **December 4 to January 29: judges' URL on one EC2 VM, about $290.** Run the same UBI images under Podman.

Is OpenShift worth it? As the judges' host, no: it costs about five times as much as the VM. As a build-and-learn platform, yes, at $0 to $27.

**Doc changes:**
- **Change `docs/deployment.md` → Environments, "Demo" row:** it contradicts lane 01's rules, because hosting judges on ROSA would cost about $1,557. Move judging to the VM. For a ROSA day, add the NAT gateway, public IPv4 and the 2 × m7i.xlarge default (about $1.14/h).
- **Change `README.md` → Stack, "Hosting" row:** OpenShift (Sandbox, optional ROSA) is for development and the video; the judges' host is an EC2 VM running Podman; OpenShift Local is MacBook-only.
- **Change `docs/deployment.md` → Environments, "Shared dev" row:** add the 12-hour pod deletion and the fixed tool set. The 14 GB / 40 GB figures come from Podman Desktop's docs, not Red Hat's FAQ. "Extendable" overstates the FAQ, which says only that Red Hat may change the trial length for certain users [61].
- **Keep `docs/deployment.md` → the credit warning after the table,** and add that the terms exclude Marketplace by default and that a free-plan account can't use credits.
- **Change `docs/deployment.md` → the OKD fallback:** make it "one EC2 VM running Podman".
- **Change `docs/deployment.md` → Red Hat technologies:** keep Podman, UBI and Tekton. Make GitOps apply to ROSA and CRC only. Drop OpenShift AI with vLLM.
- **Change `docs/deployment.md` → What runs where:**
  - research workers: a NetworkPolicy metadata deny in every environment;
  - Blender Job: `activeDeadlineSeconds` plus limits;
  - Channels: a heartbeat.
- **Resolve `docs/architecture.md` → Open questions:** "keep one warm worker" conflicts with "one Job per model". Pick one.
- **Change `docs/architecture.md` → Components, "Media worker" row:** ffmpeg must come from outside the UBI repositories.
- **Change `README.md` → Hosting and deployment:** Quay is free only for public images, so use ECR for private ones.

## Risks and open questions

- It is unknown whether the credits cover the ROSA fee or Claude on Bedrock. Check before creating anything.
- New accounts may have low vCPU quotas (unverified). Run `rosa verify quota` early.
- Sandbox CPU quota, GitOps, WebSocket Routes, Jobs, and whether the URL survives a new trial are all unverified. Test them in week 1.
- Rendering Blender check frames on CPU-only pods may require Cycles, because EEVEE needs an OpenGL/EGL context (unverified).
- docs.redhat.com returned HTTP 403 to automated fetches, so OpenShift facts cite the `openshift-docs` sources on GitHub (`main`), which may include unreleased changes.

## Sources

1. AWS: ROSA pricing. https://aws.amazon.com/rosa/pricing/
2. AWS: ROSA pricing. https://aws.amazon.com/rosa/pricing/
3. AWS: ROSA and Marketplace. https://docs.aws.amazon.com/rosa/latest/userguide/integration-marketplace.html
4. Vantage: m7i.xlarge. https://instances.vantage.sh/aws/ec2/m7i.xlarge (live)
5. AWS: Promotional Credit terms. https://aws.amazon.com/awscredits/ (2026-09-24)
6. AWS: Applying credits. https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/useconsolidatedbilling-credits.html
7. Red Hat: Developer Sandbox. https://developers.redhat.com/developer-sandbox
8. Red Hat: Sandbox FAQ. https://developers.redhat.com/developer-sandbox/FAQ
9. Red Hat: Sandbox FAQ. https://developers.redhat.com/developer-sandbox/FAQ
10. CRC: Installing. https://crc.dev/docs/installing/
11. CRC: Installing. https://crc.dev/docs/installing/
12. AWS: App Runner availability change. https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html
13. AWS: ROSA architecture models. https://docs.aws.amazon.com/rosa/latest/userguide/rosa-architecture-models.html
14. openshift-docs: provisioned AWS infrastructure. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/rosa-aws-provisioned.adoc (main)
15. AWS: ROSA architecture models. https://docs.aws.amazon.com/rosa/latest/userguide/rosa-architecture-models.html
16. openshift-docs: provisioned AWS infrastructure. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/rosa-aws-provisioned.adoc (main)
17. openshift-docs: provisioned AWS infrastructure. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/rosa-aws-provisioned.adoc (main)
18. AWS: create ROSA HCP cluster. https://docs.aws.amazon.com/rosa/latest/userguide/getting-started-hcp.html
19. AWS: create ROSA HCP cluster. https://docs.aws.amazon.com/rosa/latest/userguide/getting-started-hcp.html
20. AWS: set up ROSA. https://docs.aws.amazon.com/rosa/latest/userguide/set-up.html
21. openshift-docs: ROSA notes Q4 2026. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/rosa-release-notes-q4-2026.adoc (main)
22. AWS: ROSA pricing. https://aws.amazon.com/rosa/pricing/
23. AWS: VPC pricing. https://aws.amazon.com/vpc/pricing/
24. AWS: ELB pricing. https://aws.amazon.com/elasticloadbalancing/pricing/
25. AWS: VPC pricing. https://aws.amazon.com/vpc/pricing/
26. AWS: Promotional Credit terms. https://aws.amazon.com/awscredits/ (2026-09-24)
27. AWS: Bedrock model access. https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html
28. AWS: Activate terms. https://aws.amazon.com/activate/terms/ (2026-01-22)
29. AWS: credit not applied. https://aws.amazon.com/premiumsupport/knowledge-center/aws-promotional-credit/ (2026-09-30)
30. AWS: account plans. https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html
31. Red Hat: Sandbox FAQ. https://developers.redhat.com/developer-sandbox/FAQ
32. Red Hat: Sandbox FAQ. https://developers.redhat.com/developer-sandbox/FAQ
33. Red Hat: Using OpenShift Pipelines. https://developers.redhat.com/learn/openshift/using-openshift-pipelines (2024-04-23)
34. Podman Desktop: Developer Sandbox. https://podman-desktop.io/docs/openshift/developer-sandbox
35. CRC: Installing. https://crc.dev/docs/installing/
36. CRC: Installing. https://crc.dev/docs/installing/
37. CRC: Installing. https://crc.dev/docs/installing/
38. OKD home. https://okd.io/
39. Vantage: m7i.2xlarge. https://instances.vantage.sh/aws/ec2/m7i.2xlarge (live)
40. Podman Desktop: macOS install. https://podman-desktop.io/docs/installation/macos-install
41. Podman Desktop: Rosetta. https://podman-desktop.io/docs/podman/rosetta
42. Podman: podman-build. https://docs.podman.io/en/latest/markdown/podman-build.1.html
43. sclorg: python-312 README. https://raw.githubusercontent.com/sclorg/s2i-python-container/master/3.12/README.md (master)
44. Red Hat: Reintroducing Quay.io. https://www.redhat.com/en/blog/reintroducing-quay.io-welcome (2023-04-10, older)
45. AWS: ECR pricing. https://aws.amazon.com/ecr/pricing/
46. openshift-docs: image guidelines. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/images-create-guide-openshift.adoc (main)
47. openshift-docs: router timeouts. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/ingress-controller-router-timeout.adoc (main)
48. openshift-docs: router timeouts. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/ingress-controller-router-timeout.adoc (main)
49. Kubernetes: Jobs. https://kubernetes.io/docs/concepts/workloads/controllers/job/ (2026-10-12)
50. Kubernetes: Network Policies. https://kubernetes.io/docs/concepts/services-networking/network-policies/ (2026-04-14)
51. openshift-docs: egress firewall. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/nw-egress-firewall-about.adoc (main)
52. openshift-docs: ROSA notes Q4 2026. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/rosa-release-notes-q4-2026.adoc (main)
53. openshift-docs: pod identity webhook. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/understanding-pod-identity-webhook-workflow-in-user-defined-projects.adoc (main)
54. openshift-docs: pod identity webhook. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/understanding-pod-identity-webhook-workflow-in-user-defined-projects.adoc (main)
55. GitHub: pipelines-tutorial. https://github.com/openshift/pipelines-tutorial
56. GitHub: gitops-operator. https://github.com/redhat-developer/gitops-operator
57. Red Hat: ROSA hands-on. https://www.redhat.com/en/technologies/cloud-computing/openshift/rosa-hands-on
58. Red Hat: no-cost RHEL FAQ. https://developers.redhat.com/articles/faqs-no-cost-red-hat-enterprise-linux (2026-04-22)
59. Red Hat Academy. https://www.redhat.com/en/services/training/red-hat-academy
60. AWS: Fargate pricing. https://aws.amazon.com/fargate/pricing/
61. Red Hat: Sandbox FAQ. https://developers.redhat.com/developer-sandbox/FAQ
