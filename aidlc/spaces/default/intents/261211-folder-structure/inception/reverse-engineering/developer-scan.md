## Developer Code Scan Results

Intent: folder-structure (scope refactor). Date 2026-12-11. Head commit 2aa99534f27f8cfa93986e76718cd9d88ae37b1d. The working tree was scanned, which has many staged, uncommitted moves and edits on top of that commit.

### Scan Coverage

- **Analyzed deeply**:
  - support-agent/backend/agent/
  - support-agent/backend/app/
  - support-agent/backend/mcp_server/
  - support-agent/backend/rag/
  - support-agent/backend/db/
  - support-agent/backend/knowledge/
  - support-agent/backend/servers.json, pyproject.toml, requirements*.in and *.txt
  - support-agent/backend/tests/conftest.py, helper modules, tests/repo/ path setup, and every path or import line in the other tests
  - support-agent/frontend/src/ (non-test sources, a11y.test.tsx, import lines of other tests) and root config files
  - support-agent/scripts/, support-agent/infra/, support-agent/docker-compose*.yml
  - .github/, .githooks/, .gitattributes, .claudeignore
  - support-agent/AGENTS.md, CLAUDE.md, .claude/rules/ (project agent rules)
- **Skimmed only**:
  - support-agent/backend/tests/ (test bodies beyond imports and path assertions)
  - support-agent/frontend/src/ test files (bodies)
  - support-agent/docs/ (searched for path references and links, not read in full)
  - root README.md and .gitignore
- **Left out**:
  - support-agent/.venv/
  - support-agent/.agents/
  - support-agent/.env (secrets, not opened)
  - support-agent/frontend/node_modules/, dist/, coverage/, tsbuildinfo files
  - support-agent/backend caches, __pycache__/, .coverage, coverage.xml
  - .claude/, aidlc/, .agents/ at the workspace root

### Packages Found

- support-agent/backend/agent - library and CLI - Python - triage, policy agent, checker, LLM and MCP clients
- support-agent/backend/app - service - Python - FastAPI HTTP and SSE API
- support-agent/backend/mcp_server - five stdio MCP servers plus shared modules - Python
- support-agent/backend/rag - ingest and retrieval evaluation CLIs - Python
- support-agent/backend/db - schema, migrations, seed, init - Python and SQL
- support-agent/frontend - web UI - TypeScript, React
- support-agent/scripts - check, task and verify runners plus check modules - Bash and Python
- support-agent/infra - Dockerfiles and nginx configs

### Build System

- **Type**: pip with hash-locked requirements (backend), npm with package-lock.json (frontend), Docker Compose
- **Config Files**: backend/requirements.in, requirements.txt, requirements-dev.in, requirements-dev.txt, pyproject.toml; frontend/package.json, vite.config.ts, vitest.config.ts, tsconfig*.json, eslint and Prettier configs; docker-compose.yml, docker-compose.operator.yml
- **Build Dependencies**: backend image copies all of backend/; frontend image copies frontend/ and infra/nginx.conf; app serves frontend/dist when it exists

### APIs Discovered

- REST and SSE - support-agent/backend/app/api/ - 22 routes
- MCP over stdio - support-agent/backend/mcp_server/ - 17 tools in 5 servers
- Python import surface across folders - flat module names resolved through sys.path (see code-structure.md and dependencies.md)

### Frameworks & Libraries

- FastAPI 0.165.2 - HTTP API
- mcp 1.30.0 - MCP servers and client
- psycopg 3.3.9 - Postgres access
- fastembed 0.9.1 - local embeddings
- openai 3.65.0 - OpenAI-compatible LLM client
- React 18.3, Vite 6, Tailwind 3.4 - web UI

### Test Coverage

- **Test Directories**: backend/tests/{agent,app,mcp,rag,repo}/ (7, 12, 4, 4, 15 test files); frontend tests beside sources (9 files)
- **Test Frameworks**: pytest 9.2.0 with pytest-cov; Vitest 5 with React Testing Library and vitest-axe
- **Coverage Config**: present (scripts/check.sh, scripts/checks/gates.conf, frontend/vitest.config.ts)

### Code Quality Indicators

- **Linting**: Ruff (backend/pyproject.toml), ESLint flat config and Prettier (frontend/)
- **CI/CD**: .github/workflows/ci.yml; .githooks/pre-commit and pre-push run scripts/check.sh
- **Documentation**: README.md, support-agent/docs/, module docstrings are good

### Technical Debt Signals

- sys.path edits and `# noqa: E402` in backend scripts and tests (code-structure.md)
- RAG library code sits in mcp_server/ and is imported by rag/ (dependencies.md)
- .env loading repeated in agent/llm.py, mcp_server/database.py, db/seed.py, db/apply_migrations.py, app/config.py
- MCP launch logic repeated in app/services/mcp_manager.py and agent/mcp_tools.py
- No .dockerignore
- agent/llm.py:147 error message names AGENT_SETUP.md, which does not exist (changing it changes a visible message)

## Handoff Summary

- **Intent-relevant finding**: Folder layout is part of runtime behaviour. The MCP servers run as scripts (support-agent/backend/servers.json:3-7), so their folder is on sys.path and they import each other by flat name (mcp_server/common.py:21, retriever.py:16-18). rag/, db/ and tests reproduce this with sys.path inserts (rag/ingest.py:23-29, db/init_db.py:24-30 and 68-71, tests/conftest.py:25-29). Docker also sets PYTHONPATH=/app (infra/backend.Dockerfile:12) but a local run does not, so dotted imports can work in Docker and fail locally.
- **Risks / follow-up**:
  - Many tools, tests and docs name paths literally; the list is in code-structure.md "Path references a move would break".
  - support-agent/.claude/rules/*.md globs would stop applying silently after a move; no check covers them.
  - docs/mentor-issues-checklist.md names test proofs by path and tests/repo/test_docs.py enforces them.
  - Test files have no __init__.py, so test file basenames must stay unique.
  - Folder-based limits and skips exist (scripts/checks/file_size.py:23, architecture.py:20 and 23, lockfiles.py:16 and the module-name clash test tests/repo/test_lockfiles.py:52-57).
  - Team rules apply: ask before changing MCP tool inputs or outputs or the Triage, Policy, Checker flow.
