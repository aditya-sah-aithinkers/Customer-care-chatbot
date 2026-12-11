"""Folder layout (FR2-FR4, FR6): where things live, and that no code works around it.

Only reads files in the project: no database, no Docker, no network.
"""

import json
import re
from pathlib import Path

SUPPORT_AGENT = Path(__file__).resolve().parents[2]
BACKEND = SUPPORT_AGENT / "backend"
FRONTEND_SRC = SUPPORT_AGENT / "frontend" / "src"

IGNORED_ANYWHERE = ("node_modules", ".venv", ".env", ".agents", "__pycache__", "coverage", "dist")
SYS_PATH_EDIT = re.compile(r"sys\.path\s*(\.\s*(insert|append|extend)\b|\+?=[^=]|\[)")
RETRIEVAL_MODULES = ("retriever.py", "chunker.py", "embedder.py")
MCP_SERVERS = ("orders", "payments", "shipping", "tickets", "knowledge")


def not_ignored(dockerignore_text):
    """Names that .dockerignore does not keep out of the build context at every depth."""
    lines = {line.strip().rstrip("/") for line in dockerignore_text.splitlines()}
    return [name for name in IGNORED_ANYWHERE if f"**/{name}" not in lines]


def sys_path_edits(root):
    return [
        path.relative_to(root).as_posix()
        for path in sorted(root.rglob("*.py"))
        if SYS_PATH_EDIT.search(path.read_text(encoding="utf-8"))
    ]


def test_dockerignore_keeps_local_files_out_of_the_build_context():
    path = SUPPORT_AGENT / ".dockerignore"
    assert path.is_file(), "support-agent/.dockerignore is missing"
    assert not_ignored(path.read_text(encoding="utf-8")) == []


def test_a_dockerignore_that_only_matches_the_root_is_reported():
    assert not_ignored("node_modules\n") == list(IGNORED_ANYWHERE)


def test_no_backend_file_edits_sys_path():
    assert sys_path_edits(BACKEND) == []


def test_a_sys_path_edit_is_found_and_a_read_is_not(tmp_path):
    (tmp_path / "bad.py").write_text("import sys\nsys.path.insert(0, 'x')\n", encoding="utf-8")
    (tmp_path / "ok.py").write_text("import sys\nprint(sys.path)\n", encoding="utf-8")
    assert sys_path_edits(tmp_path) == ["bad.py"]


def test_retrieval_code_lives_in_rag_and_not_with_the_servers():
    for name in RETRIEVAL_MODULES:
        assert (BACKEND / "rag" / name).is_file(), f"backend/rag/{name} is missing"
        assert not (BACKEND / "mcp_server" / name).exists(), f"backend/mcp_server/{name} is left"


def test_servers_json_starts_the_five_mcp_servers_by_module_name():
    servers = json.loads((BACKEND / "servers.json").read_text(encoding="utf-8"))["servers"]
    assert sorted(servers) == sorted(MCP_SERVERS)
    for name, entry in servers.items():
        assert entry["args"] == ["-m", f"mcp_server.{name}_server"]
        assert (BACKEND / "mcp_server" / f"{name}_server.py").is_file()


def test_backend_folders_are_packages():
    for folder in ("agent", "app", "app/api", "app/services", "db", "mcp_server", "rag"):
        assert (BACKEND / folder / "__init__.py").is_file(), f"backend/{folder} has no __init__.py"


def test_frontend_operator_components_are_named_for_their_feature():
    components = FRONTEND_SRC / "components"
    for name in ("DatabaseModal.tsx", "ResetModal.tsx"):
        assert (components / "operator" / name).is_file(), f"components/operator/{name} is missing"
    assert not (components / "modals").exists()


def test_the_accessibility_test_sits_with_the_other_test_files():
    assert (FRONTEND_SRC / "test" / "a11y.test.tsx").is_file()
    assert not (FRONTEND_SRC / "a11y.test.tsx").exists()
