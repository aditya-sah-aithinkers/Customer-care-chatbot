# Unit Test Instructions: u3-knowledge-base

## Framework and setup
- pytest, configured in `support-agent/backend/pyproject.toml`, run with the project virtualenv `support-agent/.venv`.
- Needs Postgres with the `shop_test` database (the `_test` guard in `conftest.py` stays): `docker compose -f support-agent/docker-compose.yml up -d --wait db`, with `DATABASE_URL_TEST` in `support-agent/.env`.
- The default embedder (fastembed) model must be cached once (first run downloads about 130 MB); the `restore_kb` fixture uses it.
- `test_task_runner.py` needs `bash` (Git Bash on Windows); it is skipped with a reason otherwise.
- No test needs an LLM API key: the end-to-end tests use the scripted LLM.

## Run this unit's tests (from the workspace root)

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings tests/test_ingest_sync.py tests/test_kb_end_to_end.py tests/test_reset.py tests/test_rag.py tests/test_init_db.py tests/test_task_runner.py
```

Coverage of this unit's code (a separate command):

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings tests/test_ingest_sync.py tests/test_kb_end_to_end.py tests/test_reset.py tests/test_init_db.py --cov=rag --cov=app/api --cov=db --cov-report=term-missing
```

Retrieval evaluation (team rule for retrieval changes):

```bash
cd support-agent/backend && ../.venv/Scripts/python rag/eval_retrieval.py --verbose
```

## Expected coverage
- 80% line coverage on new and changed code (team.md, NFR1), measured by `diff-cover` in `bash support-agent/scripts/check.sh --full`; Build and Test checks it on the full suite. The command above reports this unit's modules only.
- Each test file covers the happy path and at least two error or edge cases.

## Mocking and stubbing
- `CountingEmbedder`: a fake embedder with its own name and fixed-size vectors that counts the texts it embeds; one variant raises on a chosen call (rollback test).
- Knowledge folders are built in `tmp_path` (good, unreadable = invalid UTF-8 bytes, whitespace-only, subfolder `.md`, `.txt`).
- Reset: `run_command` is replaced with a stub that records calls and can fail a chosen step; the chunk count is real.
- End-to-end: the scripted LLM helpers in `tests/scripted.py`; retrieval is real (`kb_chunks` in `shop_test`).
- `task.sh kb-sync`: a stub `PYTHON` that records its arguments and exits with a chosen code.

## Test data
- Tests that change `kb_chunks` use the `restore_kb` fixture, which re-syncs the real `backend/knowledge/` folder afterwards.
- Policy files are never deleted from the repository: tests move them to a temp folder and move them back in a `finally` block, or point `KNOWLEDGE_DIR` at a temp folder.
- No test touches the demo `shop` database.

## Full check (not unit-scoped)
`COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`. The end-to-end verification command stays `bash support-agent/scripts/verify.sh`.
