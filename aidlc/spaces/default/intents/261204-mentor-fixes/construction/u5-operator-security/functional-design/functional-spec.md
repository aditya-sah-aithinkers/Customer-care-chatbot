# Functional Specification: u5-operator-security

Sources: `inception/units-generation/unit-of-work.md` (U5), `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR5, NFR9), answers Q1-Q6 in `functional-design-questions.md`; data shape in `entities.md`, decision logic in `rules.md`. There is no `stories.md` and no `components.md`; the existing routes (`backend/app/api/*.py`), `app/main.py`, `infra/nginx.conf` and `docker-compose.yml` are the de-facto domain design.

Fixed boundaries: the Triage -> Policy -> Checker flow, every MCP tool's inputs and outputs, and every operator endpoint's request and response shapes do not change. `/api/call` only gains the token requirement. New: `GET /api/operator/status`, and the 404/401 responses, written to `docs/api-contract.md` and `schemas.py` first. The UI side (showing operator tools, entering the token) belongs to u6.

## W1. Start-up

1. Read `OPERATOR_MODE` (default `off`) and `OPERATOR_TOKEN` from the environment (BR1.1).
2. Mode `on` with a missing or short token, or an unknown mode value -> start-up stops with a message naming the variable and the rule, never the value; log `component=operator event=config_invalid` (BR1.2, BR1.3).
3. Log `component=operator event=mode value=<on|off>` once.

## W2. A request to an operator endpoint

1. Mode off -> 404 `{ "detail": "Not Found" }`, nothing runs (BR2.1).
2. Mode on, header missing or not `Bearer <token>` -> 401 `{ "detail": "Operator token required." }`, `WWW-Authenticate: Bearer`, log `event=auth_failed reason=missing` (BR2.2, BR3.1).
3. Mode on, token wrong (constant-time compare) -> the same 401, log `reason=invalid` (BR2.2, BR3.1).
4. Mode on, token right -> the endpoint runs as today; log `event=action path=<path>` (BR2.3, BR3.1).

The check is one shared guard attached to the operator routers or routes, not repeated inside each handler. A route-inventory test classifies every registered route (BR2.4).

## W3. `GET /api/operator/status`

| Mode | Header | Response 200 |
|---|---|---|
| off | none | `{ "enabled": false }` |
| off | any | `{ "enabled": false, "authorized": false }` |
| on | none | `{ "enabled": true }` |
| on | valid Bearer | `{ "enabled": true, "authorized": true }` |
| on | missing-format or wrong | `{ "enabled": true, "authorized": false }` |

Never 401, no reason, no token (BR4.1).

## W4. Proxy

- `infra/nginx.conf` (used by `docker-compose.yml`, the public config): operator paths -> `return 404` inside nginx; other `/api/` and `/health/` forwarded as today (BR5.1).
- `infra/nginx.local.conf`: forwards everything, as `nginx.conf` does today (BR5.2).
- `docker-compose.operator.yml`: override that mounts `nginx.local.conf` and sets `OPERATOR_MODE=on`; the token still comes from `.env`. Use: `docker compose -f docker-compose.yml -f docker-compose.operator.yml up`.
- `.env.example` lists `OPERATOR_MODE=off` and an `OPERATOR_TOKEN=` placeholder with the 32-character rule; README says how to turn operator mode on.

## State: operator access

```mermaid
stateDiagram-v2
    [*] --> Off: OPERATOR_MODE unset or off
    [*] --> On: OPERATOR_MODE=on and token 32+ chars
    [*] --> Refused: bad mode value, or on with missing/short token
    Off --> Off: operator request -> 404
    On --> On: no or wrong token -> 401 (logged)
    On --> On: valid token -> works (logged)
    Refused --> [*]: start-up stops
```

Text version: at start-up the backend is in operator mode off, on, or it refuses to start. Off answers 404 to every operator route. On answers 401 without a valid token and runs the route with one; both are logged without the token.

## Entity relationships (derived from `entities.md`)

```mermaid
erDiagram
    OperatorSettings ||--o{ OperatorEndpoint : "guards"
    OperatorEndpoint }o--|| OperatorCredential : "checked against"
    OperatorSettings ||--|| OperatorStatus : "reported by"
    ProxyConfig ||--o{ OperatorEndpoint : "blocks or forwards"
```

## Rules summary (derived from `rules.md`)

| Workflow | Rules |
|---|---|
| W1 Start-up | BR1.1, BR1.2, BR1.3 |
| W2 Operator request | BR2.1-BR2.4, BR3.1 |
| W3 Status | BR4.1 |
| W4 Proxy | BR5.1, BR5.2 |

## Acceptance scenarios (tests in Code Generation)

| Scenario | Expected | Covers |
|---|---|---|
| Mode off; each of the 14 operator routes, with and without a token | 404 `Not Found`; nothing runs (e.g. Reset not called) | FR8.1, BR2.1 |
| Mode on; each operator route with no header, a non-Bearer header, a wrong token | 401 fixed body; log `auth_failed` with reason; no token text in any log line | FR8.1, BR2.2, BR3.1, NFR5 |
| Mode on; valid token on `/api/reset` (stubbed steps), `/api/call`, `/api/db`, `/api/gateway` | Same responses as today; log `event=action` | FR8.1, BR2.3 |
| Every registered route | In the operator set or the public list, else the test fails naming it | BR2.4 |
| Start-up with mode on and a 31-character token; with no token; with `OPERATOR_MODE=maybe` | Refused, message names the variable, never the value | NFR5, BR1.1, BR1.2 |
| Status route, all five rows of W3 | As in the table; never 401 | BR4.1 |
| `infra/nginx.conf` parsed by a test: one `^~` block per operator path returning 404 | Every operator path has a block; no block has `proxy_pass`; `/api/chat/stream`, `/api/customers`, `/api/operator/status` are not matched by any block | FR8.2, BR5.1 |
| Through the running Compose stack: `/api/reset`, `/api/reset/`, `/api/reset?x=1`, `/api/%72eset`, `/api//reset`, `/api/db/orders` via the frontend port | 404 from nginx for each | FR8.2, BR5.1 |
| Mode off: `GET /api/reset` (wrong method) | 404, not 405 | BR2.1 |
| Token with non-ASCII characters, token of a different length | 401 `invalid`, no exception | BR2.2 |
| Status route with a wrong token | `authorized: false`, logged `status_check_failed`, no token text | BR4.1 |
| Through the running Compose stack (verify), `/api/reset` via the frontend port | 404 from nginx; the chat skeleton check still passes | FR8.2 |
| Chat routes with mode on and no token | Work as today | BR2.4 |
