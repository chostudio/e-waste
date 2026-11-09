# Judges' VM

One EC2 `t3.large` (x86-64, 8 GiB) on AlmaLinux 9, about $127 for 4 December 2026 to 29 January 2027. Podman Quadlet runs every service as a systemd unit; Caddy terminates TLS. Secrets come from SSM Parameter Store through the instance role, so the VM holds no AWS keys.

## Install

```bash
sudo dnf install -y podman caddy awscli
sudo mkdir -p /etc/e-waste /srv/client /etc/containers/systemd
sudo cp deploy/vm/quadlet/* /etc/containers/systemd/
sudo cp deploy/vm/ewaste-secrets /usr/local/libexec/ewaste-secrets && sudo chmod 755 /usr/local/libexec/ewaste-secrets
sudo cp deploy/vm/Caddyfile /etc/e-waste/Caddyfile
sudo systemctl daemon-reload
sudo systemctl enable --now ewaste-secrets.service postgres.service redis.service api.service \
  worker-default.service worker-research.service worker-modeling.service caddy.service
sudo systemctl enable --now podman-auto-update.timer
```

The web client build goes to `/srv/client` (`npm run build` in `web/`, then copy `dist/`).

## Instance role

Allow `ssm:GetParametersByPath` on `arn:aws:ssm:*:*:parameter/app/e-waste/*`, `kms:Decrypt` on the parameter key, and the S3 and Bedrock permissions the backend needs. Nothing else.

## Daily check

A cron entry runs the demo job in replay mode against the public URL and mails on failure, so a dead VM is noticed before a judge does.
