"""Finds the policy passages that best match a question.

Hybrid search, because each method misses things the other catches:
  - vector search finds passages with the same MEANING ("send back a present" ~ "return a gift")
  - keyword search finds EXACT terms ("gift card", "100.00") that embeddings can blur
The two ranked lists are merged with Reciprocal Rank Fusion: a passage ranked high in
either list, or in both, comes out on top.

"confident" says whether the best passage is similar enough to trust. When it is False
the agent must NOT answer from memory: it should say it is not sure or escalate.
"""

import os
import re

from mcp_server.database import pool
from rag.embedder import STOPWORDS, get_embedder, to_pgvector

CANDIDATES = 10
RRF_K = 60

# Starting points only. Tune them with: python -m rag.eval_retrieval
DEFAULT_MIN_SIMILARITY = {"hash": 0.12, "fastembed": 0.55}


def min_similarity(embedder_name):
    env = os.getenv("RAG_MIN_SIMILARITY")
    if env:
        return float(env)
    return DEFAULT_MIN_SIMILARITY.get(embedder_name.split(":")[0], 0.5)


def _keyword_query(query):
    """'refund | pending | ...' for to_tsquery. Postgres does the stemming."""
    terms = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in STOPWORDS]
    return " | ".join(dict.fromkeys(terms))


def _run(cur, query, top_k):
    embedder = get_embedder()
    vec = to_pgvector(embedder.embed_query(query))

    cur.execute(
        """SELECT chunk_id, source, heading, content, 1 - (embedding <=> %s::vector) AS similarity
           FROM kb_chunks ORDER BY embedding <=> %s::vector LIMIT %s""",
        (vec, vec, CANDIDATES),
    )
    by_meaning = cur.fetchall()

    by_keywords = []
    tsq = _keyword_query(query)
    if tsq:
        cur.execute(
            """SELECT chunk_id, source, heading, content,
                      1 - (embedding <=> %s::vector) AS similarity
               FROM kb_chunks, to_tsquery('english', %s) AS q
               WHERE tsv @@ q
               ORDER BY ts_rank(tsv, q) DESC, embedding <=> %s::vector, source, position
               LIMIT %s""",
            (vec, tsq, vec, CANDIDATES),
        )
        by_keywords = cur.fetchall()

    fused = {}
    for label, rows in (("meaning", by_meaning), ("keywords", by_keywords)):
        for rank, row in enumerate(rows, start=1):
            entry = fused.setdefault(row["chunk_id"], {"row": row, "score": 0.0, "matched_by": []})
            entry["score"] += 1.0 / (RRF_K + rank)
            entry["matched_by"].append(label)

    ranked = sorted(fused.values(), key=lambda e: e["score"], reverse=True)[:top_k]
    results = [
        {
            "rank": i,
            "source": e["row"]["source"],
            "heading": e["row"]["heading"],
            "text": e["row"]["content"],
            "similarity": round(float(e["row"]["similarity"]), 3),
            "matched_by": e["matched_by"],
        }
        for i, e in enumerate(ranked, start=1)
    ]

    if not results:
        return {"status": "empty", "confident": False, "best_similarity": None, "results": []}
    best = max(r["similarity"] for r in results)
    confident = best >= min_similarity(embedder.name)
    return {
        "status": "confident" if confident else "low_confidence",
        "confident": confident,
        "best_similarity": best,
        "results": results,
    }


def search(query, top_k=4, cur=None):
    """Search the knowledge base. Pass an open cursor, or leave it out to use the pool."""
    if cur is not None:
        return _run(cur, query, top_k)
    with pool.connection() as conn:
        return _run(conn.cursor(), query, top_k)
