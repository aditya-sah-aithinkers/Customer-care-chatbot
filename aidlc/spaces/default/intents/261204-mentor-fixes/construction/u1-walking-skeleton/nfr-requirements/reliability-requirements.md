# Reliability Requirements: u1-walking-skeleton

Sources: `requirements.md` NFR4, NFR8; `functional-design/rules.md` BR2.2, BR3.1-BR3.3; `functional-design/functional-spec.md` Error Handling.

| ID | Requirement | Target / behaviour |
|---|---|---|
| NFR4.3 | Readiness is honest | 503 whenever the database or any of the five configured MCP servers is not up; 200 only when all are up (BR2.2) |
| NFR4.4 | One failing MCP server does not stop the others from starting | Remaining servers start and are reported up; the failing one is down with its error |
| NFR8.6 | Init is idempotent on a fully initialised database | Second run changes no rows and exits 0 |
| NFR8.7 | Init recovers from an interrupted earlier init | Missing expected tables → full re-init succeeds (BR3.1) |
| NFR8.8 | Failed init fails fast and visibly | Non-zero exit naming the step; backend not started (BR3.3) |
| NFR8.9 | Demo data is durable across restarts | Data on the `pgdata` volume survives `docker compose down` / `up` (no `-v`); only Reset or `down -v` restores the demo |

| NFR8.10 | Skeleton check pre-flight | Before chatting, the check reads `GET /api/llm`. It fails fast with a named precondition when no provider is configured, the provider/key is missing, or the checker is off. A provider HTTP error or outage during the chat fails with the provider's message, after the single retry. These are reported as environment failures, not as code regressions |
| NFR8.11 | `.env` precondition | `verify.sh` stops before Compose when `support-agent/.env` is missing, naming `.env.example` |
| NFR8.12 | Test database exists | `conftest.py` already creates `shop_test` when it is missing (kept); `verify.sh` fails with the connection error if Postgres is unreachable |
| NFR8.13 | Interrupted model download | A partial cache makes init fail at ingest. Re-running `docker compose up` retries the download; removing the `models` volume is the documented reset |

Graceful degradation: with an MCP server down the backend still serves `/health/live` and the chat API (the agent reports the tool error as today); only readiness turns 503. No change to how the agents handle tool errors.
