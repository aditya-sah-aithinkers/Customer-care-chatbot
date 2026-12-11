# Build Instructions

Sources: the seven unit records under `construction/u1-*` to `construction/u7-*` (`code-summary.md`, `unit-test-instructions.md`, `traceability.json`), `inception/requirements-analysis/requirements.md`, team.md (Testing Posture), and the runs recorded in `test-results.md`.

## Prerequisites
- Docker Desktop with Compose v2, Python 3.11, Node 20+, Git Bash on Windows.
- `support-agent/.env` copied from `.env.example`, with a real LLM key. Operator mode is off by default.

## Build
| What | Command (from `FDE_new/`) |
|---|---|
| Whole stack | `cd support-agent && docker compose up --build --wait` |
| Backend deps (local) | `cd support-agent && python -m venv .venv && .venv/Scripts/pip install -r backend/requirements.lock` |
| Frontend | `cd support-agent/frontend && npm ci && npm run typecheck && npm run build` |

## Verify the build
- `bash support-agent/scripts/verify.sh`: pre-flight, Compose up until healthy, operator paths blocked through nginx, backend tests in the container, frontend build, scripted grounded chat question.
- `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`: every local gate (see `test-results.md`).
