# FDE_new: Morrow customer support agent

A customer-support chatbot for a demo shop: a React chat UI talks to a FastAPI backend that runs
three agents (Triage -> Policy -> Checker). The agents use five MCP servers (orders, payments,
shipping, tickets, knowledge) backed by Postgres with pgvector for policy search.

Start here: [docs/setup.md](docs/setup.md). Folder-by-folder detail is in
[docs/architecture.md](docs/architecture.md).

## Setup

You need Docker Desktop and a model key (Gemini or Groq, free tiers work). Run these from the
repository root, in Git Bash on Windows or in any Linux or macOS shell.

```bash
cp .env.example .env            # then set LLM_PROVIDER and its key
docker compose up -d --build    # database, backend and UI; open http://localhost:3000
bash scripts/verify.sh          # end-to-end check, ending with one real chat question
```

For local development (Python 3.11+ and Node.js 20+):

```bash
bash scripts/task.sh setup      # .venv, Python and npm installs, git hooks
bash scripts/task.sh check      # the full local check, the same one CI runs
```

## Folder map

| Folder | What lives there |
|---|---|
| `frontend/` | React + TypeScript + Vite + Tailwind UI. |
| `frontend/src/api/` | The only place that calls the REST API. |
| `frontend/src/hooks/` | React hooks, including the chat SSE stream. |
| `frontend/src/components/` | UI components: chat, layout, inspector and operator folders. |
| `frontend/src/pages/` | Page components (`SupportChatPage.tsx`). |
| `frontend/src/theme/` | Colour tokens shared with Tailwind. |
| `backend/` | Python: FastAPI app, agents, MCP servers, RAG, database and application tests. |
| `infra/` | Dockerfiles and nginx configs. |
| `docs/` | Hand-off docs (listed below). |
| `scripts/` | Task runner, local check, structure checks, end-to-end verify, and their tests (`scripts/tests/`). |
| `.github/workflows/` | CI: re-runs the local check after every push to `main`. |
| `.githooks/` | Tracked git hooks that run the local check before a commit or push. |
| `aidlc/` | AI-DLC records: requirements, designs, plans, reviews and the decision log for each piece of work. |

Why the folders are laid out this way: [project structure research](docs/research/project-structure-and-competitors.md).

## Docs

| Doc | Purpose |
|---|---|
| [setup.md](docs/setup.md) | Clean-machine setup, Docker and local dev servers |
| [architecture.md](docs/architecture.md) | Components, request flow, boundaries |
| [troubleshooting.md](docs/troubleshooting.md) | Common start-up failures and fixes |
| [operations.md](docs/operations.md) | Reset, kb-sync, operator mode, logs |
| [api-contract.md](docs/api-contract.md) | Every route, its access level and payloads |
| [cloud-deployment-plan.md](docs/cloud-deployment-plan.md) | Written plan for a cloud deploy (not deployed) |
| [production-readiness.md](docs/production-readiness.md) | What is production-ready and known limits |
| [vision.md](docs/vision.md) | Who it is for, the problem, success measures |
| [how-we-build.md](docs/how-we-build.md) | AI-DLC, approvals, reviews, the local check |
| [mentor-issues-checklist.md](docs/mentor-issues-checklist.md) | The 26 mentor issues with change and proof |
