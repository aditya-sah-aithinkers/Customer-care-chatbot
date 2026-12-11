"""Shared helpers for the structure checks: file walking, exclusions and the CLI shape.

Named check_common (not common) so it never shadows backend/mcp_server/common.py when the
tests put this folder on sys.path.
"""

import sys
from pathlib import Path

# Folders no structure check reads: installed, generated, cached or vendored content.
SKIP_DIRS = frozenset(
    {
        "node_modules",
        "dist",
        "coverage",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".agents",
        ".git",
        ".ruff_cache",
    }
)


def default_root():
    """The support-agent folder (this file is support-agent/scripts/checks/check_common.py)."""
    return Path(__file__).resolve().parents[2]


def walk(root, folder, suffixes, skip_dirs=SKIP_DIRS):
    """Yield (path, posix path relative to root) for files under root/folder with a suffix."""
    root = Path(root)
    base = root / folder
    if not base.is_dir():
        return
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(root)
        if path.is_file() and path.suffix in suffixes and not set(skip_dirs) & set(rel.parts):
            yield path, rel.as_posix()


def run_cli(find_problems, argv=None):
    """Run a check over argv[0] (default: support-agent); print problems; return exit code."""
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else default_root()
    problems = find_problems(root)
    for problem in problems:
        print(problem)
    return 1 if problems else 0
