"""Hashed Python lock files and declared imports (FR11.4; NFR7.1, NFR7.3, NFR7.9)."""

import sys
from pathlib import Path

import pytest

SUPPORT_AGENT = Path(__file__).resolve().parents[2]
CHECKS = SUPPORT_AGENT / "scripts" / "checks"
if not (CHECKS / "lockfiles.py").is_file():
    # The backend image holds backend/ only; the checks run on the host and in CI.
    pytest.skip("support-agent/scripts/checks is not in this tree", allow_module_level=True)
if str(CHECKS) not in sys.path:
    sys.path.insert(0, str(CHECKS))

import lockfiles  # noqa: E402

BACKEND = SUPPORT_AGENT / "backend"


def _read(name):
    return (BACKEND / name).read_text(encoding="utf-8")


def _fake_project(tmp_path, runtime_lock, dev_lock="x==1 \\\n    --hash=sha256:a\n"):
    backend = tmp_path / "backend"
    for folder in lockfiles.SOURCE_DIRS:
        (backend / folder).mkdir(parents=True)
    (backend / "requirements.in").write_text("fastapi\n")
    (backend / "requirements.txt").write_text(runtime_lock)
    (backend / "requirements-dev.txt").write_text(dev_lock)
    return tmp_path


def test_runtime_lock_is_fully_hashed():
    assert lockfiles.unhashed_requirements(_read("requirements.txt")) == []


def test_dev_lock_is_fully_hashed():
    assert lockfiles.unhashed_requirements(_read("requirements-dev.txt")) == []


def test_requirements_in_declares_httpx():
    assert "httpx" in lockfiles.declared_names(_read("requirements.in"))


def test_every_third_party_import_is_declared():
    declared = lockfiles.declared_names(_read("requirements.in"))
    assert lockfiles.undeclared_imports(BACKEND, declared) == []


def test_check_modules_never_shadow_backend_modules():
    # The tests put scripts/checks on sys.path; a shared name (such as common.py, which
    # mcp_server also has) would replace the backend module for the rest of the session.
    backend_names = {p.stem for p in BACKEND.rglob("*.py") if ".venv" not in p.parts}
    check_names = {p.stem for p in CHECKS.glob("*.py")}
    assert backend_names & check_names == set()


def test_current_tree_passes_the_check():
    assert lockfiles.main([str(SUPPORT_AGENT)]) == 0


def test_unhashed_fixture_line_fails_and_is_named():
    lock = "fastapi==0.115.0 \\\n    --hash=sha256:aaa\nuvicorn==0.30.0\n# comment\n"
    assert lockfiles.unhashed_requirements(lock) == ["uvicorn==0.30.0"]


def test_declared_names_drop_extras_pins_and_markers():
    text = "mcp[cli]<2\npsycopg[binary,pool]\npython_dotenv==1.0 ; python_version>'3'\n-r x.in\n"
    assert lockfiles.declared_names(text) == {"mcp", "psycopg", "python-dotenv"}


def test_undeclared_import_is_reported(tmp_path):
    root = _fake_project(tmp_path, "fastapi==1 \\\n    --hash=sha256:a\n")
    source = "import yaml\nimport os\nfrom app import y\nimport dotenv\nfrom . import z\n"
    (root / "backend" / "app" / "x.py").write_text(source)
    declared = {"fastapi", "python-dotenv"}
    assert lockfiles.undeclared_imports(root / "backend", declared) == ["yaml"]


def test_unhashed_lock_fails_the_check_and_names_the_line(tmp_path, capsys):
    root = _fake_project(tmp_path, "fastapi==1.0\n")
    assert lockfiles.main([str(root)]) == 1
    assert "backend/requirements.txt: no --hash for fastapi==1.0" in capsys.readouterr().out


def test_missing_lock_and_requirements_in_fail_loudly(tmp_path):
    root = _fake_project(tmp_path, "")
    (root / "backend" / "requirements-dev.txt").unlink()
    (root / "backend" / "requirements.in").unlink()
    problems = lockfiles.find_problems(root)
    assert any("requirements-dev.txt: missing" in p for p in problems)
    assert any("requirements.in: missing" in p for p in problems)
