# Performance Test Instructions

Sources: the seven unit records under `construction/u1-*` to `construction/u7-*` (`code-summary.md`, `unit-test-instructions.md`, `traceability.json`), `inception/requirements-analysis/requirements.md`, team.md (Testing Posture), and the runs recorded in `test-results.md`.

| Target | Check | Status |
|---|---|---|
| NFR4: `/health/ready` within 2 s, 503 when a dependency is down | backend health tests (u1) | Met (unit and integration tests) |
| NFR8: backend ready within 3 min from `docker compose up` with images built | `verify.sh` prints "backend start until healthy: N s" | Checked on this machine at each unit checkpoint; no load test |
| NFR6: LLM payload within budget (28,000 chars) | `test_context_bounds.py` (u4) | Met |
| NFR3.11: frontend bundle growth at most 25 kB gzip | build output 55.35 kB gzip vs 53.13 kB baseline (+2.22 kB) | Met |

There is no load or soak test: there is no deployed environment and no later stage owns one, so throughput under load stays unverified (listed in `docs/production-readiness.md`).
