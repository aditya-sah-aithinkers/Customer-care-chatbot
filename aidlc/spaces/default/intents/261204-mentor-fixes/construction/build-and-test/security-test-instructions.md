# Security Test Instructions

Sources: the seven unit records under `construction/u1-*` to `construction/u7-*` (`code-summary.md`, `unit-test-instructions.md`, `traceability.json`), `inception/requirements-analysis/requirements.md`, team.md (Testing Posture), and the runs recorded in `test-results.md`.

| Target | Covered by | Status |
|---|---|---|
| NFR5: operator token from the environment only, at least 32 chars, constant-time compare, never logged | `test_operator_config.py`, `test_operator_auth.py` (u5) | Met |
| FR8.1 and FR8.2: operator routes 404 when off, 401 without a token; nginx does not forward them | `test_operator_auth.py`, `test_route_inventory.py`, `test_nginx_config.py`, `verify.sh` 3/6 | Met |
| NFR3.1 to NFR3.5: browser token only in sessionStorage, Bearer only on operator calls, cleared on 401/404 | Vitest `useOperatorAccess`, `client`, `SupportChatPage` tests (u6) | Met |
| NFR5.30: no secrets in docs | `test_docs.py::test_docs_contain_no_secrets` (u7) | Met |
| Lint for unsafe patterns | Ruff and ESLint in `check.sh` | Met |

Known limits (no rate limiting, plain HTTP, port 8000 published, single replica) are recorded in `support-agent/docs/production-readiness.md`. No dependency vulnerability scan is in the local check.
