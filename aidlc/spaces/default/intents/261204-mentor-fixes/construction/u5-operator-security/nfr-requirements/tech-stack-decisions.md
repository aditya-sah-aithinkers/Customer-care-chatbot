# Tech Stack Decisions: u5-operator-security

Sources: `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR1, NFR5, NFR9), `construction/u5-operator-security/functional-design/rules.md` (BR1.1-BR5.2) and `functional-spec.md` (W1-W4), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q6 in `functional-design/functional-design-questions.md`.

No question was needed: NFR5 sets the token rules and Q1-Q6 settled the rest.

No new dependency.

| ID | Area | Choice | Rationale |
|---|---|---|---|
| NFR5.13 | Settings | `app/operator.py` (or `app/services/operator_auth.py`): an `OperatorSettings` dataclass loaded from the environment at start-up by `app/config.py`, with the token held in a field excluded from `repr` | Fails start-up early; keeps `main.py` wiring-only |
| NFR5.14 | Guard | One FastAPI dependency `require_operator` attached with `dependencies=[Depends(require_operator)]` on each operator route (or on dedicated operator routers); it raises 404 (mode off) or 401 (bad token) before the handler runs | One place for the rule; handlers and their request/response shapes stay unchanged |
| NFR5.15 | Mode-off 404 | One mechanism only: a small middleware that, when mode is off, answers 404 for any request whose path matches the operator path set (taken from the same list the route-inventory test uses), before routing; so wrong methods also get 404. The `require_operator` dependency handles only the mode-on 401 | BR2.1; single source of truth |
| NFR5.16 | Token check | `hmac.compare_digest(sent.encode(), expected.encode())` inside `try` (encoding errors -> invalid); `Authorization` parsed as `Bearer <token>` only | NFR5.3 |
| NFR5.17 | Status route | `GET /api/operator/status` in a new `app/api/operator.py`; response model `OperatorStatus` in `schemas.py` (contract first) | Q5 |
| NFR5.18 | Proxy | `infra/nginx.conf`: `location ^~ <path> { return 404; }` per operator path before the generic `/api/` block; `infra/nginx.local.conf` = today's config; `docker-compose.operator.yml` mounts it into the frontend container and sets `OPERATOR_MODE=on` on the backend | Q4; nginx normalises the URI before matching, so encoded and double-slash forms are caught |
| NFR5.19 | API docs | `FastAPI(docs_url=..., redoc_url=..., openapi_url=...)` set to `None` when operator mode is off | NFR5.9 |
| NFR1.2 | Tests | pytest with the FastAPI test client and monkeypatched settings; a config-parse test for nginx; `verify.sh` gains requests to blocked paths through the frontend port | team.md Testing Posture |

## Rejected

- **Session login or user accounts**: out of scope (requirements, Q6 of inception chose a token).
- **Throttling or lockout**: Q6 A; recorded as a known limit.
- **One nginx config with operator routes forwarded**: fails FR8.2.
