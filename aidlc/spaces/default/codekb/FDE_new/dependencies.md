# Dependencies

Paths are relative to `support-agent/backend/`.

## External dependencies

- Locked with hashes: `requirements.txt` and `requirements-dev.txt` (from the `.in` files); `frontend/package-lock.json`.
- `requirements.in` lists pytest as a runtime dependency.
- Services: an OpenAI-compatible LLM endpoint, PostgreSQL. The payment gateway is a local mock.
- Versions are in `technology-stack.md`.

## Internal dependencies between folders

```mermaid
flowchart LR
  app --> agent
  app --> servers[servers.json]
  agent --> servers
  servers --> mcp_server
  rag --> mcp_server
  db --> rag
  tests --> app
  tests --> agent
  tests --> mcp_server
  tests --> rag
  tests --> db
```

Text fallback: `app` uses `agent`; both start `mcp_server` through `servers.json`; `rag` imports from `mcp_server`; `db` imports `rag`; tests import all of them.

## Flat imports

These resolve only because a folder is on `sys.path` (see `code-structure.md`).

| Module | Imported by |
|---|---|
| `database` | `mcp_server/common.py:21`, `mock_gateway.py:14`, `refund_service.py:22`, `retriever.py:18`, `rag/ingest.py:29`, `tests/conftest.py:83` |
| `common` | `knowledge_server.py:8`, `orders_server.py:6`, `payments_server.py:8`, `shipping_server.py:7`, `tickets_server.py:5`, `policy.py:10`, `refund_service.py:20` |
| `policy` | `orders_server.py:4`, `payments_server.py:6`, `refund_service.py:19`, `shipping_server.py:6`, `tickets_server.py:4`, `tests/mcp/test_policy.py:4` |
| `refund_service` | `orders_server.py:5`, `payments_server.py:7` |
| `mock_gateway` | `refund_service.py:18`, `tests/mcp/test_tools.py:9-14` |
| `retriever` | `knowledge_server.py:7`, `rag/eval_retrieval.py:27`, `tests/rag/test_rag.py:15` |
| `chunker` | `rag/ingest.py:26`, `tests/rag/test_rag.py:13` |
| `embedder` | `retriever.py:16`, `knowledge_server.py:75`, `rag/ingest.py:27`, `rag/eval_retrieval.py:28`, `tests/kb_helpers.py:7`, `tests/rag/test_embedder_cache.py:9` |
| server modules | `tests/mcp/test_tools.py:9-14`, `tests/rag/test_rag.py:14`, `tests/conftest.py:78` |
| `ingest` | `db/init_db.py:71`, `tests/conftest.py:71, 95`, `tests/app/test_init_db.py:152`, `tests/rag/test_ingest_sync.py:14`, `test_kb_end_to_end.py:13`, `test_rag.py:19` |
| `init_db`, `apply_migrations`, `seed`, `seed_data` | `tests/app/test_init_db.py:23`, `db/init_db.py:29-30`, `db/seed.py:30` |
| test helpers `scripted`, `session_helpers`, `context_helpers`, `kb_helpers`, `repo_paths`, `conftest` | test files, through pytest `pythonpath` |

`tests/conftest.py:60-64` also loads `db/seed.py` by file location.

## Subprocess dependencies

- `rag/ingest.py`: `scripts/task.sh:64, 85`, `tests/rag/test_ingest_sync.py:204`.
- `db/seed.py`, `db/apply_migrations.py`: `app/api/admin.py:100-101`, `scripts/task.sh:62-63`.
- `rag/eval_retrieval.py` is imported by nothing.

## Facts that matter for a restructure

- `retriever`, `chunker` and `embedder` are library code shared by the knowledge server and `rag/`.
- `database` is shared by the MCP servers and `rag/`.
- A check module name must not equal any backend module name (`tests/repo/test_lockfiles.py:52-57`).
