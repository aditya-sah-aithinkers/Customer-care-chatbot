"""Folder layout (FR2-FR4, FR6): where things live, and that no code works around it.

Only reads files in the project: no database, no Docker, no network.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FRONTEND_SRC = ROOT / "frontend" / "src"

# The app used to live in a folder of this name; the Compose project keeps it (FR2.1).
OLD_NAME = "support-agent"
# The only tracked lines outside aidlc/ that may still use it: names, not paths. "" = any line.
ALLOWED_OLD_NAME = {
    "docker-compose.yml": f"name: {OLD_NAME}",
    "backend/pyproject.toml": f'name = "{OLD_NAME}-backend"',
    "backend/app/main.py": f"{OLD_NAME} backend API",
    "backend/app/schemas.py": f"{OLD_NAME} HTTP API",
    "docs/research/project-structure-and-competitors.md": "",  # records the decision history
    "scripts/tests/test_layout.py": "",
}

IGNORED_ANYWHERE = ("node_modules", ".venv", ".env", ".agents", "__pycache__", "coverage", "dist")
SYS_PATH_EDIT = re.compile(r"sys\.path\s*(\.\s*(insert|append|extend)\b|\+?=[^=]|\[)")
RETRIEVAL_MODULES = ("retriever.py", "chunker.py", "embedder.py")
MCP_SERVERS = ("orders", "payments", "shipping", "tickets", "knowledge")
NOT_THE_APP = ("aidlc", ".git", ".github", ".githooks")


def not_ignored(dockerignore_text):
    """Names that .dockerignore does not keep out of the build context at every depth."""
    lines = {line.strip().rstrip("/") for line in dockerignore_text.splitlines()}
    return [name for name in IGNORED_ANYWHERE if f"**/{name}" not in lines]


def in_the_context(dockerignore_text):
    """Top-level folders that are not the app but would still be sent to the image build."""
    lines = {line.strip().rstrip("/") for line in dockerignore_text.splitlines()}
    return [name for name in NOT_THE_APP if name not in lines]


def sys_path_edits(root):
    return [
        path.relative_to(root).as_posix()
        for path in sorted(root.rglob("*.py"))
        if SYS_PATH_EDIT.search(path.read_text(encoding="utf-8"))
    ]


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, encoding="utf-8", timeout=60
    )


def unexpected_old_name(hits):
    """`path:number:line` hits of the old folder name that the allowed list does not cover."""
    found = []
    for hit in hits:
        path, _, line = hit.split(":", 2)
        allowed = ALLOWED_OLD_NAME.get(path)
        if allowed is None or allowed not in line:
            found.append(hit)
    return found


def test_the_app_folders_and_readme_are_at_the_top():
    for folder in ("frontend", "backend", "infra", "docs", "scripts"):
        assert (ROOT / folder).is_dir(), f"{folder}/ is missing"
    for name in ("README.md", "AGENTS.md", "CLAUDE.md", "docker-compose.yml"):
        assert (ROOT / name).is_file(), f"{name} is missing"
    assert (ROOT / ".githooks").is_dir(), "the app folder is not the top of the repository"


def test_the_old_app_folder_is_gone():
    top = Path(git("rev-parse", "--show-toplevel").stdout.strip())
    assert not (top / OLD_NAME).exists()


def test_the_compose_project_name_keeps_the_existing_volumes():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert re.search(rf"^name: {OLD_NAME}$", compose, re.M), "docker-compose.yml has no fixed name"


def test_readme_has_setup_and_a_structure_map():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "\n## Setup\n" in text
    structure = text.partition("\n## Folder map\n")[2].split("\n## ")[0]
    for folder in ("frontend/", "backend/", "infra/", "docs/"):
        assert f"| `{folder}` |" in structure, f"the folder map has no row for {folder}"


def test_only_names_still_use_the_old_folder_name():
    result = git(
        "grep", "-I", "-n", "--full-name", "-F", OLD_NAME, "--", ":(top)", ":(top,exclude)aidlc"
    )
    assert result.returncode in (0, 1), result.stderr
    assert unexpected_old_name(result.stdout.splitlines()) == []


def test_a_path_or_an_unlisted_file_with_the_old_name_is_reported():
    hits = [
        f"docker-compose.yml:1:name: {OLD_NAME}",
        f"backend/pyproject.toml:3:# run from {OLD_NAME}/",
        f".githooks/pre-push:5:bash {OLD_NAME}/scripts/check.sh",
    ]
    assert unexpected_old_name(hits) == hits[1:]


def test_dockerignore_keeps_local_files_out_of_the_build_context():
    path = ROOT / ".dockerignore"
    assert path.is_file(), ".dockerignore is missing"
    assert not_ignored(path.read_text(encoding="utf-8")) == []


def test_a_dockerignore_that_only_matches_the_root_is_reported():
    assert not_ignored("node_modules\n") == list(IGNORED_ANYWHERE)


def test_dockerignore_keeps_the_repository_folders_out_of_the_build_context():
    assert in_the_context((ROOT / ".dockerignore").read_text(encoding="utf-8")) == []


def test_a_repository_folder_missing_from_dockerignore_is_reported():
    assert in_the_context("aidlc/\n.git\n") == [".github", ".githooks"]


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
