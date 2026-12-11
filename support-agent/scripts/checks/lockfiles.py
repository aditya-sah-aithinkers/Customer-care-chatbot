"""Lock-file check (FR11.4; NFR7.1, NFR7.3): hashed locks and declared imports.

    python scripts/checks/lockfiles.py [support-agent folder]

Exits 1 with one line per problem: a lock line without --hash, or a third-party module
imported by the backend that requirements.in does not declare.
"""

import ast
import sys
from pathlib import Path

from check_common import run_cli

LOCKS = ("requirements.txt", "requirements-dev.txt")
SOURCE_DIRS = ("app", "agent", "mcp_server", "rag", "db")
# Import name -> distribution name, where they differ.
IMPORT_TO_DIST = {"psycopg_pool": "psycopg", "dotenv": "python-dotenv"}


def normalise(name):
    return name.lower().replace("_", "-")


def unhashed_requirements(lock_text):
    """Return each requirement (joined over backslash continuations) that has no hash."""
    problems, current = [], ""
    for raw in lock_text.splitlines():
        line = raw.strip()
        if not current and (not line or line.startswith("#") or line.startswith("-")):
            continue
        current += " " + line.rstrip("\\").strip()
        if line.endswith("\\"):
            continue
        if "--hash=sha256:" not in current:
            problems.append(current.split()[0])
        current = ""
    return problems


def declared_names(in_text):
    """Distribution names declared in a requirements.in file (extras and pins dropped)."""
    names = set()
    for raw in in_text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        name = line.split(";", 1)[0]
        for sep in "[<>=!~ ":
            name = name.split(sep, 1)[0]
        names.add(normalise(name))
    return names


def _top_level_imports(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module.split(".")[0]


def undeclared_imports(backend, declared):
    """Third-party top-level modules imported under SOURCE_DIRS but not declared."""
    local = {p.stem for p in backend.rglob("*.py")}
    local |= {p.name for p in backend.iterdir() if p.is_dir()}
    missing = set()
    for folder in SOURCE_DIRS:
        for path in sorted((backend / folder).rglob("*.py")):
            for top in _top_level_imports(path):
                if top in sys.stdlib_module_names or top in local or top == "__future__":
                    continue
                if normalise(IMPORT_TO_DIST.get(top, top)) not in declared:
                    missing.add(top)
    return sorted(missing)


def find_problems(root):
    backend = Path(root) / "backend"
    problems = []
    for lock in LOCKS:
        path = backend / lock
        if not path.is_file():
            problems.append(f"backend/{lock}: missing (generate it with uv pip compile)")
            continue
        for line in unhashed_requirements(path.read_text(encoding="utf-8")):
            problems.append(f"backend/{lock}: no --hash for {line}")
    requirements_in = backend / "requirements.in"
    if not requirements_in.is_file():
        return [*problems, "backend/requirements.in: missing"]
    declared = declared_names(requirements_in.read_text(encoding="utf-8"))
    for module in undeclared_imports(backend, declared):
        problems.append(f"backend/requirements.in: imported module '{module}' is not declared")
    return problems


def main(argv=None):
    return run_cli(find_problems, argv)


if __name__ == "__main__":
    sys.exit(main())
