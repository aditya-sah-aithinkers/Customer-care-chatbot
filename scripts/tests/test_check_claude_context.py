"""Lean assistant context (FR6.4): CLAUDE.md line limit and the root .claudeignore."""

import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / "scripts" / "checks"
if not CHECKS.is_dir():
    pytest.skip("scripts/checks is not in this tree", allow_module_level=True)

import claude_context  # noqa: E402

FULL_IGNORE = "\n".join(claude_context.REQUIRED_IGNORES) + "\n"


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".claudeignore").write_text(FULL_IGNORE)
    (repo / "CLAUDE.md").write_text("line\n" * 150)
    return repo


def test_current_repo_passes():
    assert claude_context.find_problems(ROOT) == []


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
    assert claude_context.find_problems(repo) == []


def test_151_line_claude_md_fails_and_names_file(repo):
    (repo / "CLAUDE.md").write_text("line\n" * 151)
    assert claude_context.find_problems(repo) == ["CLAUDE.md: 151 lines (limit 150)"]


def test_the_file_size_exclusions_do_not_hide_a_long_claude_folder_file(repo):
    listed = repo / "scripts" / "checks" / "size-exclusions.txt"
    listed.parent.mkdir(parents=True)
    shutil.copy(CHECKS / "size-exclusions.txt", listed)
    nested = repo / ".claude" / "CLAUDE.md"
    nested.parent.mkdir()
    nested.write_text("line\n" * 151)
    assert claude_context.find_problems(repo) == [".claude/CLAUDE.md: 151 lines (limit 150)"]


def test_nothing_outside_the_repository_is_read(repo):
    (repo.parent / "CLAUDE.md").write_text("line\n" * 500)
    assert claude_context.find_problems(repo) == []


def test_missing_ignore_entry_fails_and_names_it(repo, capsys):
    kept = [e for e in claude_context.REQUIRED_IGNORES if e != "*.db"]
    (repo / ".claudeignore").write_text("\n".join(kept) + "\n")
    assert claude_context.main([str(repo)]) == 1
    assert ".claudeignore: missing entry '*.db'" in capsys.readouterr().out


def test_missing_claudeignore_fails(repo):
    (repo / ".claudeignore").unlink()
    assert claude_context.find_problems(repo) == [".claudeignore: missing at the repository root"]


def test_claude_md_inside_installed_folders_is_ignored(repo):
    vendored = repo / "frontend" / "node_modules" / "pkg" / "CLAUDE.md"
    vendored.parent.mkdir(parents=True)
    vendored.write_text("line\n" * 500)
    assert claude_context.find_problems(repo) == []
