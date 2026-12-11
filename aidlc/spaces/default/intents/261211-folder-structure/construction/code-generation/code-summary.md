# Code summary: folder structure refactor

Behaviour is unchanged: HTTP routes and payloads, MCP tool names, inputs and results, and the Triage, Policy, Checker flow. Paths are relative to `support-agent/`.

## Files changed

Commit `b54cc0d` (local `main`, not pushed) holds the restructure that was already staged. Everything below is in the working tree and not committed.

| Area | Change |
|---|---|
| Retrieval | `retriever.py`, `chunker.py`, `embedder.py` moved from `backend/mcp_server/` to `backend/rag/` |
| Packages | `__init__.py` added to `backend/rag`, `backend/mcp_server`, `backend/db`, `backend/app/services`; imports by package name; no `sys.path` edits in `backend/` |
| Module commands | `backend/servers.json`, `scripts/task.sh`, `docker-compose.yml`, `backend/app/api/admin.py` use `python -m`; knowledge server hint says `python -m rag.ingest` |
| Command line | `backend/agent/check_llm.py` restarts itself as a module when run as a file |
| Tooling tests | 15 files moved from `backend/tests/repo/` to `scripts/tests/`; `backend/pyproject.toml` `testpaths` and `pythonpath` updated |
| Frontend | `components/modals/` is now `components/operator/`; `a11y.test.tsx` is now `src/test/a11y.test.tsx` |
| Build context | `.dockerignore` added |
| Tests added | `scripts/tests/test_layout.py` (9 tests), `backend/tests/app/test_module_commands.py` (8 tests) |
| Docs and rules | `README.md` (repository root), `docs/`, `.claude/rules/` |

## Decisions

- The folder name is `operator`, because both modals belong to the operator tools.
- Modules run with `-m` from `backend/` instead of adding an installable package, so no new dependency or build step.
- The error messages in `backend/agent/llm.py` still say `python agent/check_llm.py`. `check_llm.py` accepts that form, so no visible text changed there.
- The knowledge server keeps loading the embedder before it serves requests (Windows workaround).

## Test results

| Check | Before | After |
|---|---|---|
| Backend and tooling tests (host) | 451 passed, 0 failed, 0 skipped | 468 passed, 0 failed, 0 skipped |
| Frontend tests | 86 passed (9 files) | 86 passed (9 files) |
| Typecheck, build, lint, format, structure, lockfiles | passed | passed |
| Frontend line coverage | 84.23% | 84.23% |
| Changed-line coverage (minimum 80%) | 91% | 100% |
| Backend tests inside the backend container | not run | 314 passed |

Full local check (`bash scripts/check.sh --full`): all steps passed.

### Red runs

- `scripts/tests/test_layout.py` before the moves: 7 failed, 2 passed (the two negative cases). Failures: no `.dockerignore`; `sys.path` edits in `backend/`; retrieval modules not in `rag/`; `servers.json` not started by module name; no `backend/app/services/__init__.py`; no `components/operator/DatabaseModal.tsx`; no `src/test/a11y.test.tsx`.
- `scripts/tests/test_task_runner.py` with the new arguments, before `task.sh` changed: 4 failed, 9 passed (`rag/ingest.py` where `-m rag.ingest` was expected).

### Failure found on the way

The first full check after the refactor failed at changed-line coverage: 77%. The uncovered changed lines were in `agent/chat.py`, `agent/check_llm.py`, `rag/eval_retrieval.py` and the knowledge server warm-up. `test_module_commands.py` was added for them and the threshold was not changed. These tests were written after the code they cover.

## Retrieval scores

`python -m rag.eval_retrieval --verbose`, same before and after: hit@1 96%, hit@4 100%, MRR 0.98, 28 of 28 in-scope confident, 0 of 6 out-of-scope confident.

## Running application

- All five MCP servers started on Windows from both the agent command line and the web app launcher, with the real embedder.
- `docker compose up -d --build --wait`: init exited 0 (seed and ingest skipped, data kept), `/health/ready` 200 with all five servers up, frontend 200.
- `scripts/skeleton_check.py`: passed. One question; the answer gave the 30-day window, cited `returns_and_refunds.md` and was approved by the checker.

## Not executed

- `scripts/verify.sh` as one script. Its start, backend test and chat steps were run separately; its operator path checks and its frontend `npm install` step were not.
- Operator reset against the live database, to keep the data. It is covered by tests only.
- GitHub Actions, because nothing is pushed.
- `/impeccable` critique: no visible UI change.

## Deviations and open points

- A failed operator reset now names `-m db.seed` or `-m db.apply_migrations` in its error detail, where it named the file before.
- The tooling tests are no longer part of the backend image, so tests inside the container cover the application only. The host and CI runs cover both.
- `backend/db/migrations/003_knowledge_base.sql` still has `python rag/ingest.py` in a comment. `AGENTS.md` asks for human review before a migration changes.
