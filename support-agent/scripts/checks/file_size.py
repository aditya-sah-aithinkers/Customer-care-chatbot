"""File-size check (FR1.2; NFR2.1): hand-written source files stay small.

    python scripts/checks/file_size.py [support-agent folder]

Limits: 350 lines for any source file, 200 for frontend pages and components
(src/pages/, src/components/; their test files use the 350 limit). Exclusions are the
tracked list in scripts/checks/size-exclusions.txt; anything not on it is checked.
List entries ending in "/" exclude a folder wherever it appears; other entries are
paths relative to the support-agent folder.
"""

import os
import re
import sys
from pathlib import Path

from check_common import run_cli

EXCLUSIONS = Path("scripts/checks/size-exclusions.txt")
SOURCE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".sh", ".css", ".sql"}
SOURCE_LIMIT = 350
VIEW_LIMIT = 200
VIEW_FOLDERS = ("frontend/src/components/", "frontend/src/pages/")
TEST_FILE = re.compile(r"(\.(test|spec)\.[jt]sx?$)|(^|/)test_[^/]*\.py$")


def load_exclusions(root):
    """Entries of the tracked exclusion list; FileNotFoundError when it is missing."""
    text = (Path(root) / EXCLUSIONS).read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


def _excluded(rel, folders, files):
    if rel in files:
        return True
    padded = f"/{rel}/"
    return any(f"/{folder}" in padded for folder in folders)


def limit_for(rel):
    if rel.startswith(VIEW_FOLDERS) and not TEST_FILE.search(rel):
        return VIEW_LIMIT
    return SOURCE_LIMIT


def source_files(root, exclusions):
    folders = [e for e in exclusions if e.endswith("/")]
    files = {e for e in exclusions if not e.endswith("/")}
    root = Path(root)
    for current, dirs, names in os.walk(root):
        base = Path(current).relative_to(root).as_posix()
        prefix = "" if base == "." else f"{base}/"
        dirs[:] = sorted(d for d in dirs if not _excluded(f"{prefix}{d}", folders, ()))
        for name in sorted(names):
            rel = f"{prefix}{name}"
            if Path(name).suffix in SOURCE_SUFFIXES and not _excluded(rel, folders, files):
                yield root / rel, rel


def find_problems(root):
    try:
        exclusions = load_exclusions(root)
    except FileNotFoundError:
        return [f"{EXCLUSIONS.as_posix()}: missing; the file-size check needs its exclusion list"]
    problems = []
    for path, rel in source_files(root, exclusions):
        with path.open(encoding="utf-8", errors="replace") as handle:
            count = sum(1 for _ in handle)
        limit = limit_for(rel)
        if count > limit:
            problems.append(f"{rel}: {count} lines (limit {limit})")
    return problems


def main(argv=None):
    return run_cli(find_problems, argv)


if __name__ == "__main__":
    sys.exit(main())
