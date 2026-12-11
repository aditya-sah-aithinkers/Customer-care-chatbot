# Reliability Requirements: u5-operator-security

Sources: `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR1, NFR5, NFR9), `construction/u5-operator-security/functional-design/rules.md` (BR1.1-BR5.2) and `functional-spec.md` (W1-W4), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q6 in `functional-design/functional-design-questions.md`.

No question was needed: NFR5 sets the token rules and Q1-Q6 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR9.10 | A wrong operator configuration stops start-up with a clear message instead of starting half-protected (BR1.1, BR1.2) | Start-up tests (NFR5.2) |
| NFR9.11 | Customer chat works the same in both modes: the chat routes, `/api/customers`, `/api/llm` and `/health/*` need no token, and the skeleton check passes with mode off (the Compose default) | Tests with mode on and no token on the chat routes; `verify.sh` passes |
| NFR9.12 | The local operator override (`docker-compose.operator.yml`) starts the stack with operator tools reachable through the browser port when `.env` holds a valid token, and refuses to start the backend without one | Manual verification step recorded in `code-summary.md`; config test that the override mounts `nginx.local.conf` and sets `OPERATOR_MODE=on` |
