"""Tests for the RAG layer: chunking, ingestion, retrieval and the knowledge tools.

These run with the offline 'hash' embedder (set in conftest.py), so they check the
PIPELINE, not the quality of a real embedding model. Measure real quality on your own
machine with:  python rag/eval_retrieval.py
"""

import json
import shutil
import sys
from pathlib import Path

import chunker
import knowledge_server as knowledge
import retriever

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rag"))
import ingest  # noqa: E402

# --------------------------------------------------------------- chunking ---


def test_chunks_follow_headings():
    text = (
        "# Guide\n\nIntro text.\n\n## One\nFirst body.\n\n"
        "### Deep\nDeep body.\n\n## Two\nSecond body.\n"
    )
    chunks = chunker.chunk_markdown(text)
    assert [c["heading"] for c in chunks] == [
        "Guide",
        "Guide > One",
        "Guide > One > Deep",
        "Guide > Two",
    ]
    assert chunks[1]["content"] == "First body."


def test_long_sections_split_on_paragraphs_and_headings_alone_are_skipped():
    paragraphs = "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(8))
    chunks = chunker.chunk_markdown(f"# Doc\n\n## Long\n{paragraphs}\n\n## Empty section\n")
    assert len(chunks) > 1
    assert all(len(c["content"]) <= chunker.MAX_CHARS for c in chunks)
    assert all(c["content"].strip() for c in chunks)
    assert all("Empty section" not in c["heading"] for c in chunks)


def test_every_knowledge_document_chunks_cleanly():
    files = sorted((ROOT / "knowledge").glob("*.md"))
    assert len(files) >= 5
    for path in files:
        chunks = chunker.chunk_markdown(path.read_text(encoding="utf-8"))
        assert len(chunks) >= 3, path.name
        assert all(" > " in c["heading"] and len(c["content"]) > 30 for c in chunks), path.name


# -------------------------------------------------------------- ingestion ---


def test_ingest_is_idempotent_and_detects_changes(db, tmp_path):
    total = db.execute("SELECT count(*) AS n FROM kb_chunks").fetchone()["n"]
    assert total > 20

    files = len(list((ROOT / "knowledge").glob("*.md")))
    again = ingest.run()
    assert (again["added"], again["reindexed"], again["unchanged"]) == (0, 0, files)

    work = tmp_path / "knowledge"
    shutil.copytree(ROOT / "knowledge", work)
    try:
        same = ingest.run(work)  # same text -> nothing to do
        assert (same["reindexed"], same["unchanged"]) == (0, files)
        with open(work / "faq.md", "a", encoding="utf-8") as f:
            f.write("\n## Do you ship to space?\nNot yet, but we are thinking about it.\n")
        changed = ingest.run(work)
        assert (changed["reindexed"], changed["unchanged"]) == (1, files - 1)  # only faq.md
        assert (
            db.execute(
                "SELECT count(*) AS n FROM kb_chunks WHERE heading LIKE '%space%'"
            ).fetchone()["n"]
            == 1
        )
    finally:
        ingest.run()  # restore the real documents
    assert (
        db.execute("SELECT count(*) AS n FROM kb_chunks WHERE heading LIKE '%space%'").fetchone()[
            "n"
        ]
        == 0
    )


def test_sync_rebuild_re_embeds_everything():
    files = len(list((ROOT / "knowledge").glob("*.md")))
    report = ingest.run(sync=True, rebuild=True)
    assert (report["reindexed"], report["unchanged"], report["removed"]) == (files, 0, 0)
    assert report["chunks_total"] > 0


# -------------------------------------------------------------- retrieval ---


def top_headings(question, k=3):
    return [r["heading"] for r in retriever.search(question, top_k=k)["results"]]


def test_tied_keyword_scores_do_not_depend_on_where_rows_are_stored(db):
    question = "What payment methods do you take?"
    before = top_headings(question, k=5)
    # Rewriting a row moves it to a new place on disk, as re-indexing does.
    db.execute("UPDATE kb_chunks SET content = content WHERE heading LIKE '%payment methods%'")
    db.commit()
    assert top_headings(question, k=5) == before
    db.execute("UPDATE kb_chunks SET content = content WHERE heading NOT LIKE '%payment%'")
    db.commit()
    assert top_headings(question, k=5) == before


def test_clear_questions_find_the_right_passage_in_the_top_3():
    # The offline test embedder only matches shared words, so we check the top 3, not the top 1.
    # A real model should do better: measure it with rag/eval_retrieval.py.
    cases = [
        ("When is a package considered lost?", "Lost packages"),
        ("What payment methods do you take?", "payment methods"),
        ("When should the assistant escalate a case?", "When to escalate"),
        ("How long do I have to return something?", "Return window"),
        ("Can I return a gift card?", "gift card"),
    ]
    for question, needle in cases:
        assert any(needle.lower() in h.lower() for h in top_headings(question, k=3)), question


def test_overall_retrieval_quality_gate():
    data = json.loads((ROOT / "rag" / "eval_questions.json").read_text(encoding="utf-8"))
    hits = 0
    for item in data["in_scope"]:
        found = retriever.search(item["q"], top_k=4)["results"]
        hits += any(
            r["source"] == src and needle.lower() in r["heading"].lower()
            for r in found
            for src, needle in item["expected"]
        )
    assert hits / len(data["in_scope"]) >= 0.85


def test_unrelated_question_is_not_confident():
    found = retriever.search("What is the recipe for pasta carbonara?")
    assert found["confident"] is False and found["status"] == "low_confidence"
    assert retriever.search("Can I return a gift card?")["confident"] is True


def test_exact_terms_are_found_by_keywords():
    found = retriever.search("100.00 automatic refund limit", top_k=3)["results"]
    assert any("keywords" in r["matched_by"] for r in found)
    assert any("Automatic refund limit" in r["heading"] for r in found)


# ------------------------------------------------------------------ tools ---


def test_search_policy_tool_and_audit(db):
    res = knowledge.search_policy("How long do I have to return something?", 3)
    assert res["success"] and res["confident"] and len(res["results"]) == 3
    assert "Return window" in res["results"][0]["heading"]
    assert res["results"][0]["source"] == "returns_and_refunds.md"
    row = db.execute(
        "SELECT outcome, detail FROM audit_log WHERE tool = 'search_policy'"
        " ORDER BY audit_id DESC LIMIT 1"
    ).fetchone()
    assert row["outcome"] == "ok" and row["detail"] == "confident"

    unsure = knowledge.search_policy("What is the recipe for pasta carbonara?")
    assert unsure["success"] and unsure["confident"] is False
    row = db.execute(
        "SELECT detail FROM audit_log WHERE tool = 'search_policy' ORDER BY audit_id DESC LIMIT 1"
    ).fetchone()
    assert row["detail"] == "low_confidence"


def test_search_policy_validation():
    assert knowledge.search_policy("   ")["code"] == "INVALID_INPUT"
    assert knowledge.search_policy("x" * 501)["code"] == "INVALID_INPUT"
    assert len(knowledge.search_policy("refund", 100)["results"]) <= 8
    # never fewer than 3: with only 1 passage the model tends to fill gaps from memory
    assert len(knowledge.search_policy("refund", 0)["results"]) == 3


def test_list_policy_documents():
    res = knowledge.list_policy_documents()
    assert res["success"]
    sources = {d["source"]: d for d in res["documents"]}
    assert {"returns_and_refunds.md", "faq.md", "shipping_and_delivery.md"} <= set(sources)
    assert sources["returns_and_refunds.md"]["title"] == "Returns and refunds"


def test_retrieval_works_after_source_files_removed(db, tmp_path, restore_kb):
    """Once ingested into pgvector (kb_chunks), querying does not depend on knowledge/*.md.

    The policy files really leave knowledge/ (moved to a temp folder, moved back after) and
    a plain ingest runs while they are gone: it must keep every chunk (mentor #23, BR1.1).
    The full chat-pipeline answer is checked in test_kb_end_to_end.py.
    """
    folder = ROOT / "knowledge"
    stash = tmp_path / "stash"
    stash.mkdir()
    before = db.execute("SELECT count(*) AS n FROM kb_chunks").fetchone()["n"]
    moved = [shutil.move(str(p), stash / p.name) for p in folder.glob("*.md")]
    try:
        assert moved and list(folder.glob("*.md")) == []
        report = ingest.run()
        assert report["removed"] == 0 and len(report["orphaned"]) == len(moved)
        assert db.execute("SELECT count(*) AS n FROM kb_chunks").fetchone()["n"] == before

        res = knowledge.search_policy("How long do I have to return something?", 3)
        assert res["success"] and res["confident"]
        assert res["results"][0]["source"] == "returns_and_refunds.md"
        assert "30 days" in res["results"][0]["text"]

        docs = knowledge.list_policy_documents()
        assert docs["success"] and len(docs["documents"]) == len(moved)
    finally:
        for path in stash.glob("*.md"):
            shutil.move(str(path), folder / path.name)
    assert len(list(folder.glob("*.md"))) == len(moved)
