"""Docs-path check (FR9.4): docs must not refer to files or folders that do not exist.

    python scripts/checks/docs_paths.py [support-agent folder]

Reads every *.md in the repository (aidlc/, .agents/, .claude/ and installed folders
excluded). A reference is a relative Markdown link, or a backticked repo path: one with
a "/" and either a file extension, a trailing "/" or a first segment that exists. URLs,
fenced code blocks, <placeholders>, globs, commands and the bare names of generated
folders (`node_modules/`) are ignored. A reference resolves
from the doc's folder, the support-agent folder or the repository root.

Docs listed in the tracked scripts/checks/docs-report-only.txt are reported, not failed.
"""

import os
import re
import sys
from pathlib import Path

from check_common import SKIP_DIRS, default_root

REPORT_ONLY = Path("scripts/checks/docs-report-only.txt")
DOC_SKIP_DIRS = SKIP_DIRS | {"aidlc", ".claude"}
FENCE = re.compile(r"^\s*(```|~~~)")
BACKTICK = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
NOT_A_PATH = re.compile(r"[\s<>*?{}$:@=|\\,;'\"()]")
EXTENSION = re.compile(r"\.[A-Za-z0-9]{1,5}$")


def markdown_files(repo):
    for current, dirs, names in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in DOC_SKIP_DIRS)
        for name in sorted(names):
            if name.endswith(".md"):
                yield Path(current) / name


def prose_lines(text):
    """Lines outside fenced code blocks."""
    in_fence = False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            yield line


def _looks_like_path(token, bases):
    if NOT_A_PATH.search(token) or token.startswith("/") or "/" not in token:
        return False
    if token.rstrip("/") in SKIP_DIRS:  # a generated folder's name, not a repo path
        return False
    if token.endswith("/") or EXTENSION.search(token):
        return True
    first = token.split("/", 1)[0]
    return first in (".", "..") or any((base / first).exists() for base in bases)


def references(text, bases):
    for line in prose_lines(text):
        for target in LINK.findall(line):
            if "://" in target or target.startswith(("#", "mailto:")):
                continue
            target = target.split("#", 1)[0]
            if target and not NOT_A_PATH.search(target):
                yield target
        for token in BACKTICK.findall(line):
            if _looks_like_path(token.strip(), bases):
                yield token.strip()


def missing_references(doc, bases):
    found = []
    for ref in references(doc.read_text(encoding="utf-8"), bases):
        if not any((base / ref).exists() for base in bases) and ref not in found:
            found.append(ref)
    return found


def scan(root):
    """Return (blocking problems, report-only problems)."""
    root = Path(root).resolve()
    repo = root.parent
    try:
        listed = (root / REPORT_ONLY).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        missing = (
            f"{REPORT_ONLY.as_posix()}: missing; the docs-path check needs it (it may be empty)"
        )
        return [missing], []
    report_only = {(root / e.strip()).resolve() for e in listed if e.strip() and e[0] != "#"}
    blocking, reported = [], []
    for doc in markdown_files(repo):
        bases = [doc.parent, root, repo]
        rel = doc.relative_to(root if doc.is_relative_to(root) else repo).as_posix()
        for ref in missing_references(doc, bases):
            line = f"{rel}: refers to missing path '{ref}'"
            (reported if doc.resolve() in report_only else blocking).append(line)
    return blocking, reported


def find_problems(root):
    return scan(root)[0]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else default_root()
    blocking, reported = scan(root)
    for line in reported:
        print(f"report-only (stale guide, removed by u7): {line}")
    for line in blocking:
        print(line)
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
