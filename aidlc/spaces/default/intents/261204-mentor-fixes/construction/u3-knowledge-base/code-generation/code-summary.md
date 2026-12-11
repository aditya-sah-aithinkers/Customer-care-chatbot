# Code Summary: u3-knowledge-base

Status: built. Every plan step is ticked. The unit-scoped command and `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` pass. Changed-line coverage is 88% against an 80% floor.

## Brownfield baseline (Step 1, before any change)

- Postgres up: `docker compose -f support-agent/docker-compose.yml up -d --wait db`, which reported Healthy.
- Backend `pytest -q -p no:warnings`: 238 passed, 0 failed, exit 0.
- `rag/eval_retrieval.py --verbose` on the demo `shop` database with `fastembed:BAAI/bge-small-en-v1.5` and threshold 0.55:
  - in-scope (28 questions): hit@1 96%, hit@4 100%, MRR 0.98, 28/28 marked confident;
  - out-of-scope: 0/6 wrongly marked confident.

## Files

New:
- `support-agent/backend/tests/kb_helpers.py`: `CountingEmbedder`, named `fake-counting`. It returns 384-wide vectors, counts the texts it embeds, can fail on a chosen call (`fail_on_call`), and can pause on each call (`delay`). The file also has the chunk-snapshot helpers and `write_policy`.
- `support-agent/backend/tests/test_ingest_sync.py`: 19 tests covering ingest and sync rules, the report, exit codes and the command line.
- `support-agent/backend/tests/test_kb_end_to_end.py`: 2 end-to-end chat-pipeline tests.
- `support-agent/backend/tests/test_reset.py`: 8 Reset tests.

Modified:
- `support-agent/backend/rag/ingest.py` (226 lines):
  - `run(knowledge_dir, *, sync, allow_empty, rebuild, embedder)` returns the SyncReport dict: `mode`, `embedder`, `added`, `reindexed`, `unchanged`, `removed`, `skipped` (a list of `{file, reason}`), `orphaned`, `refused` and `chunks_total`.
  - Files are read as strict UTF-8, and only `*.md` files directly in the folder are read.
  - Each run is one transaction under `pg_advisory_xact_lock(KB_LOCK_KEY)`.
  - Only a sync deletes orphaned sources. `UsageError` is raised for `rebuild` without `sync`.
  - New functions: `format_report` (the W2 format), `exit_code`, and `main` with exit codes 0/1/2/3.
  - Paths can be overridden with `KNOWLEDGE_DIR`.
- `support-agent/backend/db/init_db.py`: reads the new report keys. It logs `component=init event=ingested added=.. chunks=.. embedder=.. skipped=.. files=<name(reason)>`, and a skipped file never stops start-up.
- `support-agent/backend/app/api/admin.py` (95 lines):
  - Reset runs `run_step("seed", ...)` and then `run_step("migrations", ...)`, and no longer runs ingest.
  - A failing step returns `Reset failed at step <name>: ...`. Each step logs `component=reset event=step_ok|step_failed step=<name>`.
  - `knowledge_status()` reads `count(*)` from `kb_chunks` and logs `component=reset event=knowledge ...`.
  - The response fields are unchanged.
- `support-agent/scripts/task.sh`:
  - `task_kb_sync` runs `rag/ingest.py --sync [--allow-empty] [--rebuild]` from `backend/` and passes the exit code through. Any other option is rejected with exit 2.
  - The target dispatcher now forwards the arguments that follow the target name. The header comments were updated.
- `support-agent/docs/api-contract.md`: one note under `POST /api/reset`, added before Step 6 Green, on the `knowledge` text and the error that names the step.
- `support-agent/README.md`: under "Checks and tasks", a `kb-sync` line plus a paragraph on its flags, report and exit codes. The `reset` line now says it loads new or changed documents.
- `support-agent/docs/ai-dlc/work-plan.md`: issue #23 and issue #22 (Reset part) are marked in progress, with their tests named.
- `support-agent/backend/tests/conftest.py`: the `restore_kb` fixture re-syncs the real `knowledge/` folder after a test.
- `support-agent/backend/tests/test_rag.py`:
  - `test_ingest_is_idempotent_and_detects_changes` was moved to the new report keys.
  - `test_rebuild_re_embeds_everything` became `test_sync_rebuild_re_embeds_everything`, because plain `--rebuild` is now refused.
  - `test_retrieval_works_after_source_files_removed` now really moves the policy files out and back in `finally`, runs a plain ingest while they are gone, and checks that the chunk count is unchanged and that search still finds the 30-day return passage.
- `support-agent/backend/tests/test_init_db.py`: new test `test_unreadable_policy_file_on_first_start_is_named_and_start_up_continues`.
- `support-agent/backend/tests/test_task_runner.py`: the "not available yet" test was replaced by `fake_python` stub tests: exit codes 0, 1 and 3 pass through, flags pass through, and an unknown option is rejected.

Deleted: none. No database table, column or index changed, and no dependency was added.

## Red evidence (failing output before each Green)

- **Step 3** (`test_ingest_sync.py`, 14 tests): `TypeError: run() got an unexpected keyword argument 'sync'` appeared 27 times (tests plus `restore_kb` teardowns), together with `AttributeError: module 'ingest' has no attribute 'UsageError'`.
- **Step 3 mutation check:**
  - With the advisory lock removed and the race test given a 1 s embedder delay, the overlap test failed with `UniqueViolation ... Key (source, "position")=(alpha.md, 0) already exists`.
  - Without the delay the race test passed even with no lock, so it did not prove anything. The delay was then added (`CountingEmbedder(delay=1.0)`).
- **Step 4** (command line):
  - `ingest.py: error: unrecognized arguments: --sync` with `assert 2 == 0`.
  - `assert 0 == 1`: `KNOWLEDGE_DIR` was ignored.
  - `assert 2 == 3`.
- **Step 5:** `AssertionError: assert ('added=7' in '...' and 'skipped=1' in 'component=init event=ingested added=7 chunks=40 embedder=hash')`.
- **Step 6:**
  - `Left contains one more item: ('rag/ingest.py',)`.
  - `module 'app.api.admin' has no attribute 'db_connect'`.
  - `'Reset failed: db/seed.py exited with code 1: boom' != 'Reset failed at step seed: ...'`.
  - `assert 'component=reset event=step_ok step=seed' in []`.
  - Not an expected failure: one test bug, `'_IncludedRouter' object has no attribute 'path'`. The route test now reads `app.openapi()["paths"]`.
- **Step 7:** `task kb-sync: not available yet (u3)` with `assert 1 == 0` and `assert 1 == 3`, plus `assert 1 == 2` for the unknown-option case.
- **Step 8:**
  - The end-to-end tests and the strengthened `test_rag` test passed on their first run, because Steps 3 and 6 had already built the behaviour.
  - To prove they can fail, plain ingest was temporarily mutated back to the old pruning behaviour (`if True: _remove_orphans`). Both `test_answers_survive_removed_files_and_reset` and `test_retrieval_works_after_source_files_removed` then failed with `assert (7 == 0)`. The mutation was reverted.

## Results

- Unit-scoped command (`test_ingest_sync`, `test_kb_end_to_end`, `test_reset`, `test_rag`, `test_init_db`, `test_task_runner`): 63 passed, 0 failed.
- Unit coverage command:
  - `rag/ingest.py` 96%. Missing: lines 60-62 (the `OSError` branch), 195 (the `allow-empty` argparse line) and 226 (the `__main__` guard).
  - `app/api/admin.py` 92%; `db/init_db.py` 82%.
- Full backend suite (inside `check.sh --full`, step `backend-tests`): 272 tests collected, all passed (baseline 238).
- `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`: every step passed.
  - The steps were lockfiles, structure, ruff, ruff-format, eslint, prettier, typecheck, vitest (12), database, backend-tests, frontend-build, vitest-coverage and diff-coverage.
  - Diff coverage against HEAD was 88% (444 changed lines, 50 missing; floor 80%). This diff also includes the uncommitted u1 and u2 changes in the working tree.
  - `rag/ingest.py` was at 95.1% of its changed lines, and `app/api/admin.py` at 100%.
- The first full-check run failed at `structure` (docs_paths): `docs/ai-dlc/work-plan.md: refers to missing path 'rag/ingest.py'`. The work-plan line was changed to `backend/rag/ingest.py`, and the check was re-run green.
- `rag/eval_retrieval.py --verbose`, before and after, was identical: hit@1 96%, hit@4 100%, MRR 0.98, 28/28 confident, 0/6 out-of-scope confident. Retrieval and chunking code did not change.

## Key decisions

- **Old tests adapted (Step 3).** The report keys changed, and plain `--rebuild` is now refused (BR1.10). So two existing `test_rag.py` tests were moved to the new keys and to `sync=True, rebuild=True`. The `init_db` log line was switched to the new keys in Step 3, so that the suite stayed green before Step 5 added `skipped`.
- **Removed sources are named.** In sync mode the report prints one `removed: <source>` line per removed source (NFR9.1). The W2 example block only shows the `no file` line for ingest mode.
- **CLI tests mostly in-process.** Four of the five CLI tests call `ingest.main(argv)` in-process (with `KNOWLEDGE_DIR` monkeypatched), so coverage measures `main`. One test, `test_cli_sync_prints_the_report_and_exits_0`, runs a real subprocess with the `KNOWLEDGE_DIR` environment override.
- **Exit 3 test.** The exit-3 case uses an unknown `EMBEDDING_PROVIDER`, which fails before any change. Rollback inside the transaction is proven separately by `test_failing_embedder_rolls_the_whole_run_back`.
- **Unknown kb-sync options.** `task.sh kb-sync` rejects options other than `--allow-empty` and `--rebuild` with exit 2, which is input validation at the boundary.
- **`task.sh reset` unchanged.** It still runs plain ingest after seed and migrations. Plain ingest no longer removes anything, so it cannot empty the knowledge base. Only its comment changed.

## Not run

- `bash support-agent/scripts/verify.sh` (the end-to-end skeleton check against the running Docker stack) was not run. It is not part of this unit's plan.
- The real fastembed path of the new `ingest.py` against the demo `shop` database was not run. Tests use the hash and fake embedders. The eval script reads `shop` but does not ingest.
