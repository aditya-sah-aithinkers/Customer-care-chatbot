"""
First-run-only database init, run by the one-shot `init` service in docker-compose.yml.

    python db/init_db.py

- Seeds the shop (schema.sql, then every migration in name order) only when a table that
  schema.sql or a migration creates is missing: a brand-new database, or an earlier init that
  stopped half way. A fully initialised database is never re-seeded, so demo data survives.
- Loads the policy documents (plain ingest, never removes) only when kb_chunks is empty; an
  unreadable or empty policy file is named in the log and does not stop start-up.
- Exits 0 when the database is ready, non-zero naming the failed step otherwise.

Reuses seed.seed(), apply_migrations.main() and rag/ingest.run(); it does not copy them.
"""

import logging
import os
import re
import sys
from pathlib import Path

import psycopg

DB_DIR = Path(__file__).resolve().parent
BACKEND = DB_DIR.parent
if str(DB_DIR) not in sys.path:
    sys.path.insert(0, str(DB_DIR))

import apply_migrations  # noqa: E402  (loads .env like the other db scripts)
import seed  # noqa: E402

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://support:support@localhost:5432/shop")
CREATE_TABLE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE
)
log = logging.getLogger("init_db")


def expected_tables(db_dir: Path = DB_DIR) -> list[str]:
    """Every table schema.sql and the migrations create, in file order, without duplicates."""
    files = [db_dir / "schema.sql", *sorted((db_dir / "migrations").glob("*.sql"))]
    tables: list[str] = []
    for path in files:
        for name in CREATE_TABLE.findall(path.read_text(encoding="utf-8")):
            if name.lower() not in tables:
                tables.append(name.lower())
    return tables


def inspect(database_url: str) -> dict:
    """What the database holds now: missing expected tables and knowledge rows."""
    with psycopg.connect(database_url, connect_timeout=10) as conn:
        present = {
            row[0]
            for row in conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = current_schema()"
            )
        }
        rows = 0
        if "kb_chunks" in present:
            rows = conn.execute("SELECT count(*) FROM kb_chunks").fetchone()[0]
    return {"missing": [t for t in expected_tables() if t not in present], "knowledge_rows": rows}


def _ingest() -> dict:
    # Imported here: rag/ingest.py opens a connection pool on import.
    rag_dir = str(BACKEND / "rag")
    if rag_dir not in sys.path:
        sys.path.insert(0, rag_dir)
    import ingest

    return ingest.run()


class StepFailed(Exception):
    def __init__(self, step: str, error: BaseException):
        super().__init__(f"{step}: {error}")
        self.step = step
        self.error = error


def _step(name: str, action):
    try:
        return action()
    except Exception as exc:
        raise StepFailed(name, exc) from exc


def run(database_url: str | None = None) -> dict:
    """Bring the database to fully initialised. Returns what was done."""
    url = database_url or DATABASE_URL
    state = _step("inspect", lambda: inspect(url))
    seeded = bool(state["missing"])
    if seeded:
        _step("seed", lambda: seed.seed(url, apply_schema=True))
        _step("migrations", apply_migrations.main)
        log.info(
            "component=init event=seeded missing_before=%s tables=%d",
            ",".join(state["missing"]),
            len(expected_tables()),
        )
        state = _step("inspect", lambda: inspect(url))
    else:
        log.info("component=init event=skipped_seed tables=%d", len(expected_tables()))

    ingested = state["knowledge_rows"] == 0
    if ingested:
        report = _step("ingest", _ingest)
        # A skipped file is reported, never fatal: start-up continues (BR1.12, NFR8.10).
        log.info(
            "component=init event=ingested added=%d chunks=%d embedder=%s skipped=%d files=%s",
            report["added"],
            report["chunks_total"],
            report["embedder"],
            len(report["skipped"]),
            ",".join(f"{s['file']}({s['reason']})" for s in report["skipped"]) or "-",
        )
    else:
        log.info("component=init event=skipped_ingest chunks=%d", state["knowledge_rows"])
    return {"seeded": seeded, "ingested": ingested}


def main() -> int:
    try:
        run()
    except StepFailed as failure:
        error = f"{type(failure.error).__name__}: {failure.error}".strip()[:500]
        log.error("component=init event=failed step=%s error=%r", failure.step, error)
        return 1
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    sys.exit(main())
