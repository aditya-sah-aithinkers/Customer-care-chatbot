# Test Results

Sources: the seven unit records under `construction/u1-*` to `construction/u7-*` (`code-summary.md`, `unit-test-instructions.md`, `traceability.json`), `inception/requirements-analysis/requirements.md`, team.md (Testing Posture), and the runs recorded in `test-results.md`.

Run on 2026-12-07 on the assembled workspace (Windows, Git Bash).

| Run | Command | Exit | Result |
|---|---|---|---|
| Full local check, 1st | `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` | 1 | Stopped at the `structure` step. The architecture rule read imports of the u6 test helper `src/test/backend.ts` as frontend-to-backend imports. |
| Fix | Renamed the helper to `src/test/fakeApi.ts` and updated 3 test imports; no production change | - | `architecture.py` exit 0; Vitest 86/86; typecheck clean |
| Full local check, 2nd | same | 0 | All steps passed: lockfiles, structure, ruff, ruff-format, eslint, prettier, typecheck, vitest (86 passed), database, backend tests (all passed, 354 test functions), frontend build, vitest coverage (lines 84.23%), diff coverage 92% |
| End-to-end | `bash support-agent/scripts/verify.sh` (unit checkpoints u5, u6, u7) | 0 | 6/6 steps, grounded answer about the 30-day return window with a cited source |

The per-unit commands in the `unit-test-instructions.md` files are subsets of the full suites above, so they were not run a second time.

## Target verification

| Target | Evidence | Status |
|---|---|---|
| NFR1: 80% on new and changed code | diff coverage 92%; backend 86.0%, frontend 84.2% totals | Met |
| Existing suite stays green | full check exit 0 | Met |
| Each mentor issue has a test or verification step | `test_docs.py` checklist test; `docs/mentor-issues-checklist.md` | Met |
| NFR3 accessibility (AA) | Vitest axe (contrast rule off), contrast unit test, keyboard test, all in jsdom | Met in jsdom; not checked in a real browser |
| NFR8 start-up within 3 min | `verify.sh` timing on this machine | Met locally |
