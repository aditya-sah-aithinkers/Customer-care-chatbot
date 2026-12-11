"""Tracked git hooks run the check and refuse on failure (FR11.1; NFR1.2, NFR1.3).

Builds a throwaway repository with a copy of .githooks/ and a stub check.sh that logs
its arguments, so no real check runs.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from repo_paths import ancestor

# In the backend image (/app/tests) there is no folder three levels up; fall back to
# this folder, which has no support-agent/, so the checkout guard below skips.
REPO_ROOT = ancestor(Path(__file__).resolve(), 3) or Path(__file__).resolve().parent
HOOKS = REPO_ROOT / ".githooks"
STUB = """#!/usr/bin/env bash
echo "$@" >> "$(dirname "$0")/calls.log"
if [ "{code}" != "0" ]; then echo "check failed at step: ruff" >&2; fi
exit {code}
"""


def find_bash():
    for candidate in (shutil.which("bash"), r"C:\Program Files\Git\bin\bash.exe"):
        lowered = (candidate or "").lower()
        if candidate and "system32" not in lowered and "windowsapps" not in lowered:
            if Path(candidate).exists():
                return candidate
    return None


if find_bash() is None or shutil.which("git") is None:
    pytest.skip("needs bash and git", allow_module_level=True)
if not (REPO_ROOT / "support-agent" / "scripts").is_dir():
    pytest.skip("needs the repository checkout (not the backend image)", allow_module_level=True)


def git(repo, *args, check=True):
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, env=env, timeout=120
    )
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def set_stub(repo, code):
    stub = repo / "support-agent" / "scripts" / "check.sh"
    stub.write_text(STUB.format(code=code), newline="\n")
    stub.chmod(0o755)


def calls(repo):
    log = repo / "support-agent" / "scripts" / "calls.log"
    return log.read_text().split() if log.exists() else []


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "work"
    (repo / "support-agent" / "scripts").mkdir(parents=True)
    shutil.copytree(HOOKS, repo / ".githooks")
    for hook in (repo / ".githooks").iterdir():
        hook.chmod(0o755)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "core.hooksPath", ".githooks")
    (repo / ".gitignore").write_text("calls.log\n")
    set_stub(repo, 0)
    return repo


def commit(repo, name):
    (repo / name).write_text(name)
    git(repo, "add", "-A")
    return git(repo, "commit", "-q", "-m", name, check=False)


def test_commit_on_main_runs_the_full_check(repo):
    assert commit(repo, "a.txt").returncode == 0
    assert calls(repo) == ["--full"]


def test_commit_on_a_branch_runs_the_fast_check(repo):
    commit(repo, "a.txt")
    git(repo, "checkout", "-q", "-b", "feature")
    assert commit(repo, "b.txt").returncode == 0
    assert calls(repo) == ["--full", "--fast"]


def test_failing_check_refuses_the_commit_and_names_the_step(repo):
    set_stub(repo, 1)
    result = commit(repo, "a.txt")
    assert result.returncode != 0
    assert "check failed at step: ruff" in result.stdout + result.stderr
    assert git(repo, "rev-list", "--all", check=False).stdout.strip() == ""


def test_pre_push_runs_full_check_and_failure_refuses_push(repo, tmp_path):
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    commit(repo, "a.txt")
    set_stub(repo, 1)
    refused = git(repo, "push", "-q", "origin", "main", check=False)
    assert refused.returncode != 0
    assert git(remote, "rev-list", "--all", check=False).stdout.strip() == ""
    set_stub(repo, 0)
    assert git(repo, "push", "-q", "origin", "main", check=False).returncode == 0
    assert calls(repo)[-1] == "--full"
