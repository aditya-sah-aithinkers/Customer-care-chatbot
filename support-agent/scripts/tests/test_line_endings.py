"""Shell scripts and git hooks keep LF line endings on every checkout (u2 review, Major).

With core.autocrlf=true, a Windows checkout would otherwise write CRLF into the
hooks and *.sh files, and Bash then fails on the trailing carriage return.
"""

import shutil
import subprocess
from pathlib import Path

import pytest
from repo_paths import ancestor

REPO_ROOT = ancestor(Path(__file__).resolve(), 3)
if REPO_ROOT is None or not (REPO_ROOT / "support-agent").is_dir():
    pytest.skip("needs the repository checkout (not the backend image)", allow_module_level=True)
if shutil.which("git") is None:
    pytest.skip("git is not installed", allow_module_level=True)

LF_FILES = [
    ".githooks/pre-commit",
    ".githooks/pre-push",
    "support-agent/scripts/check.sh",
    "support-agent/scripts/task.sh",
    "support-agent/scripts/lib.sh",
    "support-agent/scripts/verify.sh",
]


def _eol(path: str) -> str:
    out = subprocess.run(
        ["git", "check-attr", "eol", "--", path],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return out.rsplit(": ", 1)[-1]


@pytest.mark.parametrize("path", LF_FILES)
def test_scripts_and_hooks_are_checked_out_with_lf(path):
    assert _eol(path) == "lf", f"{path} has no 'eol=lf' rule in .gitattributes"


def test_a_new_shell_script_also_gets_lf():
    assert _eol("support-agent/scripts/some_future_script.sh") == "lf"


def test_python_files_are_not_forced_to_lf():
    assert _eol("support-agent/backend/app/main.py") == "unspecified"


@pytest.mark.parametrize("path", LF_FILES)
def test_working_copy_has_no_carriage_returns(path):
    assert b"\r" not in (REPO_ROOT / path).read_bytes(), f"{path} contains CRLF"
