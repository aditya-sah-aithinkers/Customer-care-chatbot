"""Shared embedding-model cache (FR3.1, BR3.4, NFR8.13).

fastembed's TextEmbedding is replaced by a recording stub, so nothing is downloaded.
"""

import sys
import types

import pytest

from rag import embedder


class RecordingTextEmbedding:
    calls: list[dict] = []

    def __init__(self, **kwargs):
        RecordingTextEmbedding.calls.append(kwargs)


@pytest.fixture
def stub_fastembed(monkeypatch):
    RecordingTextEmbedding.calls = []
    module = types.SimpleNamespace(TextEmbedding=RecordingTextEmbedding)
    monkeypatch.setitem(sys.modules, "fastembed", module)
    monkeypatch.setattr(embedder, "_cache", {})
    monkeypatch.setenv("EMBEDDING_PROVIDER", "fastembed")
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)
    return RecordingTextEmbedding.calls


def test_cache_path_setting_is_passed_as_cache_dir(stub_fastembed, monkeypatch, tmp_path):
    monkeypatch.setenv("FASTEMBED_CACHE_PATH", str(tmp_path))
    model = embedder.get_embedder()
    assert stub_fastembed == [{"model_name": embedder.DEFAULT_MODEL, "cache_dir": str(tmp_path)}]
    assert model.name == f"fastembed:{embedder.DEFAULT_MODEL}"


def test_without_cache_path_no_cache_dir_is_passed(stub_fastembed, monkeypatch):
    monkeypatch.delenv("FASTEMBED_CACHE_PATH", raising=False)
    embedder.get_embedder()
    assert stub_fastembed == [{"model_name": embedder.DEFAULT_MODEL}]


def test_empty_cache_path_counts_as_unset(stub_fastembed, monkeypatch):
    monkeypatch.setenv("FASTEMBED_CACHE_PATH", "")
    embedder.get_embedder()
    assert stub_fastembed == [{"model_name": embedder.DEFAULT_MODEL}]


def test_hash_provider_never_touches_fastembed(stub_fastembed, monkeypatch, tmp_path):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hash")
    monkeypatch.setenv("FASTEMBED_CACHE_PATH", str(tmp_path))
    model = embedder.get_embedder()
    assert model.name == "hash"
    assert stub_fastembed == []
