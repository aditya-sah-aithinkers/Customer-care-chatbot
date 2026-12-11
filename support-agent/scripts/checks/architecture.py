"""Architecture check (FR1.1, FR1.4 rule part): the frontend/backend boundaries.

    python scripts/checks/architecture.py [support-agent folder]

Rules, one output line per violation, exit 1 when any is found:
  - no frontend file imports a backend/ path;
  - no backend module imports from frontend;
  - no backend route returns HTML (HTMLResponse or text/html); the built-bundle
    StaticFiles mount in main.py is not a route and is allowed;
  - only src/api/ and src/hooks/ call fetch( (test files excepted).
"""

import ast
import re
import sys

from check_common import SKIP_DIRS, run_cli, walk

# Backend tests may build fixtures that break these rules on purpose.
BACKEND_SKIP = SKIP_DIRS | {"tests"}
TS_IMPORT = re.compile(r"""(?:from|import|require\()\s*['"]([^'"]+)['"]""")
FETCH_CALL = re.compile(r"(?<![\w.])fetch\(")
FETCH_ALLOWED = ("frontend/src/api/", "frontend/src/hooks/", "frontend/src/test/")
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "api_route", "route"}


def is_test_file(rel):
    return re.search(r"\.(test|spec)\.tsx?$", rel) is not None


def frontend_violations(root):
    for path, rel in walk(root, "frontend/src", {".ts", ".tsx"}):
        text = path.read_text(encoding="utf-8")
        for spec in TS_IMPORT.findall(text):
            if "backend/" in spec or spec.rstrip("/").endswith("backend"):
                yield f"{rel}: imports backend path '{spec}'"
        if FETCH_CALL.search(text) and not rel.startswith(FETCH_ALLOWED) and not is_test_file(rel):
            yield f"{rel}: calls fetch( outside src/api/ and src/hooks/"


def _imports_frontend(node):
    if isinstance(node, ast.Import):
        return any(a.name.split(".")[0] == "frontend" for a in node.names)
    if isinstance(node, ast.ImportFrom) and node.module:
        return node.module.split(".")[0] == "frontend"
    return False


def _is_route(func):
    for deco in func.decorator_list:
        target = deco.func if isinstance(deco, ast.Call) else deco
        if isinstance(target, ast.Attribute) and target.attr in ROUTE_METHODS:
            return True
    return False


def _returns_html(func):
    for node in ast.walk(func):
        if isinstance(node, ast.Name) and node.id == "HTMLResponse":
            return True
        if isinstance(node, ast.Attribute) and node.attr == "HTMLResponse":
            return True
        if isinstance(node, ast.Constant) and node.value == "text/html":
            return True
    return False


def backend_violations(root):
    for path, rel in walk(root, "backend", {".py"}, BACKEND_SKIP):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if _imports_frontend(node):
                yield f"{rel}:{node.lineno}: backend imports from frontend"
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_route(node):
                if _returns_html(node):
                    yield f"{rel}: route '{node.name}' returns HTML (backend serves JSON/SSE only)"


def find_violations(root):
    return [*frontend_violations(root), *backend_violations(root)]


def main(argv=None):
    return run_cli(find_violations, argv)


if __name__ == "__main__":
    sys.exit(main())
