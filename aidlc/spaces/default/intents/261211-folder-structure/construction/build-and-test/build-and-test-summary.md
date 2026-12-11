# Build and Test Summary: folder structure refactor

Based on `code-generation-plan.md`, `unit-test-instructions.md` and `code-summary.md`.

## Status

Build succeeded. Ready: build, test and local run.

## Test inventory

Minimal strategy: unit tests only, so no integration, performance or security instruction files. The existing suites and the running-app checks were also run.

## Coverage expectations

At least 80% line coverage on new and changed code. No Units in this work.

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| T1 | requirements NFR1 | HTTP and MCP behaviour and agent flow unchanged | Route and tool tests pass; one planned text change plus the reset error wording | `test-results.md`, `code-summary.md` | build-and-test | Met |
| T2 | requirements NFR2, Testing Contract | No test fails or is newly skipped; total not lower than 451 backend, 86 frontend | 468 and 86 passed, 0 failed, 0 skipped | `test-results.md` | build-and-test | Met |
| T3 | requirements NFR2, team Testing Posture | Changed-line coverage at least 80% | 100% | `check.sh --full` diff-coverage step | build-and-test | Met |
| T4 | requirements NFR3 | Local check passes | Passed | `check.sh --full` exit 0 | build-and-test | Met |
| T5 | requirements NFR4 | Docker app starts, ready, one grounded chat answer | Ready with five servers; answer cited the returns policy | `test-results.md` | build-and-test | Met |
| T6 | requirements NFR5 | No new third-party dependency, nothing pushed | Dependency files unchanged; no push | `git diff HEAD` on dependency files | build-and-test | Met |

## Known limitations

- The restructure is not committed yet and only partly staged; commit all of it together.
- A comment in `backend/db/migrations/003_knowledge_base.sql` still shows the old ingest command.
- A failed operator reset now says `-m db.seed` or `-m db.apply_migrations` in its error text.
- Container test runs no longer include the tooling tests.
- Not run: `verify.sh` as one script, a live operator reset, GitHub Actions.
