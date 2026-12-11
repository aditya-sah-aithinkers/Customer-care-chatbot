"""`npm run typecheck` really checks frontend/src (FR1.3; NFR1.10).

Plants a uniquely named file with a type error, runs the typecheck and always removes it.
"""

import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[3] / "frontend"
NPM = shutil.which("npm")
if NPM is None or not (FRONTEND / "node_modules").is_dir():
    pytest.skip("needs npm and frontend/node_modules (run npm ci)", allow_module_level=True)


def typecheck():
    return subprocess.run(
        [NPM, "run", "typecheck"], cwd=FRONTEND, capture_output=True, text=True, timeout=300
    )


def plant(text):
    path = FRONTEND / "src" / f"__planted_type_error_{uuid.uuid4().hex[:8]}__.ts"
    path.write_text(text, encoding="utf-8")
    return path


def test_planted_type_error_fails_the_typecheck():
    path = plant("export const planted: number = 'not a number';\n")
    try:
        result = typecheck()
    finally:
        path.unlink()
    assert result.returncode != 0
    assert path.stem in result.stdout + result.stderr


def test_planted_strict_mode_error_fails_the_typecheck():
    path = plant("export function planted(value) {\n  return value;\n}\n")
    try:
        result = typecheck()
    finally:
        path.unlink()
    assert result.returncode != 0
    assert "implicitly has an 'any' type" in result.stdout + result.stderr


def test_clean_tree_passes_the_typecheck():
    result = typecheck()
    assert result.returncode == 0, result.stdout + result.stderr
    assert not list((FRONTEND / "src").glob("__planted_type_error_*"))
