## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | support-agent/backend/app/api/admin.py > run_command / run_step (lines 34-49) | The Reset error body carries the last 1500 characters of the script's stderr. The password test only proves a fake DATABASE_URL in the environment is not echoed. A script that printed a DSN itself would leak it. psycopg errors do not print the password, so the risk is low. | Optionally redact `://user:pass@` patterns from the message before it is returned or logged. | New |
| R-02 | Minor | support-agent/backend/rag/ingest.py > run (lines 163-180) | The advisory lock is held while embedding. A second run waits for the whole embed, which is the designed behaviour (BR1.11) but means a slow first sync blocks start-up ingest with no timeout. | Optionally note the wait in the runbook, or add a lock timeout later. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Unit-scoped pytest (test_ingest_sync, test_kb_end_to_end, test_reset, test_rag, test_init_db, test_task_runner) with Postgres up | All 63 tests passed, none failed or skipped | The unit's behaviour holds against a real database. Policy files were not touched (git status on backend/knowledge is clean). |

### Summary

BR1.1 to BR3.1 are implemented as designed and tested:
- Plain ingest never deletes, and only sync removes orphans.
- Skipped files count as present, so their chunks are kept.
- A sync with no readable file is refused unless `--allow-empty` is given.
- `--rebuild` without `--sync` is exit 2.
- Each run is one transaction under `pg_advisory_xact_lock`, and a failure rolls back with exit 3.
- Reset runs seed and migrations from the backend folder, never runs ingest, and names the failing step.
- `task.sh kb-sync` passes the exit code through.

Other checks:
- SQL parameters are bound.
- No HTTP route starts a sync, and a test asserts this.
- The `POST /api/reset` fields are unchanged, and the api-contract note matches the code.
- All files are under 350 lines.
- I did not diff `main.py` or the MCP servers against the base. The working tree has other units' changes, so the diff would not isolate this unit. The unit's source manifest does not list `main.py` or the knowledge MCP tools as written files.

Only two Minor findings, so the verdict is READY.
