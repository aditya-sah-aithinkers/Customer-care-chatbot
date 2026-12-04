# Dependencies

Library versions are listed once in technology-stack.md; this file covers how things depend on each other and what is risky about it.

## External Runtime Dependencies

| Dependency | Needed by | Failure behaviour in code |
|---|---|---|
| PostgreSQL 16 with pgvector | every MCP server, HTTP routers, ingest, tests | Tools return `INTERNAL_ERROR` and audit separately; `/health/ready` returns 503; most tests cannot run |
| OpenAI-compatible LLM endpoint | Triage (model mode), PolicyAgent, Checker model review | `LLMError` -> automatic escalation ticket; triage falls back to `other`; model review counted as unusable (draft stands on code checks) |
| fastembed model download (Hugging Face, about 130 MB, first use) | knowledge server, ingest | Warm-up failure logged to stderr; search then fails as a tool error |
| Mock payment gateway (DB tables `gateway_settings`, `gateway_ledger`) | refunds | Modes simulate reject and timeouts; refunds stay `pending` until re-settled |
| `.env` file | backend config, LLM keys, DB URL | Missing key raises `LLMError` with a setup hint |

## Internal Dependencies (module level)

```mermaid
flowchart LR
  main["app/main.py"] --> api["app/api/*"]
  main --> deps["app/dependencies.py"]
  api --> deps
  api --> orch["agent/orchestrator.py"]
  api --> mm["app/services/mcp_manager.py"]
  deps --> llm["agent/llm.py"]
  deps --> mt["agent/mcp_tools.py"]
  deps --> mm
  deps --> ss["app/services/session_store.py"]
  orch --> tri["agent/triage.py"]
  orch --> pol["agent/policy_agent.py"]
  orch --> chk["agent/checker.py"]
  pol --> cm["agent/context_manager.py"]
  pol --> pr["agent/prompts.py"]
  tri --> util["agent/util.py"]
  chk --> util
  mt -.->|"MCP stdio"| srv["mcp_server/*_server.py"]
  srv --> common["mcp_server/common.py"]
  srv --> policy["mcp_server/policy.py"]
  srv --> rs["mcp_server/refund_service.py"]
  rs --> gw["mcp_server/mock_gateway.py"]
  srv --> ret["mcp_server/retriever.py"]
  ret --> emb["mcp_server/embedder.py"]
  common --> db["mcp_server/db.py"]
  ingest["rag/ingest.py"] --> chunker["mcp_server/chunker.py"]
  ingest --> emb
  ingest --> db
  api -.->|"subprocess on reset"| ingest
```

<!-- Text fallback: app/main.py wires app/api routers and app/dependencies. Routers use dependencies, the orchestrator and the MCP manager. Dependencies create the LLM, McpTools, McpManager and SessionStore singletons. The orchestrator uses triage, policy_agent and checker; policy_agent uses context_manager and prompts; triage and checker use util. McpTools talks to the mcp_server processes over stdio. Servers use common, policy, refund_service (which uses mock_gateway) and retriever (which uses embedder); common uses the db pool. rag/ingest imports chunker, embedder and db from mcp_server, and the admin router runs ingest as a subprocess on reset. -->

- No circular imports were found.
- `agent/` never imports `app/` (rule in .claude/rules/backend.md holds), except that `app/services/context_manager.py` re-exports `agent.context_manager`.
- MCP server modules use script-directory imports (`import policy`, `from db import pool`), so they only resolve when launched as `python mcp_server/<name>.py` from `backend/` or with `mcp_server/` on `sys.path` (rag scripts and conftest.py insert it).

## Cross-Package Dependencies

| From | To | Mechanism | Contract |
|---|---|---|---|
| frontend | backend | HTTP REST + SSE (`/api`, `/health`) via Vite proxy or nginx proxy, or `VITE_API_URL` | docs/api-contract.md, frontend/src/types/api.ts (drift: `KnowledgePassage` fields) |
| backend/app | backend/mcp_server | child processes from `servers.json`, MCP stdio | tool JSON results |
| backend/app | backend/db, backend/rag | subprocess (`/api/reset`) | exit code + stdout |
| backend/rag | backend/mcp_server | `sys.path` insert + import | Python functions |
| backend/tests | all backend packages | `pythonpath = ["."]` + `sys.path` inserts | pytest |

## Dependency Risks

- **Unpinned Python dependencies** (requirements.txt) and **no npm lockfile**: builds are not reproducible; `mcp` is bounded only by `<2`.
- **Undeclared direct dependency**: `httpx` (mcp_manager.py, tests).
- **Path-sensitive wiring**: `app/config.py` `BACKEND_ROOT` (`parents[2]`) breaks the `servers.json` lookup and the reset subprocess working directory (see code-quality-assessment.md).
- **Process coupling**: MCP servers are children of the API process; hosting on serverless platforms (for example Vercel functions) would not support persistent stdio children or long SSE streams.
- **Model download at runtime**: the knowledge server downloads the embedding model on first use unless the image pre-fetches it; the backend Dockerfile does not.
- **Free-tier LLM limits**: pacing and fallbacks exist, but rate limits still surface as hand-overs.
