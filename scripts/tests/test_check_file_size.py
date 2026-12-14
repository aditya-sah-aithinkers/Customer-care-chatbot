"""File-size check (FR1.2; NFR2.1, NFR2.2): 350 lines per source file, 200 per page/component."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / "scripts" / "checks"
if not CHECKS.is_dir():
    pytest.skip("scripts/checks is not in this tree", allow_module_level=True)

import file_size  # noqa: E402

EXCLUSIONS = "scripts/checks/size-exclusions.txt"


def write_lines(root, rel, count):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n" * count, encoding="utf-8")


@pytest.fixture
def tree(tmp_path):
    write_lines(tmp_path, EXCLUSIONS, 0)
    (tmp_path / EXCLUSIONS).write_text("# comment\nnode_modules/\nbackend/db/generated.py\n")
    write_lines(tmp_path, "backend/app/ok.py", 350)
    write_lines(tmp_path, "frontend/src/components/Ok.tsx", 200)
    return tmp_path


def test_current_tree_passes():
    assert file_size.find_problems(ROOT) == []


def test_the_ai_dlc_folders_are_skipped_but_a_long_script_is_not(tree):
    (tree / EXCLUSIONS).write_text((ROOT / EXCLUSIONS).read_text(encoding="utf-8"))
    write_lines(tree, ".claude/tools/big.ts", 900)
    write_lines(tree, "aidlc/spaces/default/big.py", 900)
    write_lines(tree, "scripts/big.sh", 351)
    assert file_size.find_problems(tree) == ["scripts/big.sh: 351 lines (limit 350)"]


def test_files_at_the_limits_pass(tree):
    assert file_size.find_problems(tree) == []


def test_351_line_python_module_fails_with_file_and_count(tree):
    write_lines(tree, "backend/agent/big.py", 351)
    assert file_size.find_problems(tree) == ["backend/agent/big.py: 351 lines (limit 350)"]


def test_201_line_component_and_page_fail(tree):
    write_lines(tree, "frontend/src/components/chat/Big.tsx", 201)
    write_lines(tree, "frontend/src/pages/BigPage.tsx", 201)
    assert file_size.find_problems(tree) == [
        "frontend/src/components/chat/Big.tsx: 201 lines (limit 200)",
        "frontend/src/pages/BigPage.tsx: 201 lines (limit 200)",
    ]


def test_201_line_hook_passes_under_the_350_limit(tree):
    write_lines(tree, "frontend/src/hooks/useBig.ts", 201)
    assert file_size.find_problems(tree) == []


def test_excluded_file_and_folder_pass(tree):
    write_lines(tree, "backend/db/generated.py", 900)
    write_lines(tree, "frontend/node_modules/pkg/index.js", 900)
    assert file_size.find_problems(tree) == []


def test_missing_exclusion_list_fails_loudly(tree, capsys):
    (tree / EXCLUSIONS).unlink()
    assert file_size.main([str(tree)]) == 1
    assert "size-exclusions.txt" in capsys.readouterr().out


def test_vendored_skills_are_on_the_tracked_list():
    entries = file_size.load_exclusions(ROOT)
    assert ".agents/skills/" in entries
