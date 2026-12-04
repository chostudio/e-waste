"""usage-stats.sh: the Kiro trailer decides the tool, and a listed squash merge counts per tool."""

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).with_name("usage-stats.sh")


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(repo: Path, name: str, lines: int, message: str) -> str:
    (repo / name).write_text("x\n" * lines)
    git(repo, "add", name)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def stats(repo: Path) -> list[str]:
    out = subprocess.run(["bash", str(SCRIPT)], cwd=repo, check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line.startswith(("kiro ", "other "))][:2]


def test_the_trailer_decides_and_a_listed_squash_is_split(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    (tmp_path / "scripts" / "kiro").mkdir(parents=True)
    commit(tmp_path, "a", 5, "Kiro work\n\nBuilt-with: Kiro Crew")
    commit(tmp_path, "b", 3, "Other work")
    # A squash whose last paragraph is not Kiro's: unlisted, it counts as other.
    squash = commit(tmp_path, "c", 10, "Squash\n\n* Kiro part\n\nBuilt-with: Kiro Crew\n\n* Our fix")
    assert stats(tmp_path) == [
        "kiro            1          5          0",
        "other           2         13          0",
    ]
    (tmp_path / "scripts" / "kiro" / "squash-split.tsv").write_text(f"# comment\n{squash}\t8\t1\t2\t0\n")
    assert stats(tmp_path) == [
        "kiro            2         13          1",
        "other           2          5          0",
    ]
