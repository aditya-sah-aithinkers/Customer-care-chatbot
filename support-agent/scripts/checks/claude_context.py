"""Lean assistant context (FR6.4): CLAUDE.md files and the root .claudeignore.

    python scripts/checks/claude_context.py [support-agent folder]

Checks the repository that holds the support-agent folder: every CLAUDE.md is at most
150 lines, and the root .claudeignore lists every required entry.
"""

import os
import sys
from pathlib import Path

from check_common import SKIP_DIRS, run_cli

CLAUDE_MD_LIMIT = 150
REQUIRED_IGNORES = (
    ".venv/",
    "node_modules/",
    "dist/",
    "*.db",
    "__pycache__/",
    ".pytest_cache/",
    "coverage/",
    ".agents/skills/",
)


def claude_md_files(repo):
    for current, dirs, names in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        if "CLAUDE.md" in names:
            yield Path(current) / "CLAUDE.md"


def ignore_problems(repo):
    path = repo / ".claudeignore"
    if not path.is_file():
        return [".claudeignore: missing at the repository root"]
    entries = {line.strip() for line in path.read_text(encoding="utf-8").splitlines()}
    return [f".claudeignore: missing entry '{e}'" for e in REQUIRED_IGNORES if e not in entries]


def find_problems(root):
    repo = Path(root).resolve().parent
    problems = []
    for path in claude_md_files(repo):
        count = len(path.read_text(encoding="utf-8").splitlines())
        if count > CLAUDE_MD_LIMIT:
            rel = path.relative_to(repo).as_posix()
            problems.append(f"{rel}: {count} lines (limit {CLAUDE_MD_LIMIT})")
    return problems + ignore_problems(repo)


def main(argv=None):
    return run_cli(find_problems, argv)


if __name__ == "__main__":
    sys.exit(main())
