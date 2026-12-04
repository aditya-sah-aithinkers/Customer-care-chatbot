# Reverse Engineering Timestamp

## Run Record

- Date: 2026-12-04
- Commit: unknown
- Repository: FDE_new (unrecorded project-root repo; the workspace is not a git repository)
- Breadth: full rescan (no prior store), depth Standard
- Method: static reading only; no tests, builds or programs were run
- Analyzed deeply: support-agent/backend/ (app, agent, mcp_server, rag scripts, db schema and migrations, test fixtures and the RAG, API, context, policy and DB-viewer tests), support-agent/frontend/, support-agent/infra/, support-agent/docker-compose.yml, support-agent/.github/, support-agent/docs/ and top-level docs and rules, root skills-lock.json
- Left out unopened: support-agent/.venv/, `.pytest_cache/` folders, `__pycache__/` folders, support-agent/.env (secrets), support-agent/shop.db (gitignored binary), vendored third-party skills in .agents/ and support-agent/.agents/, and AI-DLC's own install (.claude/, aidlc/, the AI-DLC block of the root .gitignore)

## Scope of Analysis

```yaml
scope_version: 1
kind: full
intent: mentor-fixes
fingerprint: unknown
analyzed:
  paths:
    - ./
  components:
    - Backend HTTP API
    - Agent Runtime
    - MCP Tool Servers
    - RAG Pipeline
    - Database Schema and Seed
    - Backend Test Suite
    - React Chat Frontend
    - Container and Proxy Infrastructure
    - CI Pipeline
    - Project Documentation and Agent Rules
shallow:
  paths:
    - support-agent/backend/db/seed.py
    - support-agent/backend/tests/test_agent.py
    - support-agent/backend/tests/test_multi_agent.py
    - support-agent/backend/tests/test_fast_paths.py
    - support-agent/backend/tests/test_tools.py
    - support-agent/backend/tests/test_concurrency.py
    - support-agent/backend/knowledge/
    - support-agent/backend/rag/eval_questions.json
```
