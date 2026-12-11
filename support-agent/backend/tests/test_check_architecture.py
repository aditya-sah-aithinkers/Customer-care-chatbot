"""Architecture check (FR1.1, FR1.4 rule part; NFR2.2): boundaries the code must keep."""

import sys
from pathlib import Path

import pytest

SUPPORT_AGENT = Path(__file__).resolve().parents[2]
CHECKS = SUPPORT_AGENT / "scripts" / "checks"
if not CHECKS.is_dir():
    pytest.skip("support-agent/scripts/checks is not in this tree", allow_module_level=True)
if str(CHECKS) not in sys.path:
    sys.path.insert(0, str(CHECKS))

import architecture  # noqa: E402

ROUTE = """from fastapi import APIRouter
{imports}
router = APIRouter()


@router.get("/page"{extra})
def page():
    return {body}
"""


def write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def tree(tmp_path):
    write(
        tmp_path,
        "backend/app/main.py",
        "from fastapi.staticfiles import StaticFiles\n"
        "app.mount('/', StaticFiles(directory='dist', html=True), name='static')\n",
    )
    write(tmp_path, "frontend/src/api/client.ts", "export const get = () => fetch('/api/x');\n")
    write(tmp_path, "frontend/src/hooks/useThing.ts", "import { get } from '../api/client';\n")
    write(tmp_path, "frontend/src/components/A.tsx", "import { get } from '../api/client';\n")
    return tmp_path


def test_current_tree_passes():
    assert architecture.find_violations(SUPPORT_AGENT) == []


def test_clean_fixture_passes_including_static_mount(tree):
    assert architecture.find_violations(tree) == []


def test_frontend_importing_backend_path_fails_and_names_file(tree):
    write(tree, "frontend/src/components/B.tsx", "import x from '../../../backend/app/schemas';\n")
    violations = architecture.find_violations(tree)
    assert len(violations) == 1
    assert "frontend/src/components/B.tsx" in violations[0]


def test_backend_importing_frontend_fails(tree):
    write(tree, "backend/agent/x.py", "from frontend.src import client\n")
    violations = architecture.find_violations(tree)
    assert len(violations) == 1
    assert "backend/agent/x.py" in violations[0]


def test_html_route_fails_and_names_route(tree):
    write(
        tree,
        "backend/app/api/page.py",
        ROUTE.format(
            imports="from fastapi.responses import HTMLResponse",
            extra="",
            body='HTMLResponse("<p>hi</p>")',
        ),
    )
    violations = architecture.find_violations(tree)
    assert len(violations) == 1
    assert "backend/app/api/page.py" in violations[0] and "page" in violations[0]


def test_text_html_response_fails(tree):
    write(
        tree,
        "backend/app/api/page.py",
        ROUTE.format(
            imports="from fastapi import Response",
            extra="",
            body='Response("<p/>", media_type="text/html")',
        ),
    )
    assert len(architecture.find_violations(tree)) == 1


def test_fetch_outside_api_and_hooks_fails_and_names_file(tree):
    write(tree, "frontend/src/components/C.tsx", "export const c = () => fetch('/api/c');\n")
    violations = architecture.find_violations(tree)
    assert len(violations) == 1
    assert "frontend/src/components/C.tsx" in violations[0]


def test_fetch_in_test_file_is_not_flagged(tree):
    write(tree, "frontend/src/components/C.test.tsx", "vi.stubGlobal('fetch', fetch(1));\n")
    write(tree, "frontend/src/test/setup.ts", "globalThis.fetch(1);\n")
    assert architecture.find_violations(tree) == []


def test_main_exits_one_and_prints_each_violation(tree, capsys):
    write(tree, "frontend/src/pages/P.tsx", "fetch('/x');\n")
    assert architecture.main([str(tree)]) == 1
    assert "frontend/src/pages/P.tsx" in capsys.readouterr().out
    write(tree, "frontend/src/pages/P.tsx", "export {};\n")
    assert architecture.main([str(tree)]) == 0
