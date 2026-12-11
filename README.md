# FDE_new: Morrow customer support agent

A customer-support chatbot for a demo shop: a React chat UI talks to a FastAPI backend that runs
three agents (Triage -> Policy -> Checker). The agents use five MCP servers (orders, payments,
shipping, tickets, knowledge) backed by Postgres with pgvector for policy search.

Start here: [support-agent/docs/setup.md](support-agent/docs/setup.md). Folder-by-folder detail is in
[support-agent/docs/architecture.md](support-agent/docs/architecture.md).

## Folder map

| Folder | What lives there |
|---|---|
| `aidlc/` | AI-DLC records: requirements, designs, plans, reviews and the decision log for each piece of work. |
| `.github/workflows/` | CI: re-runs the local check after every push to `main`. |
| `.githooks/` | Tracked git hooks that run the local check before a commit or push. |
| `support-agent/` | The application. |
| `support-agent/backend/` | Python: FastAPI app, agents, MCP servers, RAG, database and application tests. |
| `support-agent/frontend/` | React + TypeScript + Vite + Tailwind UI. |
| `support-agent/frontend/src/api/` | The only place that calls the REST API. |
| `support-agent/frontend/src/hooks/` | React hooks, including the chat SSE stream. |
| `support-agent/frontend/src/components/` | UI components: chat, layout, inspector and operator folders. |
| `support-agent/frontend/src/pages/` | Page components (`SupportChatPage.tsx`). |
| `support-agent/frontend/src/theme/` | Colour tokens shared with Tailwind. |
| `support-agent/infra/` | Dockerfiles and nginx configs. |
| `support-agent/docs/` | Hand-off docs (listed below). |
| `support-agent/scripts/` | Task runner, local check, structure checks, end-to-end verify, and their tests (`support-agent/scripts/tests/`). |

Why the folders are laid out this way: [project structure research](support-agent/docs/research/project-structure-and-competitors.md).

## Docs

| Doc | Purpose |
|---|---|
| [setup.md](support-agent/docs/setup.md) | Clean-machine setup, Docker and local dev servers |
| [architecture.md](support-agent/docs/architecture.md) | Components, request flow, boundaries |
| [troubleshooting.md](support-agent/docs/troubleshooting.md) | Common start-up failures and fixes |
| [operations.md](support-agent/docs/operations.md) | Reset, kb-sync, operator mode, logs |
| [api-contract.md](support-agent/docs/api-contract.md) | Every route, its access level and payloads |
| [cloud-deployment-plan.md](support-agent/docs/cloud-deployment-plan.md) | Written plan for a cloud deploy (not deployed) |
| [production-readiness.md](support-agent/docs/production-readiness.md) | What is production-ready and known limits |
| [vision.md](support-agent/docs/vision.md) | Who it is for, the problem, success measures |
| [how-we-build.md](support-agent/docs/how-we-build.md) | AI-DLC, approvals, reviews, the local check |
| [mentor-issues-checklist.md](support-agent/docs/mentor-issues-checklist.md) | The 26 mentor issues with change and proof |
