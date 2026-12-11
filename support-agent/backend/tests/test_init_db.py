"""First-run-only database init (FR3.1, BR3.1-BR3.3, NFR8.6-NFR8.8, NFR9.4, NFR9.8, NFR9.9).

Integration tests against shop_test (conftest refuses any other database) with the hash
embedder. Each test arranges its own starting state and the module leaves shop_test fully
initialised, so the rest of the suite still finds its fixtures.
"""

import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest

BACKEND = Path(__file__).resolve().parents[1]
DB_DIR = BACKEND / "db"
if str(DB_DIR) not in sys.path:
    sys.path.insert(0, str(DB_DIR))

import init_db  # noqa: E402

MARKER = "init-db-marker@example.test"


@pytest.fixture(scope="module")
def database_url(seeded_database):
    assert init_db.DATABASE_URL == seeded_database  # conftest pointed DATABASE_URL at shop_test
    yield seeded_database
    init_db.run()  # leave a fully initialised database behind for the other test modules


def execute(url, statement, params=None):
    with psycopg.connect(url) as conn:
        cursor = conn.execute(statement, params)
        rows = cursor.fetchall() if cursor.description else None
        conn.commit()
    return rows


def count(url, table):
    return execute(url, f"SELECT count(*) FROM {table}")[0][0]


def existing_tables(url):
    rows = execute(
        url,
        "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()",
    )
    return {row[0] for row in rows}


def add_marker_customer(url):
    execute(
        url,
        "INSERT INTO customers(email, name) VALUES (%s, 'Init Marker') ON CONFLICT DO NOTHING",
        (MARKER,),
    )


def marker_present(url):
    return bool(execute(url, "SELECT 1 FROM customers WHERE email = %s", (MARKER,)))


def remove_marker(url):
    execute(url, "DELETE FROM customers WHERE email = %s", (MARKER,))


def events(caplog):
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("component=init")]


def test_expected_tables_come_from_schema_and_migrations():
    tables = init_db.expected_tables()
    for name in ("customers", "orders", "store_credits", "kb_chunks", "chat_turns", "demo_meta"):
        assert name in tables
    assert len(tables) == len(set(tables))


def test_expected_tables_follow_a_new_migration(tmp_path):
    (tmp_path / "schema.sql").write_text("CREATE TABLE alpha (id INT);", encoding="utf-8")
    (tmp_path / "migrations").mkdir()
    (tmp_path / "migrations" / "010_x.sql").write_text(
        "create table if not exists Beta (id INT);\nCREATE TABLE alpha (id INT);", encoding="utf-8"
    )
    assert init_db.expected_tables(tmp_path) == ["alpha", "beta"]


def test_empty_database_gets_full_init(database_url, caplog):
    caplog.set_level(logging.INFO)
    tables = ", ".join(init_db.expected_tables())
    execute(database_url, f"DROP TABLE IF EXISTS {tables} CASCADE")
    assert init_db.run()["seeded"] is True
    assert set(init_db.expected_tables()) <= existing_tables(database_url)
    assert count(database_url, "customers") > 0
    assert count(database_url, "kb_chunks") > 0
    found = events(caplog)
    assert any(e.startswith("component=init event=seeded") for e in found)
    assert any(e.startswith("component=init event=ingested") for e in found)


def test_second_run_changes_nothing_and_skips(database_url, caplog):
    init_db.run()
    add_marker_customer(database_url)
    before = {t: count(database_url, t) for t in ("customers", "orders", "kb_chunks", "refunds")}
    caplog.set_level(logging.INFO)
    try:
        assert init_db.main() == 0
        after = {t: count(database_url, t) for t in before}
        assert after == before
        assert marker_present(database_url)
        found = events(caplog)
        assert any(e.startswith("component=init event=skipped_seed") for e in found)
        assert any(e.startswith("component=init event=skipped_ingest") for e in found)
    finally:
        remove_marker(database_url)


def test_interrupted_init_missing_a_table_gets_full_reinit(database_url, caplog):
    init_db.run()
    add_marker_customer(database_url)
    execute(database_url, "DROP TABLE chat_turns")
    caplog.set_level(logging.INFO)
    result = init_db.run()
    assert result["seeded"] is True
    assert "chat_turns" in existing_tables(database_url)
    assert not marker_present(database_url)  # the shop data was re-seeded


def test_empty_knowledge_base_gets_ingest_only(database_url, caplog):
    init_db.run()
    add_marker_customer(database_url)
    customers_before = count(database_url, "customers")
    execute(database_url, "TRUNCATE kb_chunks RESTART IDENTITY")
    caplog.set_level(logging.INFO)
    try:
        result = init_db.run()
        assert result == {"seeded": False, "ingested": True}
        assert count(database_url, "kb_chunks") > 0
        assert count(database_url, "customers") == customers_before
        assert marker_present(database_url)
    finally:
        remove_marker(database_url)


def test_unreadable_policy_file_on_first_start_is_named_and_start_up_continues(
    database_url, caplog, tmp_path, monkeypatch, restore_kb
):
    """BR1.12, NFR8.10, NFR9.3: the other files load, the bad one is logged, exit 0."""
    import ingest

    work = tmp_path / "knowledge"
    shutil.copytree(BACKEND / "knowledge", work)
    (work / "zz_bad.md").write_bytes(b"# Bad\n\n## Rule\n\xff not UTF-8\n")
    monkeypatch.setattr(ingest, "KNOWLEDGE_DIR", work)
    init_db.run()
    execute(database_url, "TRUNCATE kb_chunks RESTART IDENTITY")
    caplog.set_level(logging.INFO)

    assert init_db.main() == 0
    files = len(list((BACKEND / "knowledge").glob("*.md")))
    sources = {row[0] for row in execute(database_url, "SELECT DISTINCT source FROM kb_chunks")}
    assert len(sources) == files and "zz_bad.md" not in sources
    ingested = [e for e in events(caplog) if e.startswith("component=init event=ingested")]
    assert len(ingested) == 1
    assert f"added={files}" in ingested[0] and "skipped=1" in ingested[0]
    assert "zz_bad.md" in ingested[0]


def test_unreachable_database_exits_non_zero_naming_the_step():
    env = dict(os.environ)
    env["DATABASE_URL"] = "postgresql://support:support@127.0.0.1:1/shop_test"
    process = subprocess.run(
        [sys.executable, str(DB_DIR / "init_db.py")],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    output = process.stdout + process.stderr
    assert process.returncode != 0
    assert "component=init event=failed step=inspect" in output
