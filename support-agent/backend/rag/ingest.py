"""
Load the documents in knowledge/ into the database so they can be searched.

    python rag/ingest.py             # only re-embeds files that changed
    python rag/ingest.py --rebuild   # wipe the knowledge base and embed everything again

Run it again whenever you edit a document or switch EMBEDDING_PROVIDER.
First run with the default fastembed provider downloads the model (about 130 MB).
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))

from chunker import chunk_markdown  # noqa: E402
from db import pool  # noqa: E402
from embedder import get_embedder, to_pgvector  # noqa: E402

KNOWLEDGE_DIR = ROOT / "knowledge"


def _hash(chunk):
    return hashlib.sha256(f"{chunk['heading']}\n{chunk['content']}".encode()).hexdigest()


def run(knowledge_dir=KNOWLEDGE_DIR, rebuild=False):
    files = sorted(Path(knowledge_dir).glob("*.md"))
    embedder = get_embedder()
    stats = {"embedder": embedder.name, "files": len(files), "chunks": 0,
             "embedded_chunks": 0, "unchanged_files": 0, "removed_files": 0}

    with pool.connection() as conn:
        with conn.transaction():
            cur = conn.cursor()
            if rebuild:
                cur.execute("TRUNCATE kb_chunks RESTART IDENTITY")

            names = [f.name for f in files]
            cur.execute("SELECT DISTINCT source FROM kb_chunks WHERE NOT (source = ANY(%s))", (names,))
            stats["removed_files"] = len(cur.fetchall())
            cur.execute("DELETE FROM kb_chunks WHERE NOT (source = ANY(%s))", (names,))

            for path in files:
                chunks = chunk_markdown(path.read_text(encoding="utf-8"))
                hashes = [_hash(c) for c in chunks]
                stats["chunks"] += len(chunks)

                cur.execute("SELECT position, content_hash, embedder FROM kb_chunks"
                            " WHERE source = %s ORDER BY position", (path.name,))
                existing = cur.fetchall()
                unchanged = (
                    [(r["position"], r["content_hash"]) for r in existing] == list(enumerate(hashes))
                    and all(r["embedder"] == embedder.name for r in existing))
                if unchanged:
                    stats["unchanged_files"] += 1
                    continue

                cur.execute("DELETE FROM kb_chunks WHERE source = %s", (path.name,))
                texts = [f"{c['heading']}\n{c['content']}" for c in chunks]
                vectors = embedder.embed_documents(texts)
                for pos, (chunk, digest, vec) in enumerate(zip(chunks, hashes, vectors)):
                    cur.execute(
                        "INSERT INTO kb_chunks (source, position, heading, content, content_hash,"
                        " embedder, embedding) VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                        (path.name, pos, chunk["heading"], chunk["content"], digest,
                         embedder.name, to_pgvector(vec)))
                stats["embedded_chunks"] += len(chunks)
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true", help="wipe and re-embed everything")
    args = parser.parse_args()
    stats = run(rebuild=args.rebuild)
    print(f"Embedder: {stats['embedder']}")
    print(f"{stats['files']} files, {stats['chunks']} chunks | embedded {stats['embedded_chunks']}"
          f" | unchanged files {stats['unchanged_files']} | removed files {stats['removed_files']}")
    if stats["files"] == 0:
        print("No .md files found in knowledge/")


if __name__ == "__main__":
    main()
