# Business Rules: u5-operator-security

Sources: `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR5, NFR9), `inception/units-generation/unit-of-work.md` (U5), answers Q1-Q6 in `functional-design-questions.md`, entities in `entities.md`.

```yaml
rules:
  - id: BR1.1
    statement: Operator mode is off unless OPERATOR_MODE is "on".
    category: policy
    applies_to: [OperatorSettings]
    trigger: start-up
    logic: IF OPERATOR_MODE is unset or "off" THEN mode off; IF "on" THEN mode on; ELSE refuse start-up naming OPERATOR_MODE and the allowed values
    violation: operator tools are exposed on a fresh install
    source: [FR8.1, Q3]
  - id: BR1.2
    statement: With operator mode on, start-up refuses a missing token or one shorter than 32 characters.
    category: validation
    applies_to: [OperatorSettings]
    trigger: start-up with mode on
    logic: IF OPERATOR_TOKEN is missing or shorter than 32 characters THEN refuse start-up with a message naming OPERATOR_TOKEN and the 32-character minimum (never the value) AND log component=operator event=config_invalid
    violation: a guessable token protects reset and the tool console
    source: [NFR5]
  - id: BR1.3
    statement: The token is read only from the environment and never appears in a log line, response body or error message.
    category: constraint
    applies_to: [OperatorSettings, OperatorCredential]
    trigger: any request, log or error
    logic: the token value is held in memory only; logs and responses carry the outcome (missing, invalid, valid), never the value
    violation: the secret leaks through logs or responses
    source: [NFR5]
  - id: BR2.1
    statement: With operator mode off, every operator endpoint answers 404 with the same body as an unknown route.
    category: authorization
    applies_to: [OperatorEndpoint]
    trigger: a request to an operator endpoint with mode off
    logic: IF mode off THEN respond 404 { "detail": "Not Found" } whatever method or headers are sent (a wrong method also gets 404, not 405), and run nothing of the endpoint
    violation: operator tools can be found or used on a public deployment
    source: [FR8.1]
  - id: BR2.2
    statement: With operator mode on, an operator endpoint needs a valid Bearer token; otherwise it answers 401.
    category: authorization
    applies_to: [OperatorEndpoint, OperatorCredential]
    trigger: a request to an operator endpoint with mode on
    logic: IF the Authorization header is missing or not "Bearer <token>" THEN outcome missing; IF the token does not match (constant-time compare) THEN invalid - compare with hmac.compare_digest on UTF-8 bytes, and a token that cannot be encoded or has a different length is invalid without an early return; on missing or invalid respond 401 { "detail": "Operator token required." } with header WWW-Authenticate Bearer, and run nothing of the endpoint
    violation: anyone who reaches the backend can reset the shop or call payment tools
    source: [FR8.1, NFR5, Q2]
  - id: BR2.3
    statement: With operator mode on and a valid token, an operator endpoint works exactly as today.
    category: policy
    applies_to: [OperatorEndpoint]
    trigger: a request with a valid token
    logic: IF outcome valid THEN run the endpoint unchanged (same request and response shapes)
    violation: protection breaks operator workflows
    source: [FR8.1]
  - id: BR2.4
    statement: The operator endpoint set is the 14 routes in entities.md; every other /api route stays public, and a route added later is public only if it is listed as public.
    category: constraint
    applies_to: [OperatorEndpoint, PublicEndpoint]
    trigger: app start-up and the test suite
    logic: a test lists every registered route and fails if one is neither in the operator set nor in the public list
    violation: a new admin route ships unprotected
    source: [FR8.1, Q1]
  - id: BR3.1
    statement: Every refused operator request and every allowed operator action is logged without the token.
    category: policy
    applies_to: [OperatorCredential, OperatorEndpoint]
    trigger: BR2.2 refuses, or BR2.3 allows
    logic: on refusal log component=operator event=auth_failed path=<path> reason=<missing|invalid>; on success log component=operator event=action path=<path>; no lockout or delay (known limit, recorded)
    violation: probing or operator actions leave no trace
    source: [FR8.1, NFR9, Q6]
  - id: BR4.1
    statement: GET /api/operator/status is public and says whether operator mode is on and, when a token is sent, whether it is valid.
    category: policy
    applies_to: [OperatorStatus]
    trigger: GET /api/operator/status
    logic: respond 200 { enabled }; IF an Authorization header is sent THEN add authorized = (mode on AND token valid); never 401, never a reason, never the token; an authorized=false answer is logged as component=operator event=status_check_failed (no token), so probing leaves a trace; no throttling (same known limit as BR3.1)
    violation: the UI cannot tell whether to show operator tools, or the route becomes a token oracle with detail
    source: [FR8.1, Q5]
  - id: BR5.1
    statement: The public proxy config never forwards operator endpoints; it answers 404 itself.
    category: constraint
    applies_to: [ProxyConfig]
    trigger: a request through infra/nginx.conf
    logic: IF the normalised path (nginx decodes and merges slashes before matching) starts with an operator path - one `location ^~` prefix block per operator path (/api/reset, /api/call, /api/gateway, /api/race, /api/scenarios/, /api/db, /api/tools, /api/audit, /api/refunds, /api/escalations, /api/outbox, /api/lost-reports), which also catches trailing slashes, sub-paths and query strings - THEN return 404 without contacting the backend; all other /api/ and /health/ paths are forwarded as today. The backend guard (BR2.1, BR2.2) stays the real control, because the backend port can be reached directly
    violation: a public deployment exposes operator routes even when the backend is misconfigured
    source: [FR8.2, Q4]
  - id: BR5.2
    statement: A separate local proxy config forwards everything and is used only through a Compose override file.
    category: policy
    applies_to: [ProxyConfig]
    trigger: docker compose with the operator override file
    logic: infra/nginx.local.conf forwards all /api/ and /health/ paths; docker-compose.yml uses infra/nginx.conf; docker-compose.operator.yml mounts nginx.local.conf and sets OPERATOR_MODE=on (an override file wins over .env for that variable, which is the point of using it); OPERATOR_TOKEN still comes from .env, and start-up refuses if it is missing (BR1.2)
    violation: local operators lose the browser tools, or the public config forwards them
    source: [FR8.2, Q4]
```

## Summary

| ID | Rule | Source |
|---|---|---|
| BR1.1 | Mode off unless `OPERATOR_MODE=on` | FR8.1, Q3 |
| BR1.2 | Mode on needs a token of 32+ characters, else start-up refuses | NFR5 |
| BR1.3 | Token never logged or returned | NFR5 |
| BR2.1 | Mode off: operator routes 404 | FR8.1 |
| BR2.2 | Mode on: missing or wrong Bearer token gives 401, constant-time compare | FR8.1, NFR5, Q2 |
| BR2.3 | Valid token: works as today | FR8.1 |
| BR2.4 | Every route classified; unclassified route fails a test | FR8.1, Q1 |
| BR3.1 | Refusals and operator actions logged, no lockout | FR8.1, NFR9, Q6 |
| BR4.1 | Public status route: `enabled`, plus `authorized` when a token is sent | FR8.1, Q5 |
| BR5.1 | Public nginx answers 404 for operator routes | FR8.2, Q4 |
| BR5.2 | Local nginx config via Compose override forwards all | FR8.2, Q4 |
