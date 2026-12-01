#!/usr/bin/env bash
# Shared by scripts/vm-up.sh (phase 1) and scripts/vm-plan-z.sh (Plan Z), which run on the judges' host as root.
# Sourced, not run. Nothing here calls AWS, and nothing prints a secret: never turn on command tracing in these
# scripts, because a trace would print the secrets they write.
set -euo pipefail

# Empty on the host. The dry run in backend/jobs/tests/test_vm_host.py sets it, so that every file these scripts
# write lands under a temporary folder while stand-ins take the place of dnf, podman and systemctl.
root="${EWASTE_ROOT:-}"
etc_dir=$root/etc/e-waste
quadlet_dir=$root/etc/containers/systemd
unit_dir=$root/etc/systemd/system
libexec_dir=$root/usr/local/libexec

# The two ways to run the site hold the same ports, so each script removes the other's units first.
phase1_quadlet="api caddy postgres redis worker-default worker-housekeeping worker-modeling worker-research"
planz_units="ewaste-planz-check.timer ewaste-planz-check.service ewaste-planz-api.service"

say() { printf '\n== %s\n' "$*"; }
die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

# preflight <repo root>: stop before anything is installed when this is the wrong machine or the wrong checkout.
preflight() {
  [ "$(id -u)" = 0 ] || die "run this with sudo: it installs packages and systemd units"
  [ "$(uname -m)" = x86_64 ] || die "this host is $(uname -m); the images and the pinned ffmpeg are x86-64"
  # shellcheck disable=SC1091
  . "$root/etc/os-release"
  case "${ID:-}:${VERSION_ID:-}" in
    almalinux:9* | rhel:9* | rocky:9*) ;;
    *) die "this script was written for AlmaLinux 9, found ${PRETTY_NAME:-an unknown system}" ;;
  esac
  [ -f "$1/backend/manage.py" ] || die "$1 is not a checkout of this repository"
  # The demo job stores this folder's files in object storage (backend/agents/media/run.py), and a host set up
  # by these scripts has none: every demo job would fail at its first stage.
  if [ -d "$1/fixtures/demo/media" ]; then
    die "fixtures/demo/media exists, so the demo job now needs object storage. See deploy/vm/README.md, 'When the demo media is recorded'."
  fi
}

# site_host <env file>: SITE_HOST from the caller's environment, else the one a previous run wrote.
site_host() {
  local host="${SITE_HOST:-}"
  [ -n "$host" ] || host=$(kept "$1" SITE_HOST)
  [ -n "$host" ] || die "set SITE_HOST: sudo SITE_HOST=<the public host name> bash $0"
  printf '%s' "$host" | grep -Eq '^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$' \
    || die "SITE_HOST must be a lower-case host name with a dot, such as demo.example.org"
  printf '%s' "$host"
}

# kept <env file> <NAME>: the value a previous run stored, or nothing. Used to keep secrets across runs: Postgres
# takes its password only when it first creates its volume.
kept() {
  if [ -f "$1" ]; then
    sed -n "s/^$2=//p" "$1" | head -n 1
  fi
}

# 64 hex characters: safe in a URL, in a systemd EnvironmentFile and in Podman's --env-file alike.
random_hex() { head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'; }

# write_private <file>: standard input becomes <file>, mode 0600, replaced in one step.
write_private() {
  (
    umask 077
    mkdir -p "$(dirname "$1")"
    local tmp
    tmp=$(mktemp "$1.XXXXXX")
    cat > "$tmp"
    mv -f "$tmp" "$1"
  )
}

# Ports 80 and 443 on the host firewall. The AlmaLinux cloud image normally runs none; the security group is
# the firewall that counts.
open_firewall() {
  if systemctl is-active --quiet firewalld; then
    firewall-cmd --quiet --permanent --add-service=http --add-service=https
    firewall-cmd --quiet --reload
  fi
}

# Label what was just installed, so systemd may run it. Does nothing where SELinux tools are absent.
relabel() {
  if command -v restorecon > /dev/null; then
    restorecon -R "$@"
  fi
}

remove_phase1() {
  local name
  systemctl disable --now ewaste-daily-check.timer 2> /dev/null || true
  for name in $phase1_quadlet; do
    systemctl stop "$name.service" 2> /dev/null || true
    rm -f "$quadlet_dir/$name.container"
  done
  # Last, because stopping it would stop every unit that requires it in an order of systemd's choosing.
  systemctl disable --now ewaste-secrets.service 2> /dev/null || true
  systemctl daemon-reload
}

remove_planz() {
  local name
  for name in $planz_units; do
    systemctl disable --now "$name" 2> /dev/null || true
    rm -f "$unit_dir/$name"
  done
  systemctl stop planz-caddy.service 2> /dev/null || true
  rm -f "$quadlet_dir/planz-caddy.container"
  systemctl daemon-reload
}

# quadlet_ready <unit>...: after daemon-reload, each Quadlet file must have become a service. When one has not,
# show what the generator says about it.
quadlet_ready() {
  local name
  for name in "$@"; do
    if ! systemctl cat "$name" > /dev/null 2>&1; then
      /usr/lib/systemd/system-generators/podman-system-generator --dryrun 2>&1 | tail -n 20 >&2 || true
      die "Quadlet made no $name from $quadlet_dir"
    fi
  done
}

# wait_for <what> <tries> <command...>: run the command every 3 seconds until it succeeds.
wait_for() {
  local what=$1 tries=$2 n=0
  shift 2
  until "$@" > /dev/null 2>&1; do
    n=$((n + 1))
    [ "$n" -lt "$tries" ] || return 1
    sleep 3
  done
  echo "ok: $what"
}

# public_check <host> <check unit> <check timer> <caddy unit>: the site from outside, then one demo job, then
# the hourly timer. The certificate needs the DNS record and ports 80 and 443, so this is where a missing
# console step shows.
public_check() {
  say "Waiting for https://$1/api/health (Caddy asks for the certificate on first start)"
  if ! wait_for "https://$1/api/health answers" 60 curl -fsS --max-time 10 -o /dev/null "https://$1/api/health"; then
    journalctl -u "$4" -n 30 --no-pager >&2 || true
    die "https://$1/api/health did not answer in time. Check that the DNS record of $1 points at this host and that the security group opens 80 and 443, then run this script again."
  fi
  say "Running the recorded demo job once ($2)"
  if ! systemctl start "$2"; then
    journalctl -u "$2" -n 30 --no-pager >&2 || true
    die "the demo job did not reach ready; the lines above say where it stopped"
  fi
  journalctl -u "$2" -n 3 --no-pager || true
  systemctl enable --now "$3"
}
