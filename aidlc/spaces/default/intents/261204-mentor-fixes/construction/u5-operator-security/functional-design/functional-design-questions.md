# Functional Design Questions: u5-operator-security

Sources:
- `inception/units-generation/unit-of-work.md` (U5)
- `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR5, NFR9)
- the existing code:
  - `backend/app/api/admin.py`, `admin_demos.py`, `scenarios.py`, `tools.py`, `db_viewer.py`, `chat.py`
  - `backend/app/main.py`
  - `infra/nginx.conf`
  - `docker-compose.yml`

There is no `components.md`; the existing code structure is the domain design.

What the code does today:
- Every `/api` route is open to anyone who can reach the backend.
- The one nginx config (`infra/nginx.conf`) is used by Docker Compose. It forwards all of `/api/` and `/health/` to the backend.

FR8.1 names these operator endpoints:
- `POST /api/reset`
- `POST /api/call`
- `GET/POST /api/gateway`
- `POST /api/gateway-demo`
- `POST /api/race`
- `POST /api/scenarios/run`
- `GET /api/db`, `GET /api/db/{name}`

## Q1. The inspector's read-only data routes (`GET /api/tools`, `/api/audit`, `/api/refunds`, `/api/escalations`, `/api/outbox`, `/api/lost-reports`) show every customer's records and the tool list. Are they operator endpoints too?
A. Yes: they are behind operator mode and the token like the FR8.1 list. Only the chat routes (`/api/chat/*`, `/api/customers`, `/api/llm`), the new `/api/operator/status`, and `/health/*` stay public (Recommended)
B. No: only the FR8.1 list is protected
X. Other (please specify)

[Answer]: A

## Q2. How does the operator send the token?
A. `Authorization: Bearer <token>` header (Recommended)
B. A custom `X-Operator-Token` header
X. Other (please specify)

[Answer]: A

## Q3. What is the default for local `docker compose up`?
A. Operator mode off unless `.env` sets `OPERATOR_MODE=on` and `OPERATOR_TOKEN` (32+ characters). `.env.example` shows both, and README says how to turn it on (Recommended)
B. On by default in Compose, with the token required from `.env`
X. Other (please specify)

[Answer]: A

## Q4. FR8.2 says the public proxy must not forward operator endpoints. Today there is one nginx config, used by Compose. Which way?
A. Two configs: `infra/nginx.conf` (production/public) never forwards operator endpoints and answers 404 itself. A separate `infra/nginx.local.conf` forwards everything and is used by Compose only when operator mode is wanted, via a Compose override file (Recommended)
B. One config that never forwards operator endpoints; the operator uses the backend port (8000) directly
X. Other (please specify)

[Answer]: A

## Q5. What does `GET /api/operator/status` return?
A. `{ "enabled": true|false }` without a token. With an `Authorization` header it also returns `"authorized": true|false`, so the UI (u6) can check a token. It never returns 401 and never reveals the token or why it is wrong (Recommended)
B. `{ "enabled": true|false }` only; the UI finds out a token is wrong from a 401 on the first operator call
X. Other (please specify)

[Answer]: A

## Q6. A 401 for a missing or wrong token: anything beyond logging it?
A. Log `component=operator event=auth_failed path=<path> reason=<missing|invalid>` (never the token) and return 401 with a fixed message. No lockout or rate limit for the local demo; this is recorded as a known limit (Recommended)
B. Also slow down repeated failures from one client (a short delay after 5 failures in a minute)
X. Other (please specify)

[Answer]: A
