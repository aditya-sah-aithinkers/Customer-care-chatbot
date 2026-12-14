"""Task runner and check script surface (FR3.2, FR11.1; NFR1.1, NFR7.11, NFR7.12)."""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
FAST_STEPS = [
    "lockfiles",
    "structure",
    "ruff",
    "ruff-format",
    "eslint",
    "prettier",
    "typecheck",
    "vitest",
]
FULL_STEPS = FAST_STEPS + [
    "database",
    "backend-tests",
    "frontend-build",
    "vitest-coverage",
    "diff-coverage",
]


def find_bash():
    """Git Bash or a Linux bash; never the WSL launcher in C:\\Windows\\System32."""
    for candidate in (shutil.which("bash"), r"C:\Program Files\Git\bin\bash.exe"):
        if (
            candidate
            and "system32" not in candidate.lower()
            and "windowsapps" not in candidate.lower()
        ):
            if Path(candidate).exists():
                return candidate
    return None


BASH = find_bash()
if BASH is None or not SCRIPTS.is_dir():
    pytest.skip("needs bash and the scripts folder", allow_module_level=True)


def run(script, *args, cwd=None):
    return subprocess.run(
        [BASH, str(script), *args], capture_output=True, text=True, cwd=cwd, timeout=60
    )


@pytest.mark.parametrize("args", [(), ("deploy",)])
def test_no_or_unknown_target_lists_targets_and_fails(args):
    result = run(SCRIPTS / "task.sh", *args)
    assert result.returncode != 0
    assert "setup dev test check reset kb-sync" in result.stdout + result.stderr


@pytest.fixture
def fake_python(tmp_path, monkeypatch):
    """A stub PYTHON that records its working folder and arguments and exits with FAKE_EXIT."""
    record = tmp_path / "record.txt"
    stub = tmp_path / "fake_python"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'printf "%s\\n" "$PWD" "$@" > "$FAKE_RECORD"\n'
        'exit "${FAKE_EXIT:-0}"\n',
        encoding="utf-8",
        newline="\n",
    )
    stub.chmod(0o755)
    monkeypatch.setenv("PYTHON", stub.as_posix())
    monkeypatch.setenv("FAKE_RECORD", record.as_posix())
    return record


@pytest.mark.parametrize("code", [0, 1, 3])
def test_kb_sync_runs_ingest_sync_from_backend_and_passes_the_exit_code(
    fake_python, monkeypatch, code
):
    monkeypatch.setenv("FAKE_EXIT", str(code))
    result = run(SCRIPTS / "task.sh", "kb-sync")
    assert result.returncode == code, result.stderr
    cwd, *args = fake_python.read_text(encoding="utf-8").splitlines()
    assert cwd.replace("\\", "/").endswith(f"{SCRIPTS.parent.name}/backend")
    assert args == ["-m", "rag.ingest", "--sync"]


def test_kb_sync_passes_allow_empty_and_rebuild_through(fake_python):
    result = run(SCRIPTS / "task.sh", "kb-sync", "--allow-empty", "--rebuild")
    assert result.returncode == 0, result.stderr
    _, *args = fake_python.read_text(encoding="utf-8").splitlines()
    assert args == ["-m", "rag.ingest", "--sync", "--allow-empty", "--rebuild"]


def test_kb_sync_rejects_an_unknown_option_without_running(fake_python):
    result = run(SCRIPTS / "task.sh", "kb-sync", "--force")
    assert result.returncode == 2
    assert "--force" in result.stderr
    assert not fake_python.exists()


def test_setup_switches_on_the_hooks_of_the_folder_that_holds_scripts(tmp_path, fake_python):
    top = tmp_path / "outer" / "app"
    (top / "scripts").mkdir(parents=True)
    for name in ("task.sh", "lib.sh"):
        shutil.copy(SCRIPTS / name, top / "scripts" / name)
    subprocess.run(["git", "init", "-q", str(top)], check=True, capture_output=True)
    # There is no frontend/ here, so setup stops after the hooks and the stubbed pip install.
    result = run(top / "scripts" / "task.sh", "setup")
    configured = subprocess.run(
        ["git", "-C", str(top), "config", "core.hooksPath"], capture_output=True, text=True
    )
    assert configured.stdout.strip() == ".githooks", result.stderr
    assert "npm ci failed" in result.stderr


def test_fast_list_prints_steps_in_order():
    result = run(SCRIPTS / "check.sh", "--fast", "--list")
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == FAST_STEPS


def test_full_list_prints_steps_in_order():
    result = run(SCRIPTS / "check.sh", "--full", "--list")
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == FULL_STEPS


def test_unknown_mode_and_unknown_only_step_fail():
    assert run(SCRIPTS / "check.sh", "--quick").returncode != 0
    result = run(SCRIPTS / "check.sh", "--only", "nope")
    assert result.returncode != 0
    assert "unknown step: nope" in result.stderr


def _copy_scripts(tmp_path, gates_text):
    scripts = tmp_path / "app" / "scripts"
    (scripts / "checks").mkdir(parents=True)
    for name in ("check.sh", "lib.sh"):
        shutil.copy(SCRIPTS / name, scripts / name)
    (scripts / "checks" / "gates.conf").write_text(gates_text)
    return scripts


def test_missing_coverage_threshold_fails_and_says_so(tmp_path):
    scripts = _copy_scripts(tmp_path, "# threshold removed\n")
    result = run(scripts / "check.sh", "--full", "--list")
    assert result.returncode != 0
    assert "DIFF_COVERAGE_MIN" in result.stderr and "gates.conf" in result.stderr


def test_non_numeric_coverage_threshold_fails(tmp_path):
    scripts = _copy_scripts(tmp_path, "DIFF_COVERAGE_MIN=eighty\n")
    assert run(scripts / "check.sh", "--fast", "--list").returncode != 0


def test_tracked_threshold_is_80():
    text = (SCRIPTS / "checks" / "gates.conf").read_text(encoding="utf-8")
    assert "DIFF_COVERAGE_MIN=80" in text.splitlines()
