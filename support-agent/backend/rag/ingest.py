"""
Load the documents in knowledge/ into the database so they can be searched.

    python rag/ingest.py                        # add new and changed files; never removes
    python rag/ingest.py --sync                 # also remove chunks of deleted files
    python rag/ingest.py --sync --allow-empty   # let a sync empty the knowledge base
    python rag/ingest.py --sync --rebuild       # re-embed every file (only with --sync)

Run it again whenever you edit a document or switch EMBEDDING_PROVIDER. Set KNOWLEDGE_DIR to
read another folder. First run with the default fastembed provider downloads the model
(about 130 MB).

Exit codes: 0 all files processed, 1 refused or a file skipped, 2 usage error,
3 the run failed and was rolled back.
"""

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))

from chunker import chunk_markdown  # noqa: E402
from embedder import get_embedder, to_pgvector  # noqa: E402

from database import pool  # noqa: E402

KNOWLEDGE_DIR = Path(os.getenv("KNOWLEDGE_DIR") or ROOT / "knowledge")
# One key for every run that changes kb_chunks: a second run waits for the first (BR1.11).
KB_LOCK_KEY = 7_302_023_001
EMPTY_REASON = "empty"


class UsageError(ValueError):
    """The options make no sense together (for example --rebuild without --sync)."""


def _hash(chunk):
    return hashlib.sha256(f"{chunk['heading']}\n{chunk['content']}".encode()).hexdigest()


def read_policy_files(knowledge_dir):
    """(readable, skipped): readable is [(name, text)], skipped is [{file, reason}].

    Only *.md files directly inside the folder; a missing folder has no files (NFR5.3).
    Strict UTF-8; an unreadable or whitespace-only file is skipped (BR1.6, BR1.7).
    """
    folder = Path(knowledge_dir)
    paths = sorted(p for p in folder.glob("*.md") if p.is_file()) if folder.is_dir() else []
    readable, skipped = [], []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except UnicodeDecodeError as err:
            skipped.append({"file": path.name, "reason": f"not valid UTF-8 ({err.reason})"})
            continue
        except OSError as err:
            skipped.append({"file": path.name, "reason": f"unreadable ({err.strerror or err})"})
            continue
        if not text.strip():
            skipped.append({"file": path.name, "reason": EMPTY_REASON})
            continue
        readable.append((path.name, text))
    return readable, skipped


def _stored(cur, name):
    cur.execute(
        "SELECT position, content_hash, embedder FROM kb_chunks"
        " WHERE source = %s ORDER BY position",
        (name,),
    )
    return cur.fetchall()


def _classify(existing, hashes, embedder_name, rebuild):
    """added, unchanged or reindexed for one readable file (BR1.3, BR1.4, BR1.10)."""
    if not existing:
        return "added"
    same = [(r["position"], r["content_hash"]) for r in existing] == list(enumerate(hashes))
    if same and not rebuild and all(r["embedder"] == embedder_name for r in existing):
        return "unchanged"
    return "reindexed"


def _store(cur, name, chunks, hashes, embedder):
    cur.execute("DELETE FROM kb_chunks WHERE source = %s", (name,))
    vectors = embedder.embed_documents([f"{c['heading']}\n{c['content']}" for c in chunks])
    for pos, (chunk, digest, vec) in enumerate(zip(chunks, hashes, vectors, strict=True)):
        cur.execute(
            "INSERT INTO kb_chunks (source, position, heading, content, content_hash,"
            " embedder, embedding) VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
            (
                name,
                pos,
                chunk["heading"],
                chunk["content"],
                digest,
                embedder.name,
                to_pgvector(vec),
            ),
        )


def _index_files(cur, readable, embedder, rebuild, report):
    for name, text in readable:
        chunks = chunk_markdown(text)
        hashes = [_hash(c) for c in chunks]
        outcome = _classify(_stored(cur, name), hashes, embedder.name, rebuild)
        report[outcome] += 1
        if outcome != "unchanged":
            _store(cur, name, chunks, hashes, embedder)


def _orphaned_sources(cur, present):
    """Sources with chunks but no file in this run (skipped files count as present)."""
    cur.execute(
        "SELECT DISTINCT source FROM kb_chunks WHERE NOT (source = ANY(%s)) ORDER BY source",
        (sorted(present),),
    )
    return [row["source"] for row in cur.fetchall()]


def _remove_orphans(cur, report):
    """Sync only: delete every chunk of the orphaned sources (BR1.2)."""
    if report["orphaned"]:
        cur.execute("DELETE FROM kb_chunks WHERE source = ANY(%s)", (report["orphaned"],))
    report["removed"] = len(report["orphaned"])


def new_report(mode, embedder_name, skipped):
    return {
        "mode": mode,
        "embedder": embedder_name,
        "added": 0,
        "reindexed": 0,
        "unchanged": 0,
        "removed": 0,
        "skipped": skipped,
        "orphaned": [],
        "refused": None,
        "chunks_total": 0,
    }


def run(knowledge_dir=None, *, sync=False, allow_empty=False, rebuild=False, embedder=None):
    """One ingest or sync run in one transaction under the KB lock. Returns the SyncReport.

    Plain ingest adds and re-indexes but never deletes (BR1.1); only sync removes the chunks
    of sources with no file (BR1.2), and refuses when no file is readable unless allow_empty
    (BR1.5). Any error rolls the whole run back (BR1.9).
    """
    if rebuild and not sync:
        raise UsageError("--rebuild re-embeds everything and is only allowed with --sync")
    folder = Path(knowledge_dir or KNOWLEDGE_DIR)
    embedder = embedder or get_embedder()
    readable, skipped = read_policy_files(folder)
    report = new_report("sync" if sync else "ingest", embedder.name, skipped)

    with pool.connection() as conn:
        with conn.transaction():
            cur = conn.cursor()
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (KB_LOCK_KEY,))
            present = {name for name, _ in readable} | {s["file"] for s in skipped}
            report["orphaned"] = _orphaned_sources(cur, present)
            if sync and not readable and not allow_empty:
                report["refused"] = (
                    f"no readable policy file in {folder};"
                    " pass --allow-empty to empty the knowledge base"
                )
            else:
                _index_files(cur, readable, embedder, rebuild, report)
                if sync:
                    _remove_orphans(cur, report)
            cur.execute("SELECT count(*) AS n FROM kb_chunks")
            report["chunks_total"] = cur.fetchone()["n"]
    return report


def format_report(report):
    """The printed report (functional-spec W2 format, NFR9.2)."""
    lines = [
        f"Embedder: {report['embedder']}  Mode: {report['mode']}",
        f"added {report['added']} | re-indexed {report['reindexed']}"
        f" | unchanged {report['unchanged']} | removed {report['removed']}"
        f" | skipped {len(report['skipped'])} | chunks now {report['chunks_total']}",
    ]
    lines += [f"skipped: {s['file']} ({s['reason']})" for s in report["skipped"]]
    if report["mode"] == "ingest":
        lines += [f"no file (run kb-sync to remove): {src}" for src in report["orphaned"]]
    elif report["removed"]:
        lines += [f"removed: {src}" for src in report["orphaned"]]
    if report["refused"]:
        lines.append(f"refused: {report['refused']}")
    return "\n".join(lines)


def exit_code(report):
    """0 all files processed; 1 refused or a file skipped (NFR8.12)."""
    return 1 if report["refused"] or report["skipped"] else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Load knowledge/*.md into kb_chunks.")
    parser.add_argument("--sync", action="store_true", help="also remove chunks of deleted files")
    parser.add_argument(
        "--allow-empty", action="store_true", help="let a sync empty the knowledge base"
    )
    parser.add_argument("--rebuild", action="store_true", help="re-embed every file (with --sync)")
    args = parser.parse_args(argv)
    if args.rebuild and not args.sync:
        parser.error("--rebuild is only allowed with --sync")  # exits 2
    try:
        report = run(sync=args.sync, allow_empty=args.allow_empty, rebuild=args.rebuild)
    except Exception as err:
        print(f"ingest failed, nothing was changed: {type(err).__name__}: {err}", file=sys.stderr)
        return 3
    print(format_report(report))
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
