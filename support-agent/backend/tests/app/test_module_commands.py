"""Backend commands run as modules from backend/ (folder-structure FR4.3, FR4.4).

Only `--help`, a stubbed launcher and the embedder warm-up: no model call, no data change.
"""

import importlib
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from mcp_server import knowledge_server
from rag import embedder

BACKEND = Path(__file__).resolve().parents[2]
MODULES = ("agent.chat", "agent.check_llm", "db.seed", "rag.ingest", "rag.eval_retrieval")


@pytest.mark.parametrize("module", MODULES)
def test_documented_module_command_starts(module):
    assert importlib.import_module(module).main
    result = subprocess.run(
        [sys.executable, "-m", module, "--help"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout


def test_check_llm_run_as_a_file_restarts_as_a_module(monkeypatch):
    """`python agent/check_llm.py` is what the model error messages tell the user to run."""
    started = []

    def fake_run(command, **options):
        started.append((command[1:], options["cwd"]))
        return SimpleNamespace(returncode=3)

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["agent/check_llm.py", "--list-models"])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(BACKEND / "agent" / "check_llm.py"), run_name="__main__")

    assert stopped.value.code == 3
    assert started == [(["-m", "agent.check_llm", "--list-models"], BACKEND)]


def test_knowledge_server_warm_up_loads_the_embedder(monkeypatch):
    queries = []
    fake = SimpleNamespace(embed_query=queries.append)
    monkeypatch.setattr(embedder, "get_embedder", lambda: fake)
    knowledge_server.warm_up()
    assert queries == ["warm up"]


def test_a_failed_warm_up_is_reported_and_does_not_stop_the_server(monkeypatch, capsys):
    def broken():
        raise RuntimeError("model download failed")

    monkeypatch.setattr(embedder, "get_embedder", broken)
    knowledge_server.warm_up()
    assert "embedder warm-up failed: model download failed" in capsys.readouterr().err
