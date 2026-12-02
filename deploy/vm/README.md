# Judges' host

One EC2 instance (x86-64, AlmaLinux 9) serves the app to the judges from 2026-12-02 until 2027-01-29.

**Phase 1, which this folder installs today, serves the recorded demo job only.** Postgres, Redis, the API, four Celery workers and Caddy run as Podman Quadlet units. Both images are built on the instance. The secrets are generated on the instance, in `/etc/e-waste/app.env`. Nothing else comes from AWS: no bucket, no model, no registry, no instance role. Every app unit runs with `LLM_PROVIDER=replay` and the modeling worker with `BLENDER_RUNNER=none`.

**Nothing here has run on a host yet.** The three images were built for the first time on 2026-12-01, in CI (`.github/workflows/images.yml`, run 46762041425 on `main`), and no container was started from them; no unit has started, and Caddy has never read the Caddyfile. [What was never run](#what-was-never-run) lists it all.

The host name is not chosen yet. It is one value, `SITE_HOST`, given once to the script.

## 1. Owner: the AWS console

These steps start the spend: about $4.27 a day on `t3.xlarge`, about $2.22 on `t3.large` (rates read on 2026-11-30; the sums are in `docs/deployment.md`).

1. Sign in to the console and set the Region, top right, to **US West (Oregon) `us-west-2`**.
2. **EC2 → Key Pairs → Create key pair.** Name `e-waste-judges`, type **ED25519**, format **.pem**. Move the downloaded file to `~/.ssh/e-waste-judges.pem` and run `chmod 600 ~/.ssh/e-waste-judges.pem`.
3. **EC2 → Security Groups → Create security group.** Name `e-waste-judges`, description `e-waste judges host`, the default VPC. Inbound rules, three:
   - **HTTP**, port 80, source **Anywhere-IPv4** (`0.0.0.0/0`)
   - **HTTPS**, port 443, source **Anywhere-IPv4** (`0.0.0.0/0`)
   - **SSH**, port 22, source **My IP**

   Leave the outbound rule as it is (all traffic). "My IP" is the address of the network you are on now: after moving to another network, edit that one rule.
4. **EC2 → Instances → Launch instances.**
   - Name: `e-waste-judges`. Add a tag: key `project`, value `e-waste`.
   - Image: **Browse more AMIs → Community AMIs**, search `AlmaLinux OS 9`, architecture **x86_64**. Take the newest image named `AlmaLinux OS 9.<n>.<date> x86_64` whose owner is the AlmaLinux OS Foundation: compare the owner number the console shows with the one on <https://wiki.almalinux.org/cloud/AWS.html>. Do not take it from the AWS Marketplace tab, which asks for a subscription. (Not verified: nobody has launched it on this account.)
   - Instance type: **`t3.xlarge`** (4 vCPU, 16 GiB). Nobody has measured whether 8 GiB is enough, and the images are built on this machine. It can go down to `t3.large` later with a stop and a start.
   - Key pair: `e-waste-judges`.
   - Network settings: **Select existing security group** → `e-waste-judges`.
   - Storage: **60 GiB**, **gp3**.
   - Advanced details: **Metadata version** = `V2 only (token required)`; **Metadata response hop limit** = `2`; **Termination protection** = `Enable`. Leave **IAM instance profile** empty and **Credit specification** at its default.
   - Launch.
5. **EC2 → Elastic IPs → Allocate Elastic IP address** (Amazon's pool). Then **Actions → Associate Elastic IP address** → instance `e-waste-judges`.
6. **DNS**, at the provider of a domain you already have: one record, type **A**, name = the host name you choose, value = the Elastic IP, TTL 300. No proxy in front of it (on Cloudflare: "DNS only"): Caddy gets its certificate by answering on ports 80 and 443 itself.
7. On the laptop, add to `~/.ssh/config`:

   ```
   Host ewaste-vm
     HostName <the Elastic IP>
     User ec2-user
     IdentityFile ~/.ssh/e-waste-judges.pem
   ```

   `ec2-user` is the login of the AlmaLinux image (not verified). Check with `ssh ewaste-vm true`.
8. Give the agent the host name from step 6.

After the site works (section 3):

9. On an iPhone in Safari and on an Android phone: open the URL, run the demo drive to the manual, try "View in AR". Neither has been done on a phone.
10. **EC2 → Instances → `e-waste-judges` → Actions → Image and templates → Create image**, name `e-waste-judges-<date>`. The instance restarts for it, and the units come back by themselves.
11. An outside health check, because the hourly check below runs on the instance and so cannot say that the instance is down. **Route 53 → Health checks → Create health check**: endpoint by domain name, protocol **HTTPS**, the host name, port 443, path `/api/health`; then an alarm on it that mails you through an SNS topic. This needs rights the account's owner may have to give, and it is $1 a month. (Not verified.)
12. On 2027-01-30: turn termination protection off, terminate the instance, release the Elastic IP, delete the image of step 10 with its snapshot, delete the health check and the DNS record.

## 2. Agent: bring the site up

From the repository root on the laptop, once `ssh ewaste-vm true` works and the DNS record resolves:

```bash
VM=ewaste-vm                    # the ssh host of step 7
SITE=<the public host name>     # the one value that is not chosen yet

bash scripts/vm-push.sh "$VM"
ssh -t "$VM" "cd e-waste && sudo SITE_HOST=$SITE bash scripts/vm-up.sh"
```

`vm-push.sh` copies the checkout to `~/e-waste` on the instance, without version history, local environments or any `.env` file but `.env.example`. `vm-up.sh` does the rest, and stops at the first step that fails:

1. installs Podman;
2. builds `localhost/e-waste-app:prod` and `localhost/e-waste-web:prod` (first builds: expect to fix something);
3. checks that the app image has `curl`, `gunicorn` and `celery`, and that Caddy accepts `deploy/vm/Caddyfile`;
4. writes `/etc/e-waste/app.env`, mode 0600, with a random Django key and database password that are never printed;
5. installs the units, starts Postgres and Redis, runs the migrations, starts the API, the workers and Caddy;
6. waits for `https://$SITE/api/health`, runs the recorded demo job once, and turns on the hourly check.

To deploy a change, run the same two commands again; `SITE_HOST` may then be left out. The secrets and the database stay. A different `SITE_HOST` moves the site to that name.

Then restart the machine once and check that everything returns:

```bash
ssh "$VM" sudo systemctl reboot
sleep 90 && curl -fsS -o /dev/null -w '%{http_code}\n' "https://$SITE/api/health"
```

**If the images do not build or the units do not hold by the evening of 1 December, switch to Plan Z** (section 4). The owner confirms the switch.

## 3. How to see that it works

| Check | Command | Good answer |
|---|---|---|
| The site answers from outside | `curl -fsS -o /dev/null -w '%{http_code}\n' https://$SITE/api/health` | `200` |
| A demo job runs to the end | `ssh $VM 'sudo systemctl start ewaste-daily-check.service; sudo journalctl -u ewaste-daily-check -n 3 --no-pager'` | `job <id> reached ready in <n> s` |
| Every container is up | `ssh $VM sudo podman ps --format '{{.Names}} {{.Status}}'` | eight names, the `api` line with `(healthy)` |
| No unit failed | `ssh $VM systemctl --failed` | `0 loaded units listed` |
| The hourly check is scheduled | `ssh $VM systemctl list-timers ewaste-daily-check.timer` | a next run within the hour |
| Memory under use | `ssh $VM free -m` | the figure that decides between `t3.xlarge` and `t3.large` |
| In a browser | open `https://$SITE` and run the demo drive | the manual with its 3D model |

Logs: `sudo journalctl -u api -n 100` (also `caddy`, `postgres`, `redis`, `worker-default`, `worker-research`, `worker-modeling`, `worker-housekeeping`).

What the checks do not cover:

- **The hourly check cannot report a dead instance.** It runs on the instance. Step 11 of section 1 is what notices that.
- **A failed check mails nobody in phase 1.** It is in the journal and in `systemctl --failed`. The mail goes out only with `ALERT_TOPIC_ARN`, the `aws` command and an instance role, which are phase 2.
- **"Film your own device" does not work.** Phase 1 has no storage for the video, and the `researcher` and `ideator` stages are stand-ins (`STAGE_STANDINS`), so such a job would fail anyway. What the start screen says about it is the owner's call.

### No object storage: what that changes

The API and the hourly sweep delete a job's stored objects first and the job after. Without a bucket the first step fails, so in phase 1:

- `DELETE /api/jobs/{id}` answers 503. A judge meets it only on "Delete this job" after a failed demo job.
- The sweep deletes nothing and logs one storage error an hour.
- `ewaste-demo-prune` removes demo jobs older than 22 hours from the database instead. It runs before each hourly check. A demo job stores no objects, so its rows are all there is.
- The hourly check does not delete its own job; the prune takes it.

With `S3_BUCKET` in `app.env` (phase 2) the prune stands down by itself and the check deletes its job again.

### When the demo media is recorded

**Today the demo job stores nothing, and phase 1 relies on that.** Once `fixtures/demo/media/` exists, the demo job's first stage puts those files into object storage (`backend/agents/media/run.py`), and on a host without storage every demo job fails. Both scripts refuse such a checkout, and `backend/jobs/tests/test_vm_host.py` fails as a reminder.

Before pushing recorded demo media, give the host storage. Two ways, neither written yet:

- the bucket and the instance role of phase 2, below;
- a local S3-compatible store as one more unit, as `compose.yaml` does with SeaweedFS, plus `S3_ENDPOINT_URL`, `S3_BUCKET`, two dummy keys and one `manage.py ensure_bucket`. It needs nothing from AWS.

## 4. Plan Z

When the images do not build or the phase-1 units do not hold, serve the demo the one way this app has run so far, as `scripts/staging.sh` does: gunicorn from the checkout, every Celery chain inside the request, SQLite, replay, and the built client. On the same instance:

```bash
ssh -t "$VM" "cd e-waste && sudo SITE_HOST=$SITE bash scripts/vm-plan-z.sh"
```

It needs neither of the two images. It installs Python 3.12 and the locked dependencies under `/opt/e-waste`, builds the client in the stock Node image, and starts two units: `ewaste-planz-api.service` (gunicorn on `127.0.0.1:18080`) and `planz-caddy.service` (the stock Caddy image, TLS, the client build). It removes the phase-1 units, which hold the same ports, and leaves their database and images alone. The hourly check runs as `ewaste-planz-check.timer`.

- If the client does not build on the instance either: `(cd web && npm ci && npm run build)` on the laptop, `bash scripts/vm-push.sh "$VM" --with-dist`, and add `USE_PUSHED_DIST=1` before `bash` in the command above.
- Logs: `sudo journalctl -u ewaste-planz-api -n 100`, `sudo journalctl -u planz-caddy -n 100`.
- Back to phase 1: run `scripts/vm-up.sh` again. Both use the same certificate volume, so no new certificate is asked for.

Plan Z has no Postgres, no Redis, no worker and no sweep. The rate limit counts per gunicorn worker. That is enough for the demo job, and for nothing else.

## 5. Roll back

| What went wrong | What to do |
|---|---|
| The last deploy broke the site | `git switch --detach <last good commit>` on the laptop, then the two commands of section 2 again |
| The same, without a rebuild | On the instance, for `app` and for `web`: `sudo podman tag localhost/e-waste-<name>:previous localhost/e-waste-<name>:prod`, then `sudo systemctl restart api worker-default worker-research worker-modeling worker-housekeeping caddy`. `:previous` is the image the last build replaced; it exists from the second build on |
| A migration of the new code does not fit the old code | The database holds only demo jobs. `sudo systemctl stop postgres`, `sudo podman volume rm pgdata`, then `scripts/vm-up.sh` again |
| The workers fail and the API is fine | Add `Environment=CELERY_TASK_ALWAYS_EAGER=1` under `[Container]` in `/etc/containers/systemd/api.container`, then `sudo systemctl daemon-reload`, `sudo systemctl stop worker-default worker-research worker-modeling worker-housekeeping`, `sudo systemctl restart api`. The demo job then runs inside the request. Redis must still run: the rate limit counts there. `scripts/vm-up.sh` undoes it. (Never run.) |
| Phase 1 does not hold at all | Plan Z, section 4 |
| The disk fills up (`df -h /`) | `sudo podman image prune -f` removes the layers of old builds, at the price of a slow next build; `sudo journalctl --vacuum-size=500M` trims the logs |
| The instance hangs | Console: stop, then start. The Elastic IP stays |
| The instance is gone | Launch from the image of step 10 with the same settings, associate the Elastic IP |
| `app.env` was lost | `scripts/vm-up.sh` refuses to guess: it tells you to remove the `pgdata` volume, whose password went with the file |

One unit: `sudo systemctl restart <name>`. A restart of `postgres` or `redis` also restarts the units that require them.

## What was never run

- **No image has been built on a host.** `deploy/containers/Containerfile.app` and `Containerfile.web` built in CI on 2026-12-01 (GitHub's Ubuntu runner, Buildah) and nowhere else. The first `vm-up.sh` is the first build on AlmaLinux with Podman, and the first time a container starts from either image.
- **No unit has started.** Nothing has shown that Quadlet accepts these files, that the containers find each other by name, that SELinux lets them read their volumes, or that the API's health command works.
- **Caddy has never read `deploy/vm/Caddyfile` or `deploy/vm/planz/Caddyfile`**, and no certificate has been issued.
- **The demo job has never run through Postgres, Redis and real workers.** It has run with eager chains and SQLite (staging) and in the tests.
- **The three scripts have never run on a host.** They pass `bash -n`, and a dry run in `backend/jobs/tests/test_vm_host.py` runs `vm-up.sh` and `vm-plan-z.sh` with stand-ins for `dnf`, `podman` and `systemctl`: that covers the order of the steps, the files they write, a second run and a failing step. `shellcheck` was not at hand.
- **Nothing was tried on a phone**, AR included.
- **Not verified:** the name and owner of the AlmaLinux image, its login user, the package names `aardvark-dns` and `python3.12-pip`, and the Route 53 health check.

## Phase 2

Phase 2 serves a job from a judge's own video. It is worth building only once the stand-in stages are real. It is described here and not installed; none of it has run.

What it adds:

- **One S3 bucket and an instance role.** The role allows the S3 actions the backend needs on that bucket (with `s3:PutBucketCORS` and `s3:GetBucketCORS` for `ensure_bucket`), `bedrock:InvokeModel` on Amazon Nova 2 Lite, `ssm:GetParametersByPath` on `arn:aws:ssm:*:*:parameter/app/e-waste/*`, `kms:Decrypt` on the parameter key and `sns:Publish` on the alert topic. Nothing else. The hop limit of 2 from step 4 is what lets the containers reach the role.
- **Secrets from SSM.** In `/etc/systemd/system/ewaste-secrets.service`, `ewaste-secrets check` becomes `ewaste-secrets ssm`, which fills `app.env` from `/app/e-waste/*` at every start and needs the `aws` command on the host. `scripts/vm-up.sh` refuses a host whose `app.env` names a bucket, so it cannot undo this by accident.
- **A live model.** `Environment=LLM_PROVIDER=replay` becomes `nova` in the five app units. The account can call Nova 2 Lite today and cannot call Claude (`docs/deployment.md`, "Before the first Claude call on Bedrock").
- **Blender.** Build `localhost/e-waste-blender:prod` from `deploy/containers/Containerfile.blender` on the host, enable `podman.socket`, and install `deploy/vm/phase2/worker-modeling.container` over the phase-1 unit. The podman runner has only been tested against a fake socket.
- **The bucket's CORS rule:** `sudo podman run --rm --network systemd-ewaste --env-file /etc/e-waste/app.env localhost/e-waste-app:prod python manage.py ensure_bucket`.

Parameters in SSM, each under `/app/e-waste/<NAME>`, a `SecureString` when it is a secret, single-line:

| Name | Value |
|---|---|
| `DJANGO_SECRET_KEY` | the one in the phase-1 `app.env` (secret) |
| `DJANGO_DEBUG` | `0` |
| `DJANGO_ALLOWED_HOSTS` | `<SITE_HOST>,127.0.0.1,localhost` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | the ones in the phase-1 `app.env`: Postgres reads them only when it first creates its volume (the password is a secret) |
| `DATABASE_URL` | `postgres://<POSTGRES_USER>:<POSTGRES_PASSWORD>@postgres:5432/<POSTGRES_DB>` (secret) |
| `REDIS_URL` | `redis://redis:6379/0` |
| `SITE_HOST` | the public host name |
| `S3_BUCKET` | the bucket |
| `AWS_REGION` | `us-west-2` |
| `IFIXIT_API_KEY`, `TAVILY_API_KEY` | the keys (secrets) |
| `UPLOAD_CORS_ORIGINS` | optional: origins for the bucket's CORS rule, instead of `https://<SITE_HOST>` |
| `ALERT_TOPIC_ARN` | the SNS topic that gets a failed check's text |

Leave out `AWS_EC2_METADATA_DISABLED` (phase 1 sets it; with a role it would hide the role), `S3_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` (the role supplies credentials), and `LLM_PROVIDER` (the units set it).

**Images from a registry are not planned.** CI (`.github/workflows/images.yml`) builds the images and pushes them only when the repository has the `QUAY_ORG` variable and its two secrets, which it does not; no image was ever pushed and `quay.io/ORG` is a placeholder. With a registry, the units would name those images and carry `AutoUpdate=registry`, `podman-auto-update.timer` would follow them, and `deploy/vm/phase2/ewaste-blender-pull.timer` would pull the Blender image, which no unit runs.

## Files

| Source | Installed to | What it is |
|---|---|---|
| `scripts/vm-push.sh` | runs on the laptop | copies the checkout to the instance |
| `scripts/vm-up.sh`, `scripts/vm-lib.sh` | run on the instance | phase 1, start to finish |
| `scripts/vm-plan-z.sh` | runs on the instance | Plan Z |
| `deploy/vm/quadlet/*` | `/etc/containers/systemd/` | phase 1: eight containers and their network. `systemctl daemon-reload` turns each `.container` into a `.service` |
| `deploy/vm/systemd/*` | `/etc/systemd/system/` | phase 1: the check of `app.env`, and the hourly check with its timer |
| `deploy/vm/Caddyfile` | `/etc/e-waste/Caddyfile` | mounted over the web image's own Caddyfile; adds TLS for `SITE_HOST` |
| `deploy/vm/ewaste-secrets` | `/usr/local/libexec/` | `check` (phase 1) or `ssm` (phase 2) |
| `deploy/vm/ewaste-daily-check` | `/usr/local/libexec/` | drives one demo job against the public URL |
| `deploy/vm/ewaste-demo-prune` | `/usr/local/libexec/` | removes old demo jobs where there is no bucket |
| `deploy/vm/containerignore` | passed to `podman build` | keeps local environments and databases out of the images |
| `deploy/vm/planz/*` | `/etc/systemd/system/`, `/etc/containers/systemd/`, `/etc/e-waste/planz.Caddyfile` | Plan Z's units and Caddyfile |
| `deploy/vm/phase2/*` | not installed | the modeling worker with the podman runner, and the Blender image pull |

The Quadlet generator reads only `/etc/containers/systemd/` and ignores `.service` files there, so the plain units live apart from the Quadlet files. A Quadlet unit cannot be enabled or disabled: its `[Install]` section starts it at boot, and removing the file is what turns it off.
