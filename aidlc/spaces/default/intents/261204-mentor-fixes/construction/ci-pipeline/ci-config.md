# CI Configuration

Sources: team.md (Way of Working Q1, Q2, Q10; Deployment Q3, Q9), `construction/u2-quality-gates/code-generation/code-summary.md`, `construction/build-and-test/test-results.md` and `cross-unit-traceability.md`, and `.github/workflows/ci.yml` as it is now.

**File:** `.github/workflows/ci.yml`. u2 built it, moving it from `support-agent/.github/workflows/ci.yml`; Build and Test re-checked it on 2026-12-07.

| Item | Value |
|---|---|
| Trigger | `push` to `main` |
| Permissions | `contents: read` |
| Runner | `ubuntu-latest`, one job `check` with `working-directory: support-agent` |
| Setup | Python 3.11 with hash-pinned `requirements-dev.txt`; Node with `npm ci` from `package-lock.json` |
| Main step | `bash scripts/check.sh --full`, the same script the local hooks run. `COVERAGE_BASE` is the previous push (`github.event.before`), falling back to `HEAD~1` on a first push |
| Reports (non-blocking) | `pip-audit` for runtime and dev deps, and `npm audit --omit=dev`, written to the step summary |
| End-to-end | `bash scripts/verify.sh` when the `GEMINI_API_KEY` repository secret is set; otherwise a notice that it was skipped |
| Secrets | Only `GEMINI_API_KEY`, as a repository secret. It is written to a runner-local `.env` and never echoed |

No change was needed at this stage: the workflow already runs the commands Build and Test recorded.
