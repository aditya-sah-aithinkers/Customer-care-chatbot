## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-04T14:55:31Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | support-agent/backend/db/init_db.py > run() and support-agent/backend/db/schema.sql line 1 (DROP TABLE IF EXISTS) / seed.py line 289 (TRUNCATE) | The init decides "full init" when any one expected table is missing. It then calls seed.seed(apply_schema=True), which runs schema.sql (DROP TABLE ...) and a TRUNCATE. A database that is only one migration behind (the code summary records the demo `shop` database missing `chat_turns`) therefore loses all its shop data, tickets, audit rows and chat history, not just gains the missing table. The code summary says this happened to the demo database during the run. The 7 init tests cover "empty" and "interrupted" cases but do not pin what happens to existing rows when only a newer migration is absent. | Either apply only the missing migrations when the base tables exist (no schema.sql DROP), or require an explicit opt-in (flag or env var) before dropping a database that already holds rows. Add a test that a database with data and one missing migration table keeps its rows. If the destructive behaviour is intended per BR3.1, state it in docs/deployment.md and the README. | New |
| R-02 | Minor | support-agent/backend/app/api/health.py > _log_change / _last_not_ready | A module-level global tracks the last not-ready state. It is shared across requests and across tests, and is not lock-protected. It is harmless (a worst case of a duplicate or missed log line), but tests that rely on "logged on change only" depend on resetting it. | Reset it in a fixture, or note the limitation. Not blocking. | New |
| R-03 | Minor | support-agent/scripts/verify.sh > seconds_between and the backend-start timing (date -d) | `date -d "<docker timestamp>"` is a GNU date feature. It works in Git Bash on Windows, but fails on macOS/BSD date. Because `set -e` is not used and the output is only informational, it prints a wrong or empty number instead of aborting. The timing lines are the only affected part. | Guard the timing block (skip it when `date -d` fails) or use Python for the arithmetic. | New |
| R-04 | Minor | support-agent/docker-compose.yml > init and backend (db credentials) | The `support:support` password is hard-coded in the Compose file and in the verify.sh `DATABASE_URL_TEST`. This is acceptable for the local demo database. Nothing leaks into logs or health bodies (the leak of the database URL in the old 503 is fixed, and tests pin it). | None needed for U1. Note it for the cloud deployment plan. | New |
| R-05 | Minor | support-agent/backend/db/init_db.py > expected_tables() and CREATE_TABLE regex | Expected tables are parsed from SQL text with a regex. This is fragile for quoted or schema-qualified names, and for names inside comments, and a false "missing" table would trigger the destructive re-seed above. It works for the current files. | Cover comments/quoted names with a test, or query pg_catalog against a declared list. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Unit-scoped pytest, 7 files, from backend/ | PASS: 54 passed in 92 s, rc 0 | Matches the code summary (47 + later skeleton tests). Tests run against the test database. |
| bash support-agent/scripts/verify.sh | Not re-run (the orchestrator reports all 5 steps passed) | Not independently confirmed by me. |

### Summary

The roots fix, the readiness endpoint (one body shape, no connection-string leak, 1.5 s database timeout), the embedder cache, the skeleton check and the frontend build fix are all consistent with the design. The Triage -> Policy -> Checker flow and the MCP tool inputs and outputs are untouched, and the contract and schema updates are in place. The one real concern is that init can wipe an existing, populated database when only a single migration table is absent. That is one Major, so the verdict is READY, but the person should weigh it at the gate.
