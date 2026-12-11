# Integration Test Instructions

Sources: the seven unit records under `construction/u1-*` to `construction/u7-*` (`code-summary.md`, `unit-test-instructions.md`, `traceability.json`), `inception/requirements-analysis/requirements.md`, team.md (Testing Posture), and the runs recorded in `test-results.md`.

| Boundary | Covered by | Command |
|---|---|---|
| Browser -> nginx -> FastAPI -> agents -> MCP servers -> Postgres/pgvector | `verify.sh` step 6/6, the scripted chat question that must return a grounded, cited policy answer | `bash support-agent/scripts/verify.sh` |
| Public proxy blocks operator routes | `verify.sh` step 3/6 | same |
| Backend with a real database (`shop_test`) | backend pytest suite: session rebuild, RAG, concurrency, operator auth | `check.sh --full` (backend-tests) |
| Frontend with the API (stubbed fetch/SSE) | Vitest page and hook tests | `check.sh --full` (vitest) |

The skeleton check needs a real LLM key in `.env`.
