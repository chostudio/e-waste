# Deployment and model costs

## Summary

- **Develop for free** on OpenShift Local (on a laptop) or the Red Hat Developer Sandbox.
- **Build locally with Podman.** Use Red Hat UBI-based OCI images and push to ECR or Red Hat Quay; OpenShift Pipelines can build with Buildah in CI.
- **Demo on ROSA** (Red Hat OpenShift Service on AWS), paid with AWS credits. Run the cluster only for the demo window, because a ROSA cluster costs money for every hour it exists.
- **Keep the cluster small.** Put stateful services in AWS managed services (RDS, S3) and run only the stateless parts on OpenShift.
- **Run the agents on Claude through Amazon Bedrock,** paid with AWS credits, after confirming the credits actually cover it (see below). Use record/replay so development hardly spends tokens at all.

## Environments

| Environment | Where | Cost | Use |
|---|---|---|---|
| Local | Podman for containers; OpenShift Local (formerly CodeReady Containers) for a local cluster, or Podman with a compatible Compose provider for multi-service development | Free | Day-to-day development |
| Shared dev | Red Hat Developer Sandbox | Free; about 30 days (extendable), one namespace, roughly 14 GB RAM / 40 GB storage | First real OpenShift deploy; showing the app to teammates |
| Demo | ROSA (hosted control plane) in the shared AWS account | ROSA service fee + EC2/EBS/ELB; billed through AWS | Judging, the recorded demo, and interviews |

ROSA service fees are metered through AWS Marketplace. **Confirm in the Billing console, or with an AWS Support case, that your promotional credits cover both the Marketplace service fee and the EC2 infrastructure** before creating the cluster. If the credits don't cover the service fee, OKD (the free community distribution OpenShift is built on) on EC2 is the fallback. It is more work to run.

## What runs where

```mermaid
flowchart LR
    subgraph Phone["Phone"]
        APP[React Native app<br/>Expo / EAS build]
    end

    subgraph ROSA["OpenShift (ROSA)"]
        RT[Route · TLS]
        WEB[Django + DRF<br/>gunicorn]
        WS[Django Channels<br/>daphne]
        CEL[Celery workers<br/>research and agent stages]
        BL[Blender Job<br/>headless + private MCP adapter]
        RD[(Redis)]
    end

    subgraph AWS["AWS managed"]
        RDS[(RDS Postgres)]
        S3[(S3<br/>video · frames · glb · usdz)]
        BR[Amazon Bedrock<br/>Claude]
        SSM[SSM Parameter Store<br/>/app/e-waste/*]
    end

    APP --> RT --> WEB
    RT --> WS
    APP -- presigned PUT/GET --> S3
    WEB --> RDS
    WEB --> RD
    CEL --> RD
    CEL --> RDS
    CEL --> BR
    CEL --> BL
    BL --> S3
    WS --> RD
```

| Workload | OpenShift object | Notes |
|---|---|---|
| Django API | Deployment + Service + Route | Build a Red Hat UBI-based OCI image with Podman locally or Buildah in CI |
| Channels | Deployment + Service; WebSocket path on the same Route | Uses Redis as its channel layer |
| Research and agent workers | Separate Celery Deployments, scaled by queue depth | The research queue gets controlled web search/fetch egress; block access to private networks and cloud metadata endpoints |
| Blender worker | One OpenShift Job per model, submitted from the modeling queue | Run Blender in background mode with resource/time limits; start CPU-only and add GPU only if the selected renderer needs it |
| Redis | Deployment + PVC, or ElastiCache | In-cluster is fine for a hackathon |
| Postgres | RDS | Survives cluster teardown, so the demo's jobs and artifacts are kept |
| Mobile app | Not on the cluster | Built with Expo EAS; points at the Route URL |

## Red Hat technologies to use

These are cheap to adopt and each one is easy to explain in an interview.

- **OpenShift (ROSA):** the platform itself.
- **Podman:** local OCI image build, run, and smoke-test workflow; images use the same OCI format OpenShift runs.
- **Red Hat UBI images:** free, redistributable base images for every container.
- **OpenShift Pipelines (Tekton) + Buildah:** CI that runs tests and agent fixtures, then builds and publishes images.
- **OpenShift GitOps (Argo CD):** the cluster state lives in `deploy/` in this repo and syncs automatically.
- **Optional: OpenShift AI with vLLM,** if you want a self-hosted open model (see below). This needs a GPU node, which burns credits fast.

### OpenShift gotcha: containers run as a random user ID

OpenShift runs containers as an arbitrary non-root UID in group 0. Any directory the app writes to (Blender's temp and config directories, Django's static files) must be writable by group 0. The usual fix is `chgrp -R 0 <dir> && chmod -R g=u <dir>` in the Dockerfile. Upstream Blender images usually assume root, so this matters most for the Blender worker.

## AWS account conventions

These follow the shared deploy account's rules:

- **IAM:** app roles go under the `/app/` path, with the `app-workload-boundary` permissions boundary attached. Pods get AWS access through ROSA's STS-based pod identity. There are no long-lived keys in the cluster.
- **Secrets and config:** SSM Parameter Store under `/app/e-waste/`, synced into the cluster as Secrets.
- **Least privilege:**
  - The Celery role can call `bedrock:InvokeModel*` and read/write the e-waste S3 bucket, nothing more.
  - The Blender role can only write to the bucket's `models/` prefix.

Before creating ROSA, verify in the AWS Billing console or with AWS Support that the specific credits cover both ROSA's Marketplace service fee and the underlying EC2/EBS/load-balancer charges. Check Bedrock, RDS, S3, and any registry charges individually; do not assume one credit balance applies to every service or Marketplace offer.

### Running the Blender MCP workflow in the cloud

The local Blender MCP setup may depend on an interactive Blender UI or a local-only transport. Do not expose that listener directly to the internet or assume the add-on is headless-compatible. In production, have the Modeler submit a short-lived OpenShift Job that starts Blender with `-b` and a controlled Python script. A private MCP adapter in the same pod can expose a small allowlisted set of operations to the agent; alternatively, call Blender's Python API directly and keep the MCP client interface at the agent boundary. The worker reads validated inputs and asset references, writes exports to the `models/` object-store prefix, and exits. Restrict its network access, filesystem, CPU, memory, and runtime. Keep the desktop MCP workflow for local iteration, then verify the exact Blender image and adapter in OpenShift before relying on it for the demo.

## Agents: paying as little as possible for models

### What won't work

**Kiro credits.** They pay for building the app with Kiro (the IDE and agent). They are not an inference API the deployed app can call, so the pipeline's own agents need a separate model provider. What Kiroween judges look at is how Kiro was used: the `/.kiro` directory must be committed at the repo root, not listed in `.gitignore`.

### Options, best first

| Option | Cost to you | Quality for this pipeline | Notes |
|---|---|---|---|
| **Claude on Amazon Bedrock** | AWS credits, *if* they cover it | Best: vision, tool use, long multi-step agent runs | The code barely changes: the Anthropic Python SDK's `AnthropicBedrockMantle` client has the same `messages.create` interface. **Caveat:** Bedrock bills some Claude models through AWS Marketplace ("sold by Anthropic"), and community reports say promotional credits did not cover some of them. Check the Billing console's credit report after a few test calls, or open an AWS Support billing case |
| **Amazon Nova on Bedrock** | AWS credits (Nova is an Amazon model) | Good for detection and frame triage; weaker for ideation and long agent runs | A safe fallback if the credits turn out not to cover Claude |
| **Free API tiers** (Gemini, Groq, GitHub Models, OpenRouter free models) | Free | Varies | Rate limits can break a live demo, and free tiers often use your data for training. Fine for development, risky for judging day |
| **Local open models** (Ollama on the Mac, e.g. a Qwen-VL model) | Free | Noticeably weaker tool use and planning | Good for building and testing plumbing offline |
| **Self-hosted on OpenShift AI** (vLLM on a GPU node) | Credits, fast (GPU instances cost dollars per hour) | Same as local open models | Only worth it as a deliberate Red Hat showcase |

### How much a job costs

A full run (detect → verify → teardown → about 3 ideation turns → manual → modeling) is roughly **150k to 250k tokens**, mostly input. Most of that comes from the Modeler's tool loop and the Researcher's search results.

- **Cheap stages on Claude Haiku 5.5:** frame triage and detection. At first-party pricing it costs cents per million tokens.
- **Everything else on Sonnet 5.5 or Opus 5.5.**
- **Prompt caching:** the agents' system prompts and tool definitions are the same on every call. Caching them cuts the cost of every repeated loop turn.

Bedrock prices differ from Anthropic's first-party prices, so check the Bedrock pricing page for exact figures. Either way, a full run should cost well under a few dollars, and most development never needs one.

### Record and replay (the biggest saving)

- **Every agent call goes through one function,** `llm.run(stage, inputs)`, in `agents/llm.py`. The provider is chosen with an environment variable: `bedrock`, `anthropic`, `ollama`, or `replay`.
- **In `replay` mode,** each stage's output is read from `fixtures/<stage>/<hash of inputs>.json` instead of calling a model. Tests, CI, and frontend work all run in replay mode, so they cost nothing.
- **Recording a new fixture** happens only when a prompt or schema changes. That run is real, and it writes a new fixture.
- **The demo hard drive gets a full set of recorded fixtures,** plus the pre-baked `.glb` and `.usdz`. The demo then works even if Bedrock or the network fails on stage.
