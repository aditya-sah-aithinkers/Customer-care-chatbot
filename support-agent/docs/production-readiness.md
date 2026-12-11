# Production readiness

What separates this proof of concept from a production service (mentor issue 21), with status
and proof. Status: **done**, **partial** or **not done**.

| Item | Status | Proof |
|---|---|---|
| Operator endpoints closed by default, Bearer token when on | done | `backend/tests/app/test_operator_auth.py`, `backend/tests/app/test_operator_config.py`, `backend/tests/app/test_route_inventory.py` |
| Public proxy blocks operator paths | done | `backend/tests/repo/test_nginx_config.py`, step 3 of `scripts/verify.sh` |
| Honest health and readiness (`/health/ready`) | done | `backend/tests/app/test_health_ready.py`, `backend/tests/mcp/test_mcp_startup.py` |
| Errors logged, never swallowed | done | `backend/tests/app/test_swallowed_errors.py` |
| Bounded agent context; sessions survive a restart | done | `backend/tests/agent/test_context_bounds.py`, `backend/tests/app/test_session_rebuild.py` |
| Knowledge base survives file removal and Reset | done | `backend/tests/rag/test_kb_end_to_end.py` |
| One-command start with database initialisation | done | `backend/tests/app/test_init_db.py`, `scripts/verify.sh` |
| Quality gates (lint, types, tests, 80% changed-line coverage) | done | `scripts/check.sh`, `backend/tests/repo/test_git_hooks.py`, `backend/tests/repo/test_diff_coverage.py` |
| CI after every push to `main` | done | `backend/tests/repo/test_ci_workflow.py` |
| Pinned, hashed dependencies | done | `backend/tests/repo/test_lockfiles.py` |
| Accessible UI (axe, keyboard, contrast) | done | `frontend/src/a11y.test.tsx`, `frontend/src/theme/colors.test.ts` |
| Secrets only from the environment | done | `backend/tests/app/test_operator_config.py`, `backend/tests/repo/test_docs.py` (secret scan) |
| API contract covers every route | done | `backend/tests/repo/test_docs.py` |
| HTTPS | not done | Planned at the load balancer: [cloud-deployment-plan.md](cloud-deployment-plan.md) |
| Real customer authentication | not done | Demo customer picker only (see limits) |
| Rate limiting | not done | See limits |
| Horizontal scaling | not done | See limits |
| Cloud deployment | partial | Written plan only: [cloud-deployment-plan.md](cloud-deployment-plan.md) |
| Monitoring and alerts | partial | Structured logs and readiness probe; no metrics or alerts yet |

## Known limits

1. **Demo customer picker.** The customer chooses a demo account from a list; there is no login.
   Anyone can chat as any demo customer. Production needs real authentication (FR8.3).
2. **No rate limiting** on the operator routes or on `GET /api/operator/status`, so a token can
   be guessed at network speed (a 32+ character random token makes this impractical, but a
   limit belongs at the proxy).
3. **Port 8000 is published** by `docker-compose.yml`, so the backend is reachable without nginx
   on the host. Fine locally; a cloud deploy keeps the backend private.
4. **Plain HTTP.** The Bearer token travels unencrypted locally; TLS is planned at the load
   balancer.
5. **Token length is not hidden.** The constant-time compare (`hmac.compare_digest`) protects the
   value, but it does not hide the token's length.
6. **Operator prefix blocks** in `infra/nginx.conf` also match sibling paths that start the same
   way (none exist today; `backend/tests/app/test_route_inventory.py` catches a new route).
7. **Single replica.** The session cache and the per-session locks are in memory, so only one
   backend process may run; a second replica needs shared state (for example Redis).
8. **Coverage tool misses untracked files.** `scripts/check.sh` runs diff-cover without
   `--include-untracked`, so a new file not yet added to git is not in the changed-line figure.
9. **LLM dependence.** Answers depend on an external model's availability and rate limits.
