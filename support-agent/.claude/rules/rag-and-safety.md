---
paths:
  - "backend/rag/**"
  - "backend/mcp_server/knowledge_server.py"
  - "backend/mcp_server/retriever.py"
  - "backend/agent/checker.py"
---

# RAG & Safety Rules

- `knowledge_server.py` must query PostgreSQL `kb_chunks` only, never `knowledge/*.md` directly at query time.
- Customer identity (`customer_email`) is resolved server-side from the session and injected via `McpTools.prepare_args`—never trust email from the browser in chat requests.
- Keep `tests/rag/test_rag.py::test_retrieval_works_after_source_files_removed` passing so vector-DB independence remains verified.
