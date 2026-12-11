# Security Requirements: u5-operator-security

Sources: `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR1, NFR5, NFR9), `construction/u5-operator-security/functional-design/rules.md` (BR1.1-BR5.2) and `functional-spec.md` (W1-W4), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q6 in `functional-design/functional-design-questions.md`.

No question was needed: NFR5 sets the token rules and Q1-Q6 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR5.1 | `OPERATOR_TOKEN` is read only from the environment; no default value, no config file, no command-line flag (BR1.3) | Review; test that the settings module has no default token |
| NFR5.2 | With `OPERATOR_MODE=on`, start-up refuses a missing token or one shorter than 32 characters; an unknown `OPERATOR_MODE` value also refuses; the message names the variable and the rule, never the value (BR1.1, BR1.2) | Tests on settings loading with 31-char, empty and missing tokens and `OPERATOR_MODE=maybe` |
| NFR5.3 | Token comparison is constant-time: `hmac.compare_digest` on UTF-8 bytes; a token that cannot be encoded counts as invalid, with no early return on length (BR2.2) | Test with non-ASCII and different-length tokens: 401, no exception; review |
| NFR5.4 | The token value never appears in any log line, response body, exception message or `repr` of the settings object (BR1.3) | Tests: caplog over every refused, allowed and status request plus start-up refusal contains no token text; `repr(settings)` hides it; no code path logs request headers, and the operator guard never includes the header in an exception |
| NFR5.5 | With mode off, all 14 operator paths (15 method-route handlers) answer 404 `Not Found` for every method; with mode on, a missing or wrong token answers 401 with one fixed body; 404 is decided before 401 (BR2.1, BR2.2) | Parametrised tests over the route set and methods |
| NFR5.6 | Every registered route is either an operator route or on the public list; an unclassified route fails the test (BR2.4) | Route-inventory test over `app.routes` |
| NFR5.7 | The public nginx config answers 404 for every operator path, including trailing-slash, sub-path, query-string, percent-encoded and double-slash forms, without contacting the backend (BR5.1) | Config-parse test, plus `verify.sh` requests through the frontend port to `/api/reset`, `/api/reset/`, `/api/reset?x=1`, `/api/%72eset`, `/api//reset` and `/api/db/orders`, each expecting 404 |
| NFR5.8 | Known limits, recorded for the production-readiness doc (u7): no lockout or throttling on 401s or status checks; the backend port 8000 is published by Compose, so nginx can be bypassed locally and the backend guard is the real control; nginx serves plain HTTP, so the token travels unencrypted (TLS belongs to the cloud deployment plan, FR9.2); the operator prefix blocks also match sibling paths that start the same way (none exist today, and the route-inventory test catches a new one); `compare_digest` does not hide the token's length | Listed in `code-summary.md` and the u7 readiness doc |
| NFR5.9 | With operator mode off, the API docs (`/docs`, `/redoc`, `/openapi.json`) are disabled (404), so the operator routes are not listed; with mode on they stay available as today | Test with the test client in both modes |
| NFR1.1 | New and changed code reaches 80% changed-line coverage (`check.sh --full`) | diff-coverage step |
