# Dependencies

Paths are relative to `support-agent/` unless noted.

## External dependencies

- Locked with hashes: `backend/requirements.txt` and `requirements-dev.txt` (from the `.in` files); `frontend/package-lock.json`. Versions are in `technology-stack.md`.
- `requirements.in` lists pytest as a runtime dependency.
- Services: an OpenAI-compatible LLM endpoint, PostgreSQL. The payment gateway is a local mock.

## Internal dependencies between backend packages

```mermaid
flowchart LR
  app --> agent
  app --> servers[servers.json]
  agent --> servers
  servers --> mcp_server
  mcp_server --> rag
  rag --> mcp_server
  db --> rag
```

Text fallback: `app` imports `agent`; both start `mcp_server` through `servers.json`; the knowledge server imports `rag.retriever` and `rag.embedder`; `rag` imports `mcp_server.database`; `db.init_db` imports `rag.ingest`.

## Folder-level dependencies

- `scripts/check.sh` runs Ruff and coverage over `backend/` and `../scripts`, and npm scripts in `frontend/`.
- `backend/pyproject.toml` runs the tests in `../scripts/tests` as part of the backend suite.
- `infra/` Dockerfiles copy `backend/` and `frontend/` from a build context at the app folder.

## Local Docker resources

The Compose project name comes from the folder name (`support-agent`), with no `name:` key or `COMPOSE_PROJECT_NAME`.

| Resource | Name now |
|---|---|
| Volumes (`docker-compose.yml:73-75`) | `support-agent_pgdata`, `support-agent_models` |
| Images | `support-agent-{init,backend,frontend}` |

Running Compose from the repository root without a fixed name would create new empty `fde_new_*` volumes. This includes the `db` start in `scripts/check.sh:43`, run by the pre-commit hook on `main`.
