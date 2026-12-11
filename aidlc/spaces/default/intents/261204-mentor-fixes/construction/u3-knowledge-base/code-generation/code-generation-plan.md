# Code Generation Plan: u3-knowledge-base

## Summary

- Builds: plain ingest that never deletes, an explicit `kb-sync` (`ingest.py --sync`, `task.sh kb-sync`) with the empty-folder guard, skipped-file handling, one-transaction runs that never overlap, and a report; Reset that restores shop data only and names a failing step; the strengthened "files removed + Reset" end-to-end test
- Touches: `backend/rag/ingest.py`, `backend/db/init_db.py`, `backend/app/api/admin.py`, `scripts/task.sh`, `docs/api-contract.md` (one note), `docs/ai-dlc/work-plan.md`; new tests `backend/tests/test_ingest_sync.py`, `test_kb_end_to_end.py`, `test_reset.py`; changes to `tests/test_rag.py`, `test_init_db.py`, `test_task_runner.py`
- Tests: about 30 new pytest tests (unit tests on ingest/sync with a counting fake embedder, integration tests against `shop_test`, two end-to-end chat tests with the scripted LLM and real retrieval), plus a `rag/eval_retrieval.py --verbose` run

All paths are under `support-agent/` unless they start with `aidlc/`. No database table, column or index changes; no new dependency. Not changed: the `knowledge` MCP server's tool inputs and outputs, the Triage -> Policy -> Checker flow, the `POST /api/reset` response fields. Everything is built TDD (Red -> Green -> Refactor) with the test-driven-development skill; every unexpected failure goes through systematic debugging.

Traceability: FR3.2 (BR3.1), FR4.1 (BR1.1, BR2.1), FR4.2 (BR1.2-BR1.5, BR1.9-BR1.12), FR4.3 (BR1.6-BR1.8), FR5.3 (BR2.1-BR2.3) from `functional-design/rules.md` and `functional-spec.md`; NFR1.1, NFR4.1, NFR5.1-NFR5.5, NFR7.1-NFR7.7, NFR8.1-NFR8.12, NFR9.1-NFR9.5 from `nfr-requirements/`.

Test isolation: tests that sync from a temporary folder remove the real policy chunks in `shop_test`. A fixture (`restore_kb`) re-runs a sync of the real `knowledge/` folder after each such test, so later tests see the full knowledge base. The fake embedder has its own name, so runs that use it re-index every file (BR1.3); the restore puts the real embedder's chunks back.

## Steps

### Step 1: Brownfield baseline (no code change)
- [x] Start the database: `docker compose -f support-agent/docker-compose.yml up -d --wait db`.
- [x] Run the backend suite and record totals in `code-summary.md`: `cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings`.
- [x] Run `cd support-agent/backend && ../.venv/Scripts/python rag/eval_retrieval.py --verbose` and record the scores (before figure).

### Step 2: Test runner ready
- [x] Confirm the unit-scoped command in `unit-test-instructions.md` runs (it collects the existing `tests/test_rag.py` and `tests/test_init_db.py`), and add the `restore_kb` fixture and a `CountingEmbedder` fake (name `fake-counting`, fixed-size vectors, counts texts embedded) to `backend/tests/conftest.py` or a helper `backend/tests/kb_helpers.py`.

### Step 3: Ingest and sync core (business logic + data access; `rag/ingest.py`)
- [x] **Red:** `backend/tests/test_ingest_sync.py`, using `tmp_path` knowledge folders and `CountingEmbedder`:
  - plain ingest after deleting a file keeps its chunks and lists it as having no file (BR1.1, Q6);
  - sync after deleting a file removes its chunks and counts `removed 1` (BR1.2);
  - a changed file is re-indexed and only its chunks are embedded; a second run embeds nothing (BR1.3, NFR8.2, NFR8.3);
  - a new file is added (BR1.4);
  - sync with an empty folder, a missing folder, and a folder of only unreadable/empty files is refused and removes nothing; the same with `allow_empty=True` empties it (BR1.5);
  - an unreadable (invalid UTF-8) file and a whitespace-only file among good ones are skipped with their reasons, keep their old chunks, and the others are processed (BR1.6, BR1.7, NFR8.9);
  - a skipped file is not removed by sync (BR1.6 with BR1.2);
  - `rebuild` without `sync` is refused; `sync` + `rebuild` re-embeds every readable file (BR1.10);
  - an embedder that raises on the second file leaves the chunk set unchanged (BR1.9, NFR8.8);
  - two runs started together from two threads both finish and the chunk set equals one run's (BR1.11, NFR8.6);
  - a `.md` file in a subfolder and a `.txt` file are ignored (NFR5.3).
  Run it and record the failing output.
- [x] **Green:** in `rag/ingest.py`: `run(knowledge_dir, *, sync=False, allow_empty=False, rebuild=False, embedder=None)` returns a report with the SyncReport fields (`mode`, `embedder`, `added`, `reindexed`, `unchanged`, `removed`, `skipped`, `orphaned`, `refused`, `chunks_total`); strict UTF-8 reading; the whole run in one transaction under `pg_advisory_xact_lock(KB_LOCK_KEY)` (one named constant); only sync deletes orphaned sources; bound parameters only.
- [x] **Refactor:** split file classification, change detection and the report into small functions; `ingest.py` stays under 350 lines (u2 size check) — move the report formatting to `rag/sync_report.py` if needed. Suite green.

### Step 4: Command line and exit codes (`rag/ingest.py main`)
- [x] **Red:** in `test_ingest_sync.py`, run `python rag/ingest.py` as a subprocess against `shop_test` with `KNOWLEDGE_DIR` pointed at a temp folder (environment override): prints the W2 report format; exit 0 when all processed, 1 when refused or a file skipped, 2 for `--rebuild` without `--sync`, 3 when the run fails and rolls back (NFR8.12, NFR9.2).
- [x] **Green:** `--sync`, `--allow-empty`, `--rebuild` flags; a `KNOWLEDGE_DIR` environment override (test and operator use; default unchanged); print the report; map outcomes to exit codes; catch run errors, print them, exit 3.
- [x] **Refactor** while green.

### Step 5: Start-up (`db/init_db.py`)
- [x] **Red:** `backend/tests/test_init_db.py`: with an empty knowledge base and one unreadable file among good ones, `init_db.run` loads the others, logs `component=init event=ingested` with `added`, `skipped` and the skipped file name, and returns normally (BR1.12, NFR8.10, NFR9.3); with a non-empty knowledge base it still skips ingest (existing test kept).
- [x] **Green:** `init_db` reads the new report keys (`added`, `chunks_total`, `embedder`, `skipped`) and does not fail on skipped files.

### Step 6: Reset (`app/api/admin.py`; API layer)
- [x] **Red:** `backend/tests/test_reset.py` with a stubbed `run_command` and the FastAPI test client:
  - Reset runs `db/seed.py` then `db/apply_migrations.py` with the backend folder as working folder and never `rag/ingest.py` (BR2.1, NFR4.1);
  - on success, `knowledge` is `knowledge base unchanged: <n> chunks` and every response field is present (BR2.2);
  - when the count query fails, `knowledge` says the count is unavailable and Reset still succeeds (BR2.2);
  - a failing seed step returns HTTP 500 with `Reset failed at step seed: ...` and no success; the same for migrations (BR2.3, NFR8.11);
  - with `DATABASE_URL` holding a fake password and a stub step that prints nothing, the error does not contain the password (NFR5.5);
  - one log line per step: `component=reset event=step_ok step=<name>` / `event=step_failed` (NFR9.4);
  - the route table has no sync route (NFR5.1).
- [x] **Green:** Reset drops the ingest step, wraps each step to name it in the error and the log, reads `count(*)` from `kb_chunks`.
- [x] **Refactor:** `admin.py` stays under 180 lines.

### Step 7: Task runner (`scripts/task.sh`)
- [x] **Red:** `backend/tests/test_task_runner.py`: `task.sh kb-sync` runs `rag/ingest.py --sync` from `backend/` with a stub Python that records its arguments and exits with a chosen code; `--allow-empty` and `--rebuild` are passed through; the exit code is passed through (0, 1, 3) (BR3.1). The existing "not available yet" expectation is replaced.
- [x] **Green:** `task_kb_sync` in `task.sh`.

### Step 8: End-to-end answers survive file removal and Reset (FR4.1, FR4.2; strengthens `test_rag.py`)
- [x] **Red:** `backend/tests/test_kb_end_to_end.py` (scripted LLM, real retrieval from `kb_chunks` in `shop_test`, full chat pipeline as the existing agent tests run it):
  - with the policy files moved away (temp copy, restored after), ask "How long do I have to return something?": the Checker approves and the reply cites a stored passage from `returns_and_refunds.md`; then call Reset (stubbed seed/migrations, real count), ask again: same chunk count, grounded answer again (FR4.1 both criteria, NFR8.7);
  - add a temp policy file with a unique rule, kb-sync, ask a question only it answers: grounded answer citing it (FR4.2);
  - delete that file, kb-sync: its chunks are gone and the question is not answered from it (FR4.2).
  `tests/test_rag.py::test_retrieval_works_after_source_files_removed` is changed to really remove the files (temp move) and run plain ingest before searching, and stays in place (team rule).
- [x] **Green:** fix whatever the end-to-end tests expose (systematic debugging; reproduce first).

### Step 9: Docs and traceability
- [x] `docs/api-contract.md`: one note under `POST /api/reset` on the `knowledge` text and the step-named error (contract first, before Step 6 Green).
- [x] `README.md` "Checks and tasks": `kb-sync` description and its flags.
- [x] `docs/ai-dlc/work-plan.md`: mark #23 and #22 (Reset part) in progress with the tests named.
- [x] Run `rag/eval_retrieval.py --verbose` again and record before/after in `code-summary.md`.
- [x] Write `code-summary.md`, `source-manifest.json`, `traceability.json`.

### Step 10: Unit run and full check
- [x] Run the unit-scoped command green.
- [x] Run `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` green and record the diff-coverage figure (80% floor on changed lines).

## Testing Contract

```json
{
  "version": 1,
  "methodology": "tdd",
  "source": "team",
  "ordering": "For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: tdd\n- **Methodology evidence**: We require the superpowers test-driven-development skill during Code Generation and systematic debugging (reproduce with a failing test first) for any bug. The backend already has a 10-module pytest suite with scripted-LLM, concurrency and RAG tests (code-quality-assessment); for the frontend we add Vitest and React Testing Library and build new UI components test-first (Q5).\n- **Ordering**: For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.\n- Coverage: 80% line coverage is enforced on new and changed code (Q6), measured with `pytest-cov` for the backend and Vitest coverage for the frontend, and checked by the local check script before every squash-merge and again in CI.\n- Frontend test tooling: Vitest + React Testing Library, added before any frontend behaviour change (Q5).\n- Brownfield baseline: before changing code we run the existing backend suite (`pytest -q`, needs Postgres) and the frontend `npm run typecheck` + `npm run build`, and record the result.\n- Every mentor issue has at least one test (or, where a test is not meaningful, such as documentation, a recorded verification step) named in the issue -> change -> test checklist.\n- Each test file covers the happy path and at least two error or edge cases.\n- We keep `tests/test_rag.py::test_retrieval_works_after_source_files_removed` passing and strengthen it so it really removes the source files and checks an agent answer (code-quality-assessment M16/TD6).\n- Retrieval changes also run `rag/eval_retrieval.py --verbose` (`support-agent/AGENTS.md`).\n- Coverage floors and quality targets are never weakened to make a step pass."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "tdd",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - Red: write the failing tests and record the failing command output.",
      "Data model / database behavior - Green: implement only enough behavior to pass.",
      "Data model / database behavior - Refactor: improve the implementation while tests stay green.",
      "Repository / data access - Red: write the failing tests and record the failing command output.",
      "Repository / data access - Green: implement only enough behavior to pass.",
      "Repository / data access - Refactor: improve the implementation while tests stay green.",
      "Business logic - Red: write the failing tests and record the failing command output.",
      "Business logic - Green: implement only enough behavior to pass.",
      "Business logic - Refactor: improve the implementation while tests stay green.",
      "API / endpoint - Red: write the failing tests and record the failing command output.",
      "API / endpoint - Green: implement only enough behavior to pass.",
      "API / endpoint - Refactor: improve the implementation while tests stay green.",
      "Frontend behavior - Red: write the failing tests and record the failing command output.",
      "Frontend behavior - Green: implement only enough behavior to pass.",
      "Frontend behavior - Refactor: improve the implementation while tests stay green.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:c4a0f0dfd658f20e39dbaaad4a2064c9a8a4e96ea6e5dd08e49497581c9ddaca",
  "contract_sha256": "sha256:535ca86e51645c636eb8ce0776a9ba4f2dcd0d903558eeedde238c95156ab58f"
}
```

Layers that do not apply: data model / database behaviour (no schema change) and frontend behaviour (no UI change). Data access and business logic are one layer here (`rag/ingest.py`, Step 3).
