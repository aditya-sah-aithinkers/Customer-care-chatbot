# Security Requirements: u1-walking-skeleton

Sources: `requirements.md` NFR9 and Constraints; construction phase rules (no hardcoded secrets); `functional-design/rules.md` BR2.1, BR4.5. Operator-endpoint security (NFR5) belongs to u5-operator-security and is not in scope here.

| ID | Requirement | Verification |
|---|---|---|
| NFR9.1 | No secret appears in logs, health output or skeleton-check output: start-up errors are logged with server name and exception type/message only; `/health/ready` exposes server names and states, never environment values or connection strings | Test: a server start error containing a fake key value in the environment is logged without that value; health body contains no `DATABASE_URL` |
| NFR9.2 | Credentials come only from the environment (`.env`, never committed; `.env.example` holds placeholders) | `.gitignore` already excludes `.env`; review of the Compose file shows no literal API keys |
| NFR9.3 | The test suite never touches the demo database: tests use `shop_test` and refuse any database name not ending in `_test` (existing guard in `conftest.py`, kept) | `verify.sh` passes `DATABASE_URL_TEST=...@db:5432/shop_test` |
| NFR9.4 | The init step only drops and recreates tables when the database is not fully initialised (BR3.1); it never runs on a fully initialised database | Test: init on a fully initialised test database changes no rows |

Threat notes:
- `/health/ready` remains unauthenticated (orchestrators need it); it reveals only server names and up/down, which is acceptable.
- Postgres port 5432 is still published to the host for local development; closing it is a deployment-plan concern (u7), recorded as a known limit.
