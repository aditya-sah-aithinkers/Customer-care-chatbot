# Technology Stack

Versions are what the manifests declare. Backend Python dependencies are unpinned, so the installed versions depend on the day of installation; no lockfile exists for either backend or frontend.

## Languages

| Language | Version | Where |
|---|---|---|
| Python | >= 3.11 (pyproject.toml), 3.11 in Dockerfile and CI | support-agent/backend/ |
| TypeScript | ^5.7.2, `strict: true`, target ES2020 | support-agent/frontend/src/ |
| SQL (PostgreSQL dialect) | PostgreSQL 16 | support-agent/backend/db/ and inline SQL |
| Markdown | - | knowledge base documents and docs |

## Backend

| Library | Declared version | Purpose |
|---|---|---|
| fastapi | unpinned | HTTP API, SSE via StreamingResponse |
| uvicorn | unpinned | ASGI server |
| mcp[cli] | < 2 | MCP client (stdio) and FastMCP servers |
| psycopg[binary,pool] | unpinned (v3 API) | PostgreSQL driver and pool |
| openai | unpinned | OpenAI-compatible LLM client |
| fastembed | unpinned | Local embeddings, default model BAAI/bge-small-en-v1.5 (384 dims, about 130 MB download) |
| python-dotenv | unpinned | `.env` loading |
| faker | unpinned | Deterministic seed data |
| pytest | unpinned | Tests |
| httpx | not declared (transitive) | Ollama warm-up, tests |
| pydantic | transitive via fastapi | Request schemas |

## LLM Providers (agent/llm.py presets)

| Provider | Default model | Notes |
|---|---|---|
| gemini (default when `LLM_PROVIDER` unset) | gemini-3.8-flash + 3 fallbacks | OpenAI-compatible endpoint, 4 s pacing |
| groq | llama-3.3-70b-versatile | 2 s pacing |
| ollama (`.env.example` default) | qwen3:8b | local, 600 s timeout, reasoning off |
| custom | from `LLM_MODEL` | any OpenAI-compatible base URL |

## Data

| Technology | Version | Purpose |
|---|---|---|
| PostgreSQL + pgvector | image `pgvector/pgvector:pg16` | Shop data, audit log, gateway state, chat turns, `kb_chunks` with `vector(384)` HNSW index and generated `tsvector` GIN index |

## Frontend

| Library | Declared version | Purpose |
|---|---|---|
| react, react-dom | ^18.3.1 | UI |
| lucide-react | ^0.468.0 | Icons |
| vite | ^6.0.5 | Dev server (port 5173, proxies /api and /health), bundler |
| @vitejs/plugin-react | ^4.3.4 | React transform |
| tailwindcss | ^3.4.17 | Styling; brand colour #2f5a46 |
| postcss, autoprefixer | ^8.4.49, ^10.4.20 | CSS pipeline |
| @types/react, @types/react-dom | ^18.3.x | Types |

No frontend router, state library, test runner or linter is installed. The "DM Sans" font is named in index.css but not loaded.

## Tooling and Infrastructure

| Tool | Version | Purpose |
|---|---|---|
| Docker Compose | - | db, backend, frontend services |
| python:3.11-slim | - | backend image |
| node:22-alpine | - | frontend build stage |
| nginx | 1.27-alpine | static hosting + reverse proxy |
| GitHub Actions | checkout@v4, setup-python@v5, setup-node@v4 | CI (tests, typecheck, build) |

## Vendored Agent Skills (tooling, not application code)

- Workspace root `skills-lock.json`: nine `vercel-labs/agent-skills` skills (including deploy-to-vercel and vercel-cli-with-tokens) in `.agents/skills/`.
- `support-agent/skills-lock.json`: `design-taste-frontend` from `Leonxlnx/taste-skill` in `support-agent/.agents/skills/` (AGENTS.md notes a critical security-scan finding; scripts must not be run without review).

These are listed for completeness; they were not opened.
