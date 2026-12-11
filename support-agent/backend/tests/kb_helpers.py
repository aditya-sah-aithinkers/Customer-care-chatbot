"""Test helpers for the knowledge base (u3): a counting fake embedder and chunk snapshots."""

import threading
import time
from pathlib import Path

from rag.embedder import DIM, HashEmbedder

REAL_KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "knowledge"


class CountingEmbedder:
    """A fake embedder with its own name and 384-wide vectors that counts what it embeds.

    `fail_on_call=n` makes the n-th call to embed_documents raise (1-based), to test rollback.
    `delay` seconds per call keeps a run inside its transaction long enough for two runs to
    really overlap. Thread-safe, so two ingest runs can share one instance.
    """

    name = "fake-counting"

    def __init__(self, fail_on_call=None, delay=0.0):
        self._vectors = HashEmbedder()
        self._lock = threading.Lock()
        self.fail_on_call = fail_on_call
        self.delay = delay
        self.calls = 0
        self.texts = []

    def embed_documents(self, texts):
        texts = list(texts)
        time.sleep(self.delay)
        with self._lock:
            self.calls += 1
            if self.fail_on_call is not None and self.calls == self.fail_on_call:
                raise RuntimeError(f"fake embedder failed on call {self.calls}")
            self.texts.extend(texts)
        vectors = self._vectors.embed_documents(texts)
        assert all(len(v) == DIM for v in vectors)
        return vectors

    def embed_query(self, text):
        return self._vectors.embed_query(text)


def chunk_rows(conn, source=None):
    """(source, position, content_hash, embedder) of the stored chunks, in a stable order."""
    query = "SELECT source, position, content_hash, embedder FROM kb_chunks"
    params = ()
    if source is not None:
        query += " WHERE source = %s"
        params = (source,)
    rows = conn.execute(query + " ORDER BY source, position", params).fetchall()
    return [(r["source"], r["position"], r["content_hash"], r["embedder"]) for r in rows]


def sources(conn):
    rows = conn.execute("SELECT DISTINCT source FROM kb_chunks ORDER BY source").fetchall()
    return [r["source"] for r in rows]


def write_policy(folder, name, title, body):
    """A small, well-formed policy file with two sections, so it chunks into real passages."""
    folder.mkdir(parents=True, exist_ok=True)
    text = f"# {title}\n\n## Rule\n{body}\n\n## Details\nThis section explains {title.lower()}.\n"
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path
