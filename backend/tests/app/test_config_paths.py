"""Backend and project roots (FR5.1, BR1.1-BR1.3).

BACKEND_ROOT must be the folder that holds servers.json and the app package, so the MCP
servers and the Reset scripts start from the right working folder. REPO_ROOT is its parent.
"""

from pathlib import Path

import pytest

from app import config

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_backend_root_holds_servers_json_and_app_package():
    assert config.BACKEND_ROOT == BACKEND_DIR
    assert (config.BACKEND_ROOT / "servers.json").is_file()
    assert (config.BACKEND_ROOT / "app" / "__init__.py").is_file()


def test_every_configured_mcp_script_exists_under_backend_root():
    import json

    servers = json.loads((config.BACKEND_ROOT / "servers.json").read_text(encoding="utf-8"))
    modules = []
    for entry in servers["servers"].values():
        flag, module = entry["args"]
        assert flag == "-m"
        modules.append(module)
    assert len(modules) == 5
    for module in modules:
        script = config.BACKEND_ROOT / f"{module.replace('.', '/')}.py"
        assert script.is_file(), module


def test_project_root_is_backend_parent():
    # The repository root in a checkout, / in the image (where nginx serves the UI instead).
    assert config.REPO_ROOT == BACKEND_DIR.parent
    assert config.REPO_ROOT == config.BACKEND_ROOT.parent


@pytest.fixture
def roots(tmp_path, monkeypatch):
    backend = tmp_path / "project" / "backend"
    backend.mkdir(parents=True)
    project = backend.parent
    monkeypatch.setattr(config, "BACKEND_ROOT", backend)
    monkeypatch.setattr(config, "REPO_ROOT", project)
    loaded = []
    monkeypatch.setattr(config, "load_dotenv", lambda path=None: loaded.append(path))
    return backend, project, loaded


def test_env_prefers_backend_file(roots):
    backend, project, loaded = roots
    (backend / ".env").write_text("A=1\n", encoding="utf-8")
    (project / ".env").write_text("A=2\n", encoding="utf-8")
    config.load_env()
    assert loaded == [backend / ".env"]


def test_env_falls_back_to_project_file(roots):
    _backend, project, loaded = roots
    (project / ".env").write_text("A=2\n", encoding="utf-8")
    config.load_env()
    assert loaded == [project / ".env"]


def test_env_without_any_file_uses_process_environment(roots):
    _backend, _project, loaded = roots
    config.load_env()
    assert loaded == [None]


def test_static_dir_is_project_frontend_dist_when_built(tmp_path, monkeypatch):
    dist = tmp_path / "frontend" / "dist"
    dist.mkdir(parents=True)
    monkeypatch.setattr(config, "REPO_ROOT", tmp_path)
    assert config.frontend_dist_dir() == dist


def test_static_dir_is_skipped_when_not_built(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPO_ROOT", tmp_path)
    assert config.frontend_dist_dir() is None
