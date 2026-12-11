# Tech Stack Decisions: u3-knowledge-base

Sources: `aidlc/spaces/default/codekb/FDE_new/technology-stack.md` (Python 3.11, psycopg pool, PostgreSQL + pgvector, fastembed/OpenAI-compatible embedders), `construction/u3-knowledge-base/functional-design/functional-spec.md` and `rules.md`, `inception/requirements-analysis/requirements.md` (FR3.2, FR4.2), the u2 tooling (`scripts/task.sh`, `check.sh`), and answers Q1-Q6 in `functional-design/functional-design-questions.md`.

No new dependency. Everything stays in the existing stack.

| ID | Area | Choice | Rationale |
|---|---|---|---|
| NFR7.1 | Sync entry point | Extend `backend/rag/ingest.py` with `--sync`, `--allow-empty` and `--rebuild` (only with `--sync`); `run()` gains matching keyword arguments and returns the SyncReport | Q2 A; one code path for ingest and sync, reused by `init_db` |
| NFR7.2 | Task runner | `scripts/task.sh kb-sync [--allow-empty] [--rebuild]` runs `python rag/ingest.py --sync ...` from `backend/` and returns its exit code (replaces the u2 "not available yet" stub) | FR3.2, BR3.1 |
| NFR7.3 | No overlap | A PostgreSQL transaction-level advisory lock (`pg_advisory_xact_lock`) on one named constant, `KB_LOCK_KEY`, defined once in `rag/ingest.py`, taken at the start of each run's transaction (BR1.11); released on commit or rollback | Works across processes (host command, container, start-up) with no new table |
| NFR7.4 | File reading | Read as UTF-8 with strict decoding; `OSError` and `UnicodeDecodeError` mark the file unreadable; whitespace-only content marks it empty (BR1.6, BR1.7) | Matches today's encoding; no silent replacement characters in the knowledge base |
| NFR7.5 | Report | A small report value with the SyncReport fields, printed in the W2 format; `init_db` reads `added`, `chunks_total`, `embedder` and `skipped` from it instead of today's `files`/`chunks` keys | Keeps the start-up log line (NFR9.3) |
| NFR7.6 | Reset | `app/api/admin.py` drops the ingest step, names the failing step in the error, and reads `count(*)` from `kb_chunks` for the `knowledge` field; the response fields are unchanged and `docs/api-contract.md` gets one note on the new `knowledge` text | Q1 A; contract first |
| NFR7.7 | Tests | pytest against `shop_test` (the `_test` guard stays), a fake embedder for counting calls, the scripted LLM for the end-to-end answer (Q5 A); `rag/eval_retrieval.py --verbose` run once for the retrieval change | team.md Testing Posture |

## Rejected

- **A separate `kb_sync.py`** (Q2 C): two scripts with overlapping change logic.
- **An HTTP endpoint or UI button for sync** (Q2 B): a new operator surface before u5 secures operator endpoints.
- **A file lock for overlap**: does not work between the host and the container.
- **`errors="replace"` decoding**: would store mangled text silently instead of naming the file.
