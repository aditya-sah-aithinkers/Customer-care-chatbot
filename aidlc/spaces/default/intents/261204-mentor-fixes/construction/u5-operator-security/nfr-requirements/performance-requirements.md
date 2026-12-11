# Performance Requirements: u5-operator-security

Sources: `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR1, NFR5, NFR9), `construction/u5-operator-security/functional-design/rules.md` (BR1.1-BR5.2) and `functional-spec.md` (W1-W4), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q6 in `functional-design/functional-design-questions.md`.

No question was needed: NFR5 sets the token rules and Q1-Q6 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR5.10 | The operator guard adds no database or network call: it compares one header in memory, so it adds well under 1 ms per request | Review; the guard has no I/O (test asserts no DB connection is opened on a refused request) |
| NFR5.11 | A refused operator request (404 or 401) runs none of the endpoint's work: no database connection, no MCP call, no subprocess | Tests with a stubbed Reset `run_command`, `db_connect` and `call_mcp_tool` that fail if called |
