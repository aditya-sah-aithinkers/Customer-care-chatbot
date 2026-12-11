"""Changed-line coverage gate (FR11.3; NFR1.1, NFR1.4, NFR1.6).

Runs `check.sh --only diff-coverage` in a throwaway git repository whose last commit adds
ten lines, with fixture Cobertura reports that cover some of them.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
NEW_LINES = range(3, 13)  # the ten lines the second commit adds to app/mod.py


def find_bash():
    for candidate in (shutil.which("bash"), r"C:\Program Files\Git\bin\bash.exe"):
        lowered = (candidate or "").lower()
        if candidate and "system32" not in lowered and "windowsapps" not in lowered:
            if Path(candidate).exists():
                return candidate
    return None


BASH = find_bash()
if BASH is None or shutil.which("git") is None or not SCRIPTS.is_dir():
    pytest.skip("needs bash, git and the support-agent/scripts folder", allow_module_level=True)
pytest.importorskip("diff_cover", reason="diff-cover is installed from requirements-dev.txt")


def git(repo, *args):
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }
    subprocess.run(
        ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", *args],
        check=True,
        capture_output=True,
        env=env,
    )


def cobertura(source, filename, hits_by_line):
    lines = "".join(f'<line number="{n}" hits="{h}"/>' for n, h in hits_by_line.items())
    return (
        '<?xml version="1.0" ?>\n<coverage version="7" timestamp="0" line-rate="0" '
        'branch-rate="0" lines-covered="0" lines-valid="0" branches-covered="0" '
        f'branches-valid="0" complexity="0"><sources><source>{source}</source></sources>'
        '<packages><package name="p" line-rate="0" branch-rate="0" complexity="0"><classes>'
        f'<class name="c" filename="{filename}" line-rate="0" branch-rate="0" complexity="0">'
        f"<methods/><lines>{lines}</lines></class></classes></package></packages></coverage>\n"
    )


@pytest.fixture
def project(tmp_path):
    repo = tmp_path / "repo"
    sa = repo / "support-agent"
    (sa / "scripts" / "checks").mkdir(parents=True)
    for name in ("check.sh", "lib.sh"):
        shutil.copy(SCRIPTS / name, sa / "scripts" / name)
    shutil.copy(SCRIPTS / "checks" / "gates.conf", sa / "scripts" / "checks" / "gates.conf")
    module = sa / "backend" / "app" / "mod.py"
    module.parent.mkdir(parents=True)
    (repo / ".gitignore").write_text("coverage.xml\ncoverage/\n")
    module.write_text("a = 1\nb = 2\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    module.write_text("a = 1\nb = 2\n" + "".join(f"x{n} = {n}\n" for n in NEW_LINES))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "change")
    return sa


def write_reports(sa, covered, backend_report=True):
    hits = {n: (1 if i < covered else 0) for i, n in enumerate(NEW_LINES)}
    backend = sa / "backend"
    if backend_report:
        report = cobertura(backend.as_posix(), "app/mod.py", hits)
        (backend / "coverage.xml").write_text(report)
    frontend = sa / "frontend" / "coverage"
    frontend.mkdir(parents=True)
    report = cobertura((sa / "frontend").as_posix(), "src/none.ts", {1: 1})
    (frontend / "cobertura-coverage.xml").write_text(report)


def diff_coverage(sa):
    env = {**os.environ, "PYTHON": sys.executable}
    env.pop("COVERAGE_BASE", None)
    return subprocess.run(
        [BASH, str(sa / "scripts" / "check.sh"), "--only", "diff-coverage"],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )


def test_90_percent_of_new_lines_covered_passes(project):
    write_reports(project, covered=9)
    result = diff_coverage(project)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "90%" in result.stdout


def test_60_percent_fails_and_prints_figure_and_threshold(project):
    write_reports(project, covered=6)
    result = diff_coverage(project)
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "60%" in output and "80" in output
    assert "check failed at step: diff-coverage" in output


def test_missing_report_fails_instead_of_passing(project):
    write_reports(project, covered=10)
    (project / "frontend" / "coverage" / "cobertura-coverage.xml").unlink()
    result = diff_coverage(project)
    assert result.returncode != 0
    assert "coverage report missing: frontend/coverage/cobertura-coverage.xml" in result.stderr


def test_real_backend_report_is_mapped_to_the_changed_files(project):
    # A report written by coverage.py with the backend's own [tool.coverage] settings, run
    # from backend/ as check.sh does: its paths must resolve from support-agent/, or the
    # backend's changed lines would silently drop out of the gate.
    backend = project / "backend"
    rcfile = str(Path(__file__).resolve().parents[1] / "pyproject.toml")
    for args in (
        ["run", f"--rcfile={rcfile}", "--source=app", "-m", "app.mod"],
        ["xml", f"--rcfile={rcfile}", "-o", "coverage.xml"],
    ):
        subprocess.run(
            [sys.executable, "-m", "coverage", *args], cwd=backend, check=True, capture_output=True
        )
    write_reports(project, covered=0, backend_report=False)
    result = diff_coverage(project)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "app/mod.py (100%)" in result.stdout
    assert "Coverage: 100%" in result.stdout


def test_coverage_base_from_environment_is_used(project):
    write_reports(project, covered=6)
    env = {**os.environ, "PYTHON": sys.executable, "COVERAGE_BASE": "HEAD"}
    result = subprocess.run(
        [BASH, str(project / "scripts" / "check.sh"), "--only", "diff-coverage"],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    # Against HEAD nothing changed, so there are no new lines to measure: the gate passes.
    assert result.returncode == 0, result.stdout + result.stderr
    assert "against HEAD" in result.stdout
