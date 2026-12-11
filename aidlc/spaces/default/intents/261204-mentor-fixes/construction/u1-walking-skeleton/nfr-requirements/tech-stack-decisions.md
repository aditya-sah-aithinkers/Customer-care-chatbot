# Tech Stack Decisions: u1-walking-skeleton

Sources: `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`; `functional-design/functional-spec.md` Decisions D1-D4; `requirements.md` Constraints (stack unchanged).

| Area | Choice | Rationale |
|---|---|---|
| Backend | Existing Python 3.11, FastAPI, uvicorn | Stack is fixed; no new framework |
| Init step | A small Python script in `backend/db/` run by a one-shot Compose service using the backend image | Reuses `seed.py`, `apply_migrations.py`, `rag/ingest.py`; no new image |
| Embedding cache | `FASTEMBED_CACHE_PATH` on a named Compose volume, passed as the fastembed cache folder | D2 / BR3.4; one download |
| Health | FastAPI `JSONResponse` with explicit status code | Defined 503 body instead of `{detail}` (BR2.2) |
| Container health | Compose `healthcheck` on `/health/ready` with `start_period` | D4; `up --wait` means usable |
| Compose | Docker Compose ≥ v2.20 (this machine: v5.0.0) | `service_completed_successfully` + `--wait` with a one-shot service |
| Skeleton check | Python 3 standard library only (`urllib`, `json`), run on the host | No installs on the host (Q3) |
| Verify script | Bash (Git Bash on Windows) | Recorded verification command `bash support-agent/scripts/verify.sh` |
| Tests | Existing pytest suite + new tests for config roots, readiness, init decisions and the check's event parsing | TDD (team.md); scripted SSE fixtures for the check parser so it is testable without an LLM |
| Logging | Python `logging` key-value lines | NFR9; no new dependency |

Rejected: a separate init image (duplication); `depends_on` on liveness (hides missing servers); a third-party HTTP client for the check (host install).
