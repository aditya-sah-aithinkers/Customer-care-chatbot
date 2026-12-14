"""Docs-path check (FR9.4): a doc must not refer to a file or folder that does not exist."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / "scripts" / "checks"
if not CHECKS.is_dir():
    pytest.skip("scripts/checks is not in this tree", allow_module_level=True)

import docs_paths  # noqa: E402

REPORT_ONLY = "scripts/checks/docs-report-only.txt"


def write(root, rel, text=""):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def project(tmp_path):
    top = tmp_path / "project"
    write(top, REPORT_ONLY, "# stale guides\nOLD.md\n")
    write(top, "backend/app/main.py")
    write(top, "docs/api-contract.md", "# Contract\n")
    write(top, "docs/guide/notes.md", "See `backend/app/main.py`.\n")
    return top


def test_current_tree_passes():
    assert docs_paths.find_problems(ROOT) == []


def test_nothing_outside_the_repository_is_read(project):
    write(project.parent, "outside.md", "Run `ui/app.py`.\n")
    assert docs_paths.find_problems(project) == []


def test_missing_path_fails_and_names_doc_and_path(project):
    write(project, "README.md", "Run `ui/app.py` to start.\n")
    assert docs_paths.find_problems(project) == ["README.md: refers to missing path 'ui/app.py'"]


def test_existing_paths_and_links_pass(project):
    write(
        project,
        "README.md",
        "Start at `backend/app/main.py` and `backend/app/`; read "
        "[the contract](docs/api-contract.md#chat) and [notes](./docs/guide/notes.md).\n",
    )
    assert docs_paths.find_problems(project) == []


def test_broken_relative_link_fails(project):
    write(project, "docs/index.md", "[gone](missing.md)\n")
    assert docs_paths.find_problems(project) == [
        "docs/index.md: refers to missing path 'missing.md'"
    ]


def test_urls_code_blocks_placeholders_and_non_paths_are_ignored(project):
    write(
        project,
        "README.md",
        "[site](https://example.com/a/b.md) [top](#setup) `<record>/plan.md`\n"
        "`text/html` `POST /api/chat` `/api/chat/stream` `.claude/rules/*`\n"
        "Do not scan `node_modules/` or `__pycache__/` (generated folder names).\n"
        "```bash\ncat ui/app.py\n```\n",
    )
    assert docs_paths.find_problems(project) == []


def test_paths_resolve_from_doc_folder_and_from_the_top(project):
    write(project, "docs/guide/local.md", "")
    write(
        project, "docs/guide/more.md", "`./local.md` `backend/app/main.py` `../api-contract.md`\n"
    )
    assert docs_paths.find_problems(project) == []


def test_report_only_doc_is_printed_but_does_not_fail(project, capsys):
    write(project, "OLD.md", "Run `ui/app.py`.\n")
    assert docs_paths.main([str(project)]) == 0
    assert "report-only" in capsys.readouterr().out


def test_missing_report_only_list_fails_loudly(project):
    (project / REPORT_ONLY).unlink()
    problems = docs_paths.find_problems(project)
    assert problems == [f"{REPORT_ONLY}: missing; the docs-path check needs it (it may be empty)"]
