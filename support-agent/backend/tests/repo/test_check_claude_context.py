"""Lean assistant context (FR6.4): CLAUDE.md line limit and the root .claudeignore."""

import sys
from pathlib import Path

import pytest

SUPPORT_AGENT = Path(__file__).resolve().parents[3]
CHECKS = SUPPORT_AGENT / "scripts" / "checks"
if not CHECKS.is_dir():
    pytest.skip("support-agent/scripts/checks is not in this tree", allow_module_level=True)
if str(CHECKS) not in sys.path:
    sys.path.insert(0, str(CHECKS))

import claude_context  # noqa: E402

FULL_IGNORE = "\n".join(claude_context.REQUIRED_IGNORES) + "\n"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "support-agent").mkdir()
    (tmp_path / ".claudeignore").write_text(FULL_IGNORE)
    (tmp_path / "support-agent" / "CLAUDE.md").write_text("line\n" * 150)
    return tmp_path


def test_current_repo_passes():
    assert claude_context.find_problems(SUPPORT_AGENT) == []


def test_required_ignores_cover_the_planned_entries():
    assert set(claude_context.REQUIRED_IGNORES) >= {
        ".venv/",
        "node_modules/",
        "dist/",
        "*.db",
        "__pycache__/",
        ".pytest_cache/",
        "coverage/",
        ".agents/skills/",
    }


def test_150_line_claude_md_passes(repo):
    assert claude_context.find_problems(repo / "support-agent") == []


def test_151_line_claude_md_fails_and_names_file(repo):
    nested = repo / ".claude" / "CLAUDE.md"
    nested.parent.mkdir()
    nested.write_text("line\n" * 151)
    assert claude_context.find_problems(repo / "support-agent") == [
        ".claude/CLAUDE.md: 151 lines (limit 150)"
    ]


def test_missing_ignore_entry_fails_and_names_it(repo, capsys):
    kept = [e for e in claude_context.REQUIRED_IGNORES if e != "*.db"]
    (repo / ".claudeignore").write_text("\n".join(kept) + "\n")
    assert claude_context.main([str(repo / "support-agent")]) == 1
    assert ".claudeignore: missing entry '*.db'" in capsys.readouterr().out


def test_missing_claudeignore_fails(repo):
    (repo / ".claudeignore").unlink()
    assert claude_context.find_problems(repo / "support-agent") == [
        ".claudeignore: missing at the repository root"
    ]


def test_claude_md_inside_installed_folders_is_ignored(repo):
    vendored = repo / "support-agent" / "frontend" / "node_modules" / "pkg" / "CLAUDE.md"
    vendored.parent.mkdir(parents=True)
    vendored.write_text("line\n" * 500)
    assert claude_context.find_problems(repo / "support-agent") == []
