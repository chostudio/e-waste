"""The judges' host files (deploy/vm/, scripts/vm-*.sh), checked without a host.

No image has been built and no unit has started anywhere, so these tests are what holds the files together
until then: the phase-1 units name only what phase 1 installs, the two scripts on the host that carry logic
(the hourly check and the demo prune) do what deploy/vm/README.md says, and the shell scripts parse.
"""

import importlib.machinery
import importlib.util
import os
import re
import stat
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.utils import timezone

from jobs.models import Job

ROOT = Path(settings.DATA_ROOT)
VM = ROOT / "deploy" / "vm"


# --- The hourly check (deploy/vm/ewaste-daily-check) ---


def load_check():
    loader = importlib.machinery.SourceFileLoader("ewaste_daily_check", str(VM / "ewaste-daily-check"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class FakeSite:
    """The API as the check sees it: a demo job that pauses twice and then is ready."""

    def __init__(self, failure: type[Exception], delete_status: int = 204) -> None:
        self.calls: list[tuple[str, str]] = []
        self.failure = failure
        self.delete_status = delete_status
        self.answered = 0
        self.inputs = [{"endpoint": "/confirm", "body": {"candidate_index": 0}}, {"endpoint": "/choose"}]

    def __call__(self, method: str, url: str, body=None):
        path = url.removeprefix("https://site.test/api/jobs")
        self.calls.append((method, path))
        if (method, path) == ("POST", "/demo"):
            return {"id": "j1"}
        if method == "DELETE":
            if self.delete_status != 204:
                raise self.failure(f"DELETE {url}: HTTP {self.delete_status}")
            return {}
        if method == "POST":
            assert path == "/j1" + self.inputs[self.answered]["endpoint"]
            self.answered += 1
            return {}
        pauses = ["awaiting_product_confirm", "awaiting_build_choice", "ready"]
        return {"status": pauses[self.answered], "recorded_inputs": self.inputs}


@pytest.fixture
def check(monkeypatch):
    module = load_check()
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    return module


def drive(check, monkeypatch, delete_status: int = 204) -> tuple[FakeSite, str]:
    site = FakeSite(check.CheckFailed, delete_status)
    monkeypatch.setattr(check, "call", site)
    return site, check.run("https://site.test")


def test_with_a_bucket_the_check_deletes_its_job_and_fails_when_it_cannot(check, monkeypatch):
    monkeypatch.setenv("S3_BUCKET", "some-bucket")
    site, message = drive(check, monkeypatch)
    assert "reached ready" in message
    assert site.calls[-1] == ("DELETE", "/j1")

    with pytest.raises(check.CheckFailed, match="HTTP 503"):
        drive(check, monkeypatch, delete_status=503)


def test_without_a_bucket_the_check_leaves_its_job_to_the_prune(check, monkeypatch):
    """Phase 1 and Plan Z: DELETE would answer 503 there, and a healthy site must not fail its check."""
    monkeypatch.delenv("S3_BUCKET", raising=False)
    site, message = drive(check, monkeypatch, delete_status=503)
    assert "reached ready" in message and "ewaste-demo-prune" in message
    assert [method for method, _ in site.calls if method == "DELETE"] == []
    assert site.answered == 2


# --- The demo prune (deploy/vm/ewaste-demo-prune) ---


def found(pattern: str, text: str, flags: int = 0) -> str:
    """The first group of `pattern` in `text`; the test fails when it is not there."""
    match = re.search(pattern, text, flags)
    assert match is not None, pattern
    return match.group(1)


def prune_code() -> str:
    """The Python the script hands to `manage.py shell -c`."""
    return found(r"^code='\n(.*?)^'$", (VM / "ewaste-demo-prune").read_text(), re.DOTALL | re.MULTILINE)


def aged(hours: float, *, replay: bool) -> Job:
    job = Job.objects.create(replay=replay)
    Job.objects.filter(pk=job.pk).update(created_at=timezone.now() - timedelta(hours=hours))
    return job


@pytest.mark.django_db
def test_the_prune_deletes_only_demo_jobs_past_22_hours(capsys):
    old_demo = aged(23, replay=True)
    fresh_demo = aged(21, replay=True)
    old_upload = aged(48, replay=False)
    exec(compile(prune_code(), "ewaste-demo-prune", "exec"), {})
    assert set(Job.objects.values_list("pk", flat=True)) == {fresh_demo.pk, old_upload.pk}
    assert old_demo.pk not in set(Job.objects.values_list("pk", flat=True))
    assert capsys.readouterr().out == "demo jobs pruned: 1\n"


@pytest.mark.django_db
def test_the_prune_keeps_a_failed_demo_job_for_inspection():
    failed = aged(40, replay=True)
    Job.objects.filter(pk=failed.pk).update(status="failed")
    exec(compile(prune_code(), "ewaste-demo-prune", "exec"), {})
    assert set(Job.objects.values_list("pk", flat=True)) == {failed.pk}


def test_the_prune_stands_down_where_the_sweep_works():
    """With a bucket the sweep deletes demo jobs and their objects; the prune must not run beside it."""
    done = subprocess.run(
        ["bash", str(VM / "ewaste-demo-prune"), "container"],
        env={"PATH": os.environ["PATH"], "S3_BUCKET": "some-bucket"},
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0 and "nothing to prune" in done.stdout


# --- The environment file check (deploy/vm/ewaste-secrets check) ---

GOOD_ENV = (
    "DJANGO_SECRET_KEY=k\nPOSTGRES_DB=d\nPOSTGRES_USER=u\nPOSTGRES_PASSWORD=p\n"
    "DATABASE_URL=postgres://u:p@postgres:5432/d\nREDIS_URL=redis://redis:6379/0\nSITE_HOST=site.test\n"
)


def secrets_check(env_file: Path) -> subprocess.CompletedProcess:
    env = {"PATH": os.environ["PATH"], "EWASTE_ENV_FILE": str(env_file)}
    return subprocess.run(
        ["bash", str(VM / "ewaste-secrets"), "check"], env=env, capture_output=True, text=True
    )


def test_the_secrets_check_passes_a_private_complete_file(tmp_path):
    env_file = tmp_path / "app.env"
    env_file.write_text(GOOD_ENV)
    env_file.chmod(0o600)
    assert secrets_check(env_file).returncode == 0


@pytest.mark.parametrize(
    ("content", "mode", "says"),
    [
        (None, 0o600, "is missing"),
        (GOOD_ENV, 0o644, "mode 0600"),
        (GOOD_ENV.replace("POSTGRES_PASSWORD=p\n", "POSTGRES_PASSWORD=\n"), 0o600, "POSTGRES_PASSWORD"),
        (GOOD_ENV.replace("SITE_HOST=site.test\n", ""), 0o600, "SITE_HOST"),
    ],
)
def test_the_secrets_check_names_what_is_wrong_and_prints_no_value(tmp_path, content, mode, says):
    env_file = tmp_path / "app.env"
    if content is not None:
        env_file.write_text(content.replace("DJANGO_SECRET_KEY=k", "DJANGO_SECRET_KEY=do-not-print-me"))
        env_file.chmod(mode)
    done = secrets_check(env_file)
    assert done.returncode == 1
    assert says in done.stderr
    assert "do-not-print-me" not in done.stdout + done.stderr


# --- The unit files ---


def unit(path: Path) -> dict[str, list[tuple[str, str]]]:
    """A unit file as {section: [(key, value)]}. Keys repeat (Environment=, Volume=), so no configparser."""
    sections: dict[str, list[tuple[str, str]]] = {}
    current: list[tuple[str, str]] = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            current = sections.setdefault(line.strip("[]"), [])
        else:
            key, _, value = line.partition("=")
            current.append((key, value))
    return sections


def values(sections: dict[str, list[tuple[str, str]]], section: str, key: str) -> list[str]:
    return [value for name, value in sections.get(section, []) if name == key]


def settings_lines(path: Path) -> str:
    """Every line of a unit that is a setting, not a comment."""
    return "\n".join(f"{key}={value}" for pairs in unit(path).values() for key, value in pairs)


QUADLET = sorted((VM / "quadlet").iterdir())
SYSTEMD = sorted((VM / "systemd").iterdir())
CONTAINERS = [path for path in QUADLET if path.suffix == ".container"]
APP_UNITS = ["api", "worker-default", "worker-research", "worker-modeling", "worker-housekeeping"]
# What a phase-1 host has: each Quadlet .container as <name>.service, and the plain units.
INSTALLED = {f"{path.stem}.service" for path in CONTAINERS} | {path.name for path in SYSTEMD}


def test_phase_1_has_exactly_these_units():
    assert [path.name for path in QUADLET] == [
        "api.container",
        "caddy.container",
        "ewaste.network",
        "postgres.container",
        "redis.container",
        "worker-default.container",
        "worker-housekeeping.container",
        "worker-modeling.container",
        "worker-research.container",
    ]
    assert [path.name for path in SYSTEMD] == [
        "ewaste-daily-check.service",
        "ewaste-daily-check.timer",
        "ewaste-secrets.service",
    ]


@pytest.mark.parametrize("path", QUADLET + SYSTEMD, ids=lambda path: path.name)
def test_no_phase_1_unit_needs_a_registry_a_bucket_a_model_or_blender(path):
    """Phase 1 is the demo job alone. Comments may point at phase 2; a setting may not."""
    text = settings_lines(path)
    for word in ("quay.io", "AutoUpdate", "bedrock", "nova", "S3_", "ssm", "podman.sock", "BLENDER_IMAGE"):
        assert word not in text, f"{path.name} sets something with {word!r}"


@pytest.mark.parametrize("name", APP_UNITS)
def test_every_app_unit_runs_the_local_image_in_replay(name):
    sections = unit(VM / "quadlet" / f"{name}.container")
    assert values(sections, "Container", "Image") == ["localhost/e-waste-app:prod"]
    assert "LLM_PROVIDER=replay" in values(sections, "Container", "Environment")
    assert values(sections, "Container", "EnvironmentFile") == ["/etc/e-waste/app.env"]
    assert values(sections, "Service", "Restart") == ["always"]


def test_the_images_are_the_two_built_on_the_host_and_the_two_stock_ones():
    images = {path.stem: values(unit(path), "Container", "Image") for path in CONTAINERS}
    assert {name: image for name, image in images.items() if name not in APP_UNITS} == {
        "caddy": ["localhost/e-waste-web:prod"],
        "postgres": ["docker.io/library/postgres:17"],
        "redis": ["docker.io/library/redis:7"],
    }
    built = (ROOT / "scripts" / "vm-up.sh").read_text()
    assert "localhost/e-waste-app:prod" in built and "localhost/e-waste-web:prod" in built


def test_the_modeling_worker_has_no_runner_in_phase_1():
    sections = unit(VM / "quadlet" / "worker-modeling.container")
    assert "BLENDER_RUNNER=none" in values(sections, "Container", "Environment")
    assert values(sections, "Container", "Volume") == []


def test_each_queue_has_one_worker_and_only_housekeeping_runs_beat():
    commands = {
        path.stem: values(unit(path), "Container", "Exec")[0] for path in CONTAINERS if "worker" in path.stem
    }
    queues = {name: found(r"-Q (\S+)", command) for name, command in commands.items()}
    names = ("default", "research", "modeling", "housekeeping")
    assert queues == {f"worker-{queue}": queue for queue in names}
    assert settings.CELERY_TASK_DEFAULT_QUEUE in queues.values()
    assert {route["queue"] for route in settings.CELERY_TASK_ROUTES.values()} <= set(queues.values())
    assert [name for name, command in commands.items() if " -B" in command] == ["worker-housekeeping"]


@pytest.mark.parametrize("path", QUADLET + SYSTEMD, ids=lambda path: path.name)
def test_every_unit_a_unit_waits_for_is_installed_in_phase_1(path):
    sections = unit(path)
    named = " ".join(values(sections, "Unit", "Requires") + values(sections, "Unit", "After")).split()
    assert [name for name in named if not name.endswith(".target") and name not in INSTALLED] == []


def test_every_container_is_on_the_one_network_and_starts_at_boot():
    assert (VM / "quadlet" / "ewaste.network").is_file()
    for path in CONTAINERS:
        sections = unit(path)
        assert values(sections, "Container", "Network") == ["ewaste.network"], path.name
        assert values(sections, "Install", "WantedBy") == ["multi-user.target"], path.name
        assert values(sections, "Container", "ContainerName") == [path.stem], path.name


def test_the_check_runs_hourly_and_every_script_a_unit_starts_is_installed():
    timer = unit(VM / "systemd" / "ewaste-daily-check.timer")
    assert values(timer, "Timer", "OnCalendar") == ["hourly"]
    up = (ROOT / "scripts" / "vm-up.sh").read_text()
    planz = (ROOT / "scripts" / "vm-plan-z.sh").read_text()
    for path, script in [(p, up) for p in SYSTEMD] + [(p, planz) for p in sorted((VM / "planz").iterdir())]:
        sections = unit(path) if path.suffix in (".service", ".container") else {}
        for key in ("ExecStart", "ExecStartPre"):
            for command in values(sections, "Service", key):
                program = command.lstrip("-").split()[0]
                if not program.startswith("/usr/local/libexec/"):
                    continue
                source = VM / Path(program).name
                assert source.stat().st_mode & stat.S_IXUSR, f"{source.name} is not executable"
                assert f"deploy/vm/{source.name}" in script, f"{source.name} is not installed for {path.name}"


def test_caddy_reaches_the_api_where_the_api_listens():
    caddyfile = (VM / "Caddyfile").read_text()
    containerfile = (ROOT / "deploy" / "containers" / "Containerfile.app").read_text()
    assert "reverse_proxy api:8080" in caddyfile and '"0.0.0.0:8080"' in containerfile
    assert "{$SITE_HOST} {" in caddyfile
    caddy = unit(VM / "quadlet" / "caddy.container")
    inside = {port.split(":")[0]: port.split(":")[1] for port in values(caddy, "Container", "PublishPort")}
    assert f"http_port {inside['80']}" in caddyfile and f"https_port {inside['443']}" in caddyfile
    assert "/etc/e-waste/Caddyfile:/etc/caddy/Caddyfile:ro,Z" in values(caddy, "Container", "Volume")


# --- Plan Z ---


def test_plan_z_runs_what_staging_runs_behind_the_pinned_caddy():
    api = unit(VM / "planz" / "ewaste-planz-api.service")
    command = values(api, "Service", "ExecStart")[0]
    staging = (ROOT / "scripts" / "staging.sh").read_text()
    for flag in ("config.wsgi", "--workers 2", "--timeout 60"):
        assert flag in command and flag in staging
    port = found(r"--bind 127\.0\.0\.1:(\d+)", command)
    assert f"reverse_proxy 127.0.0.1:{port}" in (VM / "planz" / "Caddyfile").read_text()

    script = (ROOT / "scripts" / "vm-plan-z.sh").read_text()
    for setting in ("CELERY_TASK_ALWAYS_EAGER=1", "LLM_PROVIDER=replay", "DATABASE_URL=sqlite:///"):
        assert setting in script and setting.split("=")[0] in staging

    web = (ROOT / "deploy" / "containers" / "Containerfile.web").read_text()
    digest = found(r"caddy:[\d.]+@(sha256:[0-9a-f]{64})", web)
    caddy = unit(VM / "planz" / "planz-caddy.container")
    assert values(caddy, "Container", "Image") == [f"docker.io/library/caddy@{digest}"]
    node = found(r"FROM (\S+nodejs\S+) AS build", web)
    assert node in script

    app = (ROOT / "deploy" / "containers" / "Containerfile.app").read_text()
    uv_version = found(r"astral-sh/uv:([\d.]+)@", app)
    assert f"uv=={uv_version}" in script


def test_both_caddies_keep_their_certificates_in_the_same_volume():
    phase_1 = values(unit(VM / "quadlet" / "caddy.container"), "Container", "Volume")
    plan_z = values(unit(VM / "planz" / "planz-caddy.container"), "Container", "Volume")
    assert "caddy-data:/data:U" in phase_1 and "caddy-data:/data" in plan_z


# --- The shell scripts ---

SHELL = sorted((ROOT / "scripts").glob("vm-*.sh")) + [VM / "ewaste-secrets", VM / "ewaste-demo-prune"]


def test_the_host_scripts_are_all_here():
    assert [path.name for path in SHELL[:-2]] == [
        "vm-lib.sh",
        "vm-live.sh",
        "vm-plan-z.sh",
        "vm-push.sh",
        "vm-up.sh",
    ]


@pytest.mark.parametrize("path", SHELL, ids=lambda path: path.name)
def test_a_shell_script_parses_and_stops_on_the_first_error(path):
    assert subprocess.run(["bash", "-n", str(path)], capture_output=True).returncode == 0
    text = path.read_text()
    assert "set -euo pipefail" in text
    assert "set -x" not in text and "xtrace" not in text, "a trace would print the secrets"


@pytest.mark.parametrize("name", ["vm-up.sh", "vm-live.sh", "vm-plan-z.sh", "vm-push.sh"])
def test_every_repository_path_a_script_names_exists(name):
    text = (ROOT / "scripts" / name).read_text()
    named = set(re.findall(r"\b(?:deploy|scripts|fixtures|backend|web|schemas|templates)/[\w./-]*\w", text))
    assert named, name
    # Build products, which a clean checkout does not have.
    absent = {"web/dist", "web/dist/index.html", "backend/staticfiles"}
    assert [path for path in sorted(named - absent) if not (ROOT / path).exists()] == []


def test_the_demo_job_still_stores_nothing_so_a_host_without_a_bucket_can_serve_it():
    """A tripwire. Once fixtures/demo/media/ exists, the demo job's media stage puts its files in object
    storage (agents/media/run.py), and the phase-1 host and Plan Z have none: every demo job would fail there.
    Both scripts refuse such a checkout. deploy/vm/README.md, "When the demo media is recorded", says what
    the host needs first; change this test together with the host."""
    assert not (ROOT / "fixtures" / "demo" / "media").exists()
    assert 'if [ -d "$1/fixtures/demo/media" ]' in (ROOT / "scripts" / "vm-lib.sh").read_text()


def test_no_script_calls_a_cloud_api():
    for path in sorted((ROOT / "scripts").glob("vm-*.sh")):
        assert not re.search(r"^\s*(sudo\s+)?aws\s", path.read_text(), re.MULTILINE), path.name


# --- A dry run of the two host scripts ---
#
# The scripts run for real, with EWASTE_ROOT pointing every path they write at a temporary folder. Stand-ins
# on PATH take the place of the programs that would change a machine: each one writes its command line to a
# log and succeeds, apart from the few answers below that steer the scripts. This checks the order of the
# steps, what lands on disk and what happens on a failure and on a second run. It cannot check that Podman,
# systemd or Caddy accept what they are given.

STAND_IN = r"""#!/bin/bash
name=$(basename "$0")
echo "$name $*" >> "$STUB_LOG"
if [ -n "${STUB_FAIL:-}" ]; then
  case "$name $*" in *"$STUB_FAIL"*) exit 1 ;; esac
fi
image_file() { echo "$STUB_STATE/image-$(echo "$1" | tr '/:' '__')"; }
case "$name $*" in
  "id -u") echo 0 ;;
  "id ewaste") exit 1 ;;
  "uname -m") echo "${STUB_ARCH:-x86_64}" ;;
  "systemctl is-active --quiet firewalld") exit 1 ;;
  "systemctl start postgres.service redis.service") touch "$STUB_STATE/pgdata" ;;
  "podman volume exists pgdata") [ -e "$STUB_STATE/pgdata" ] ;;
  "podman image exists "*) exit 1 ;;
  "podman image inspect "*) cat "$(image_file "${@: -1}")" 2> /dev/null ;;
  "podman build "*)
    # Every build makes a new image, as a build after a push does.
    while [ "$1" != -t ]; do shift; done
    echo "$2 build $(grep -c . "$STUB_STATE/builds" 2> /dev/null)" > "$(image_file "$2")"
    echo "$2" >> "$STUB_STATE/builds"
    ;;
  "rsync "*) mkdir -p "${@: -1}" ;;
  "python3.12 -m venv "*)
    mkdir -p "$3/bin"
    ln -sf "$0" "$3/bin/pip"
    ln -sf "$0" "$3/bin/uv"
    ;;
  "install "*)
    args=()
    while [ $# -gt 0 ]; do
      case "$1" in -o | -g) shift ;; *) args+=("$1") ;; esac
      shift
    done
    exec /usr/bin/install "${args[@]}"
    ;;
esac
"""
STAND_INS = (
    "id uname dnf podman systemctl curl journalctl free restorecon useradd runuser rsync python3.12 install"
)


class DryHost:
    def __init__(self, folder: Path) -> None:
        self.root = folder / "root"
        self.log_file = folder / "log"
        self.state = folder / "state"
        self.stubs = folder / "stand-ins"
        for made in (self.root / "etc", self.state, self.stubs):
            made.mkdir(parents=True)
        (self.root / "etc" / "os-release").write_text('ID="almalinux"\nVERSION_ID="9.6"\n')
        stand_in = self.stubs / "stand-in"
        stand_in.write_text(STAND_IN)
        stand_in.chmod(0o755)
        for name in STAND_INS.split():
            (self.stubs / name).symlink_to(stand_in)

    def run(self, script: str, **extra: str) -> subprocess.CompletedProcess:
        self.log_file.write_text("")
        env = {
            "PATH": f"{self.stubs}:/usr/bin:/bin",
            "EWASTE_ROOT": str(self.root),
            "STUB_LOG": str(self.log_file),
            "STUB_STATE": str(self.state),
            **extra,
        }
        command = ["bash", str(ROOT / "scripts" / script)]
        return subprocess.run(command, env=env, capture_output=True, text=True)

    def log(self) -> list[str]:
        return self.log_file.read_text().splitlines()

    def step(self, pattern: str) -> int:
        """Where in the log the first command that matches `pattern` is."""
        hits = [index for index, line in enumerate(self.log()) if re.search(pattern, line)]
        assert hits, f"no command matches {pattern!r}"
        return hits[0]

    def env_file(self, name: str) -> dict[str, str]:
        lines = (self.root / "etc" / "e-waste" / name).read_text().splitlines()
        return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


@pytest.fixture
def host(tmp_path) -> DryHost:
    return DryHost(tmp_path)


UP_STEPS = [
    r"^dnf install .*podman",
    r"^podman build .*Containerfile\.app -t localhost/e-waste-app:prod .*FFMPEG_URL=https://.*FFMPEG_SHA256=\w{64}",
    r"^podman build .*Containerfile\.web -t localhost/e-waste-web:prod",
    r"^podman run .*localhost/e-waste-web:prod caddy validate",
    r"^systemctl daemon-reload",
    r"^systemctl enable --now ewaste-secrets\.service",
    r"^podman pull -q docker\.io/library/postgres:17",
    r"^systemctl start postgres\.service redis\.service",
    r"^podman exec postgres pg_isready",
    r"^podman run .*--env-file \S+/etc/e-waste/app\.env localhost/e-waste-app:prod python manage\.py migrate",
    r"^systemctl restart api\.service worker-default\.service .*caddy\.service",
    r"^podman exec api curl .*/api/health",
    r"^curl .*https://demo\.example\.org/api/health",
    r"^systemctl start ewaste-daily-check\.service",
    r"^systemctl enable --now ewaste-daily-check\.timer",
]


def test_vm_up_takes_a_fresh_host_to_a_checked_site_in_order(host):
    done = host.run("vm-up.sh", SITE_HOST="demo.example.org")
    assert done.returncode == 0, done.stderr
    places = [host.step(pattern) for pattern in UP_STEPS]
    assert places == sorted(places)
    assert not [line for line in host.log() if line.startswith(("aws ", "podman push", "podman login"))]

    written = host.root / "etc" / "e-waste" / "app.env"
    assert stat.S_IMODE(written.stat().st_mode) == 0o600
    env = host.env_file("app.env")
    assert env["SITE_HOST"] == "demo.example.org"
    assert env["DJANGO_ALLOWED_HOSTS"] == "demo.example.org,127.0.0.1,localhost"
    assert env["DJANGO_DEBUG"] == "0"
    secret, password = env["DJANGO_SECRET_KEY"], env["POSTGRES_PASSWORD"]
    assert re.fullmatch(r"[0-9a-f]{64}", secret) and re.fullmatch(r"[0-9a-f]{64}", password)
    assert secret != password
    assert env["DATABASE_URL"] == f"postgres://ewaste:{password}@postgres:5432/ewaste"
    assert not [name for name in env if name.startswith(("S3_", "LLM_", "BLENDER_", "ALERT_"))]
    for shown in (done.stdout, done.stderr, host.log_file.read_text()):
        assert secret not in shown and password not in shown

    quadlet = sorted(path.name for path in (host.root / "etc" / "containers" / "systemd").iterdir())
    assert quadlet == [path.name for path in QUADLET]
    units = sorted(path.name for path in (host.root / "etc" / "systemd" / "system").iterdir())
    assert units == [path.name for path in SYSTEMD]
    libexec = host.root / "usr" / "local" / "libexec"
    assert sorted(path.name for path in libexec.iterdir()) == [
        "ewaste-daily-check",
        "ewaste-demo-prune",
        "ewaste-secrets",
    ]
    assert (host.root / "etc" / "e-waste" / "Caddyfile").read_text() == (VM / "Caddyfile").read_text()


def test_vm_up_a_second_time_keeps_the_secrets_and_the_image_it_replaces(host):
    assert host.run("vm-up.sh", SITE_HOST="demo.example.org").returncode == 0
    first = host.env_file("app.env")
    assert not [line for line in host.log() if line.startswith("podman tag")]

    # No SITE_HOST this time: the script takes the one it wrote.
    again = host.run("vm-up.sh")
    assert again.returncode == 0, again.stderr
    assert host.env_file("app.env") == first
    tags = [line for line in host.log() if line.startswith("podman tag")]
    assert [line.split()[-1] for line in tags] == [
        "localhost/e-waste-app:previous",
        "localhost/e-waste-web:previous",
    ]
    assert host.step(r"^podman run .*manage\.py migrate") < host.step(r"^systemctl restart api\.service")

    moved = host.run("vm-up.sh", SITE_HOST="other.example.org")
    assert moved.returncode == 0, moved.stderr
    env = host.env_file("app.env")
    assert env["SITE_HOST"] == "other.example.org"
    assert (env["DJANGO_SECRET_KEY"], env["POSTGRES_PASSWORD"]) == (
        first["DJANGO_SECRET_KEY"],
        first["POSTGRES_PASSWORD"],
    )


@pytest.mark.parametrize(
    ("fails", "never_reached"),
    [
        # A build that fails changes nothing on the host: no unit is touched, and a running Plan Z stays.
        ("podman build", r"^(systemctl (daemon|stop|start|restart|enable|disable)|podman run|install -m)"),
        ("caddy validate", r"^systemctl (daemon|stop|start|restart|enable|disable)"),
        ("manage.py migrate", r"^systemctl restart"),
        ("curl -fsS --max-time 10", r"^systemctl (start ewaste-daily-check|enable --now ewaste-daily-check)"),
        ("systemctl start ewaste-daily-check.service", r"^systemctl enable --now ewaste-daily-check\.timer"),
    ],
)
def test_vm_up_stops_at_the_first_step_that_fails(host, fails, never_reached):
    # The wait for the public URL sleeps between tries; a stand-in that returns at once keeps the test short.
    (host.stubs / "sleep").symlink_to(host.stubs / "stand-in")
    done = host.run("vm-up.sh", SITE_HOST="demo.example.org", STUB_FAIL=fails)
    assert done.returncode != 0
    assert not [line for line in host.log() if re.search(never_reached, line)]
    # The stand-in fails without a word; every step but the build adds what to do next.
    assert "error:" in done.stderr or fails == "podman build"


def test_vm_up_refuses_a_database_whose_password_is_gone(host):
    assert host.run("vm-up.sh", SITE_HOST="demo.example.org").returncode == 0
    (host.root / "etc" / "e-waste" / "app.env").unlink()
    done = host.run("vm-up.sh", SITE_HOST="demo.example.org")
    assert done.returncode == 1 and "podman volume rm pgdata" in done.stderr
    assert not (host.root / "etc" / "e-waste" / "app.env").exists()


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"SITE_HOST": ""}, "set SITE_HOST"),
        ({"SITE_HOST": "Demo.Example.org"}, "lower-case host name"),
        ({"SITE_HOST": "demo.example.org", "STUB_ARCH": "aarch64"}, "x86-64"),
    ],
)
@pytest.mark.parametrize("script", ["vm-up.sh", "vm-plan-z.sh"])
def test_a_host_script_refuses_the_wrong_machine_or_host_name_before_it_installs(host, script, change, says):
    done = host.run(script, **change)
    assert done.returncode == 1 and says in done.stderr
    assert not [line for line in host.log() if line.startswith(("dnf", "podman", "systemctl"))]


def test_a_checkout_with_recorded_demo_media_is_refused(host, tmp_path):
    checkout = tmp_path / "checkout"
    (checkout / "backend").mkdir(parents=True)
    (checkout / "backend" / "manage.py").touch()
    preflight = f'. "{ROOT}/scripts/vm-lib.sh"; preflight "{checkout}"'
    env = {"PATH": f"{host.stubs}:/usr/bin:/bin", "EWASTE_ROOT": str(host.root), "STUB_LOG": os.devnull}
    assert subprocess.run(["bash", "-c", preflight], env=env, capture_output=True).returncode == 0
    (checkout / "fixtures" / "demo" / "media").mkdir(parents=True)
    done = subprocess.run(["bash", "-c", preflight], env=env, capture_output=True, text=True)
    assert done.returncode == 1 and "needs object storage" in done.stderr


PLAN_Z_STEPS = [
    r"^dnf install .*python3\.12",
    r"^rsync .* backend/ \S+/opt/e-waste/backend/",
    r"^pip install -q uv==",
    r"^uv sync --locked --no-dev --project \S+/opt/e-waste/backend",
    r"^podman run .*nodejs-22 sh -c npm ci && npm run build",
    r"^runuser -u ewaste -- \S+/opt/e-waste/venv/bin/python manage\.py migrate",
    r"^podman run .*caddy validate",
    r"^systemctl stop api\.service",
    r"^systemctl daemon-reload",
    r"^systemctl restart ewaste-planz-api\.service planz-caddy\.service",
    r"^curl .*http://127\.0\.0\.1:18080/api/health",
    r"^curl .*https://demo\.example\.org/api/health",
    r"^systemctl start ewaste-planz-check\.service",
    r"^systemctl enable --now ewaste-planz-check\.timer",
]


def test_plan_z_replaces_phase_1_and_vm_up_switches_back(host):
    assert host.run("vm-up.sh", SITE_HOST="demo.example.org").returncode == 0
    quadlet_dir = host.root / "etc" / "containers" / "systemd"

    # No SITE_HOST: Plan Z takes the name the phase-1 try wrote.
    done = host.run("vm-plan-z.sh")
    assert done.returncode == 0, done.stderr
    places = [host.step(pattern) for pattern in PLAN_Z_STEPS]
    assert places == sorted(places)
    containers = sorted(path.name for path in quadlet_dir.iterdir() if path.suffix == ".container")
    assert containers == ["planz-caddy.container"]
    env = host.env_file("planz.env")
    assert stat.S_IMODE((host.root / "etc" / "e-waste" / "planz.env").stat().st_mode) == 0o600
    assert env["SITE_HOST"] == "demo.example.org"
    assert (env["CELERY_TASK_ALWAYS_EAGER"], env["LLM_PROVIDER"]) == ("1", "replay")
    assert env["DATABASE_URL"] == f"sqlite:///{host.root}/var/lib/e-waste/planz.sqlite3"
    assert "REDIS_URL" not in env and "NUM_PROXIES" not in env
    assert env["DJANGO_SECRET_KEY"] not in done.stdout + done.stderr + host.log_file.read_text()
    # The phase-1 database and its password stay for the way back.
    assert (host.root / "etc" / "e-waste" / "app.env").exists()

    again = host.run("vm-plan-z.sh")
    assert again.returncode == 0, again.stderr
    assert host.env_file("planz.env") == env

    back = host.run("vm-up.sh")
    assert back.returncode == 0, back.stderr
    assert host.step(r"^systemctl stop planz-caddy\.service") < host.step(r"^systemctl restart api\.service")
    assert sorted(path.name for path in quadlet_dir.iterdir()) == [path.name for path in QUADLET]
    assert not list((host.root / "etc" / "systemd" / "system").glob("ewaste-planz-*"))
