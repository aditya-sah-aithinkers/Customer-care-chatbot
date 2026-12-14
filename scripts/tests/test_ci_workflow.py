"""CI workflow at the repository root (FR2.2, FR11.1; NFR7.4-NFR7.6, NFR7.13, NFR7.14).

Plain text checks, so the test needs no YAML library.
"""

import re
from pathlib import Path

import pytest
from repo_paths import ancestor

# In a shallow tree there is no folder this many levels up; fall back to this folder,
# which has no .github/, so the checkout guard below skips.
REPO_ROOT = ancestor(Path(__file__).resolve(), 2) or Path(__file__).resolve().parent
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
if not (REPO_ROOT / ".github").is_dir():
    pytest.skip("needs the repository checkout (not the backend image)", allow_module_level=True)


@pytest.fixture(scope="module")
def text():
    assert WORKFLOW.is_file(), f"{WORKFLOW} is missing"
    return WORKFLOW.read_text(encoding="utf-8")


def test_workflow_lives_at_the_root_only():
    assert WORKFLOW.is_file()
    assert list(REPO_ROOT.glob("*/.github/workflows/*.yml")) == []


def test_triggers_on_push_to_main_and_never_pull_request_target(text):
    assert re.search(r"on:\s*\n\s+push:\s*\n\s+branches:\s*\[\s*main\s*\]", text)
    assert "pull_request_target" not in text


def test_permissions_are_read_only(text):
    assert re.search(r"^permissions:\s*\n\s+contents:\s*read\s*$", text, re.MULTILINE)
    assert "write" not in re.findall(r"^permissions:[\s\S]*?(?=^\S)", text, re.MULTILINE)[0]


def test_uses_only_github_owned_actions_at_major_versions(text):
    used = set(re.findall(r"uses:\s*([^\s#]+)", text))
    assert used == {"actions/checkout@v4", "actions/setup-python@v5", "actions/setup-node@v4"}


def test_installs_from_hashed_lock_and_npm_ci(text):
    assert "pip install --require-hashes -r backend/requirements-dev.txt" in text
    assert "npm ci" in text
    assert "npm install" not in text


def test_runs_full_check_from_the_top_with_push_base(text):
    # The job runs at the checkout root; only the npm steps move into a folder.
    assert set(re.findall(r"working-directory:\s*(\S+)", text)) == {"frontend"}
    assert "bash scripts/check.sh --full" in text
    assert "COVERAGE_BASE: ${{ github.event.before }}" in text
    assert "fetch-depth: 0" in text
    # check.sh --full starts pgvector/pgvector:pg16 itself (docker compose up -d --wait db);
    # a service container on host port 5432 would collide with it.
    assert "5432:5432" not in text


def test_dependency_audits_are_report_only(text):
    for command in (
        "pip-audit -r backend/requirements.txt",
        "pip-audit -r backend/requirements-dev.txt",
        "npm audit --omit=dev",
    ):
        block = text[text.index(command) - 300 : text.index(command)]
        assert "continue-on-error: true" in block, command


def test_skeleton_step_needs_the_secret_and_otherwise_prints_skip(text):
    assert "secrets.GEMINI_API_KEY" in text
    assert "if: env.GEMINI_API_KEY != ''" in text
    assert "if: env.GEMINI_API_KEY == ''" in text
    assert "::notice::" in text and "skipped" in text


def test_no_literal_key_anywhere():
    folders = (
        REPO_ROOT / ".github",
        REPO_ROOT / ".githooks",
        REPO_ROOT / "scripts",
    )
    for folder in folders:
        for path in folder.rglob("*"):
            if path.is_file() and path.suffix not in {".pyc"}:
                content = path.read_text(encoding="utf-8", errors="ignore")
                assert not re.search(r"(sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,})", content), path
