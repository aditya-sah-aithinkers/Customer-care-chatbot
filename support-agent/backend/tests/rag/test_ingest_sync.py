"""Ingest and kb-sync (u3: FR4.2, FR4.3; BR1.1-BR1.11; NFR5.3, NFR8.2-NFR8.12, NFR9.2).

Integration tests against shop_test: knowledge folders are built in tmp_path, never in the
repository's knowledge/ folder. Every test that changes kb_chunks uses `restore_kb`, which
re-syncs the real folder afterwards. CountingEmbedder has its own name, so the first run with
it re-indexes every file (BR1.3).
"""

import os
import subprocess
import sys
import threading

import pytest
from kb_helpers import REAL_KNOWLEDGE_DIR, CountingEmbedder, chunk_rows, sources, write_policy

from rag import ingest

pytestmark = pytest.mark.usefixtures("restore_kb")
BACKEND = REAL_KNOWLEDGE_DIR.parent
REAL_FILES = sorted(p.name for p in REAL_KNOWLEDGE_DIR.glob("*.md"))


@pytest.fixture
def folder(tmp_path):
    work = tmp_path / "knowledge"
    write_policy(work, "alpha.md", "Alpha policy", "Alpha orders ship in two days.")
    write_policy(work, "beta.md", "Beta policy", "Beta orders can be returned in 10 days.")
    return work


def run(folder, **options):
    options.setdefault("embedder", CountingEmbedder())
    return ingest.run(folder, **options)


# ------------------------------------------------------------- add / change ---


def test_sync_adds_new_files_and_reports_every_field(db, folder):
    report = run(folder, sync=True)
    assert report["mode"] == "sync" and report["embedder"] == "fake-counting"
    assert (report["added"], report["reindexed"], report["unchanged"]) == (2, 0, 0)
    assert report["skipped"] == [] and report["refused"] is None
    assert sources(db) == ["alpha.md", "beta.md"]
    assert report["chunks_total"] == len(chunk_rows(db))


def test_changed_file_is_reindexed_alone_and_a_second_run_embeds_nothing(db, folder):
    embedder = CountingEmbedder()
    run(folder, sync=True, embedder=embedder)
    with open(folder / "beta.md", "a", encoding="utf-8") as f:
        f.write("\n## Gift cards\nBeta gift cards cannot be returned.\n")
    embedder.texts.clear()
    changed = run(folder, sync=True, embedder=embedder)
    assert (changed["added"], changed["reindexed"], changed["unchanged"]) == (0, 1, 1)
    assert embedder.texts and all("Beta" in t for t in embedder.texts)
    assert not any("Alpha" in t for t in embedder.texts)

    embedder.texts.clear()
    again = run(folder, sync=True, embedder=embedder)
    assert (again["added"], again["reindexed"], again["unchanged"]) == (0, 0, 2)
    assert embedder.texts == []


# ---------------------------------------------------------- remove / keep ---


def test_plain_ingest_keeps_chunks_of_a_deleted_file_and_lists_it(db, folder):
    run(folder, sync=True)
    beta_before = chunk_rows(db, "beta.md")
    (folder / "beta.md").unlink()
    report = run(folder)
    assert report["mode"] == "ingest" and report["removed"] == 0
    assert report["orphaned"] == ["beta.md"]
    assert chunk_rows(db, "beta.md") == beta_before


def test_sync_removes_chunks_of_a_deleted_file(db, folder):
    run(folder, sync=True)
    (folder / "beta.md").unlink()
    report = run(folder, sync=True)
    assert report["removed"] == 1 and report["orphaned"] == ["beta.md"]
    assert chunk_rows(db, "beta.md") == []
    assert sources(db) == ["alpha.md"]


@pytest.mark.parametrize("case", ["empty", "missing", "only_bad"])
def test_sync_without_a_readable_file_is_refused_and_removes_nothing(db, folder, tmp_path, case):
    run(folder, sync=True)
    before = chunk_rows(db)
    target = tmp_path / case
    if case == "empty":
        target.mkdir()
    elif case == "only_bad":
        target.mkdir()
        (target / "alpha.md").write_bytes(b"# Alpha\n\n## Rule\n\xff\xfe broken\n")
        (target / "beta.md").write_text("   \n\n", encoding="utf-8")
    report = run(target, sync=True)
    assert report["refused"] and str(target) in report["refused"]
    assert "--allow-empty" in report["refused"]
    assert report["removed"] == 0
    assert chunk_rows(db) == before


def test_sync_with_allow_empty_empties_the_knowledge_base(db, tmp_path):
    target = tmp_path / "empty"
    target.mkdir()
    report = run(target, sync=True, allow_empty=True)
    assert report["refused"] is None
    assert report["chunks_total"] == 0 and chunk_rows(db) == []
    assert report["removed"] >= 5  # the real policy sources loaded by the session fixture


# ----------------------------------------------------------- skipped files ---


def test_unreadable_and_empty_files_are_skipped_keep_chunks_and_others_run(db, folder):
    write_policy(folder, "gamma.md", "Gamma policy", "Gamma rule.")
    run(folder, sync=True)
    alpha_before = chunk_rows(db, "alpha.md")
    gamma_before = chunk_rows(db, "gamma.md")
    (folder / "alpha.md").write_bytes(b"# Alpha\n\n## Rule\nCaf\xe9 is not UTF-8.\n")
    (folder / "gamma.md").write_text(" \n\t\n", encoding="utf-8")
    with open(folder / "beta.md", "a", encoding="utf-8") as f:
        f.write("\n## New\nBeta has a new rule.\n")

    report = run(folder, sync=True)
    reasons = {s["file"]: s["reason"] for s in report["skipped"]}
    assert set(reasons) == {"alpha.md", "gamma.md"}
    assert "UTF-8" in reasons["alpha.md"] and reasons["gamma.md"] == "empty"
    assert report["reindexed"] == 1 and report["removed"] == 0  # skipped is not orphaned
    assert report["orphaned"] == []
    assert chunk_rows(db, "alpha.md") == alpha_before
    assert chunk_rows(db, "gamma.md") == gamma_before


def test_subfolder_and_non_markdown_files_are_ignored(db, folder):
    write_policy(folder / "nested", "hidden.md", "Hidden policy", "Never loaded.")
    (folder / "notes.txt").write_text("# Notes\n\n## Rule\nNot a policy.\n", encoding="utf-8")
    report = run(folder, sync=True)
    assert report["added"] == 2
    assert sources(db) == ["alpha.md", "beta.md"]


# ------------------------------------------------------------------ rebuild ---


def test_rebuild_without_sync_is_refused(db):
    before = chunk_rows(db)
    with pytest.raises(ingest.UsageError, match="--sync"):
        ingest.run(rebuild=True, embedder=CountingEmbedder())
    assert chunk_rows(db) == before


def test_sync_rebuild_re_embeds_every_readable_file(db, folder):
    embedder = CountingEmbedder()
    run(folder, sync=True, embedder=embedder)
    embedder.texts.clear()
    report = run(folder, sync=True, rebuild=True, embedder=embedder)
    assert (report["reindexed"], report["unchanged"]) == (2, 0)
    assert len(embedder.texts) == report["chunks_total"]


# ------------------------------------------------- transaction and overlap ---


def test_failing_embedder_rolls_the_whole_run_back(db, folder):
    before = chunk_rows(db)
    with pytest.raises(RuntimeError, match="call 2"):
        run(folder, sync=True, embedder=CountingEmbedder(fail_on_call=2))
    assert chunk_rows(db) == before


def test_two_runs_started_together_both_finish_without_overlap(db, folder):
    reference = run(folder, sync=True)
    expected = chunk_rows(db)
    run(ingest.KNOWLEDGE_DIR, sync=True)  # back to the real folder before the race
    embedder, reports, errors = CountingEmbedder(delay=1.0), [], []

    def worker():
        try:
            reports.append(run(folder, sync=True, embedder=embedder))
        except Exception as exc:  # surfaced by the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert errors == [] and len(reports) == 2
    assert chunk_rows(db) == expected
    assert sorted(r["unchanged"] for r in reports) == [0, 2]  # the second saw the first's work
    assert all(r["chunks_total"] == reference["chunks_total"] for r in reports)


# ------------------------------------------- command line and exit codes ---


def cli(folder, *args, **env_overrides):
    """python -m rag.ingest against shop_test (DATABASE_URL from conftest), hash embedder."""
    env = {**os.environ, "KNOWLEDGE_DIR": str(folder), **env_overrides}
    return subprocess.run(
        [sys.executable, "-m", "rag.ingest", *args],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_cli_sync_prints_the_report_and_exits_0(db, folder):
    result = cli(folder, "--sync")
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == "Embedder: hash  Mode: sync"
    total = len(chunk_rows(db))
    assert lines[1] == (
        f"added 2 | re-indexed 0 | unchanged 0 | removed {len(REAL_FILES)} | skipped 0"
        f" | chunks now {total}"
    )
    assert [line for line in lines if line.startswith("removed: ")] == [
        f"removed: {name}" for name in REAL_FILES
    ]
    assert sources(db) == ["alpha.md", "beta.md"]


@pytest.fixture
def main_with(monkeypatch, capsys):
    """ingest.main() in this process (so coverage sees it), reading the given folder."""

    def call(folder, *args):
        monkeypatch.setattr(ingest, "KNOWLEDGE_DIR", folder)
        code = ingest.main(list(args))
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return call


def test_cli_plain_ingest_with_a_skipped_file_exits_1_and_lists_orphans(db, folder, main_with):
    (folder / "bad.md").write_bytes(b"# Bad\n\n## Rule\n\xff broken\n")
    code, out, err = main_with(folder)
    assert code == 1, err
    assert out.splitlines()[0] == "Embedder: hash  Mode: ingest"
    assert "skipped: bad.md (not valid UTF-8" in out
    for name in REAL_FILES:
        assert f"no file (run kb-sync to remove): {name}" in out.splitlines()
    assert set(REAL_FILES) <= set(sources(db))


def test_cli_refused_sync_exits_1(db, tmp_path, main_with):
    before = chunk_rows(db)
    code, out, _ = main_with(tmp_path / "nowhere", "--sync")
    assert code == 1
    assert "refused: no readable policy file in" in out
    assert chunk_rows(db) == before


def test_cli_rebuild_without_sync_is_a_usage_error_exit_2(db, folder, main_with, capsys):
    before = chunk_rows(db)
    with pytest.raises(SystemExit) as stopped:
        main_with(folder, "--rebuild")
    assert stopped.value.code == 2
    err = capsys.readouterr().err
    assert "--rebuild" in err and "--sync" in err
    assert chunk_rows(db) == before


def test_cli_failed_run_exits_3_and_changes_nothing(db, folder, main_with, monkeypatch):
    before = chunk_rows(db)
    monkeypatch.setenv("EMBEDDING_PROVIDER", "no-such-provider")
    code, out, err = main_with(folder, "--sync")
    assert code == 3 and out == ""
    assert "ingest failed, nothing was changed" in err and "EMBEDDING_PROVIDER" in err
    assert chunk_rows(db) == before
