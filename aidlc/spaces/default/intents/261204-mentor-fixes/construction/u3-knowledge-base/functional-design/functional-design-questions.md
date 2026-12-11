# Functional Design Questions: u3-knowledge-base

Sources: `inception/units-generation/unit-of-work.md` (U3), `unit-of-work-story-map.md` (FR3.2, FR4.1-FR4.3, FR5.3), `inception/requirements-analysis/requirements.md` (FR4, FR5.3), and the current code: `backend/rag/ingest.py`, `backend/app/api/admin.py`, `backend/db/seed.py`, `backend/db/init_db.py`, `docs/api-contract.md`, `scripts/task.sh`. There is no `components.md` (Domain Design did not run); the existing code structure is the domain design.

What the code does today:
- `rag/ingest.py` always deletes the chunks of every source that has no file in `knowledge/` (no option needed). Reset (`POST /api/reset`) runs `db/seed.py`, `db/apply_migrations.py`, then `rag/ingest.py`. So removing the policy files and pressing Reset empties the knowledge base. This is the mentor #23 bug.
- `db/seed.py` drops and reseeds the shop tables only; it never touches `kb_chunks`.
- The Reset response is `{ success, seed, migration, knowledge, servers, chats_ended, elapsed_ms }`. The frontend reads only `success` and `elapsed_ms`.
- An unreadable file today (bad encoding) stops the whole ingest with an exception.

## Q1. What should Reset do with the knowledge base?
A. Nothing: Reset restores shop data only and no longer runs ingest. The `knowledge` field stays in the response and says the knowledge base was left unchanged (with its current chunk count), so the REST shape does not change (Recommended)
B. Run a non-pruning ingest (adds new and changed files, never removes) as part of Reset
C. Nothing, and remove the `knowledge` field from the response (a REST contract change)
X. Other (please specify)

[Answer]: A

## Q2. How is `kb-sync` run?
A. A command only: `python rag/ingest.py --sync` (also `bash scripts/task.sh kb-sync`); plain `rag/ingest.py` never removes chunks (Recommended)
B. A command plus a new admin API endpoint and a button in the UI
C. A separate script `rag/kb_sync.py`, with `ingest.py` kept for add-only loads
X. Other (please specify)

[Answer]: A

## Q3. A file that cannot be read (bad encoding, permission error) during ingest or sync?
A. Skip it, keep its existing chunks untouched, name it in the report, and finish the others; the command exits non-zero so scripts notice (Recommended)
B. Skip it and name it, but exit 0
C. Treat it as deleted during sync (remove its chunks)
X. Other (please specify)

[Answer]: A

## Q4. A policy file that is present but has no content (empty, or only whitespace)?
A. Treat it like an unreadable file: skip it, keep its old chunks, name it in the report (Recommended)
B. Treat it as deleted: during sync its chunks are removed
X. Other (please specify)

[Answer]: A

## Q5. How does the strengthened "files removed" test get an agent answer?
A. Through the full chat pipeline with the scripted test LLM (as the existing agent tests do) and real retrieval from `kb_chunks`, so it runs in CI with no API key; the real-LLM path stays covered by the skeleton check (Recommended)
B. With the real LLM, skipped when no key is set
X. Other (please specify)

[Answer]: A

## Q6. Plain ingest (no `--sync`) finds chunks whose file is gone?
A. Keep them, and list them in the report as "in the knowledge base but no file (run kb-sync to remove)" (Recommended)
B. Keep them silently
X. Other (please specify)

[Answer]: A
