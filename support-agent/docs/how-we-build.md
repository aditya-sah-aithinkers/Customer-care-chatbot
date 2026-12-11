# How we build

Closes mentor issues 9, 11, 12, 15 and 26: how work is planned, reviewed and checked, and where
its records and code end up.

## AI-DLC

All work follows AI-DLC (AI-Driven Development Life Cycle) in Claude Code. A piece of work is an
**intent**; its records live in `aidlc/spaces/default/intents/<date>-<name>/`. For example
this round of mentor fixes is `aidlc/spaces/default/intents/261204-mentor-fixes/`.

| Phase | Records | Example |
|---|---|---|
| Inception | requirements, units of work | `aidlc/spaces/default/intents/261204-mentor-fixes/inception/requirements-analysis/requirements.md` |
| Construction, per unit | functional design, NFRs, code-generation plan, code summary | `aidlc/spaces/default/intents/261204-mentor-fixes/construction/u1-walking-skeleton/` |
| Decision log | every approval and choice, with time | `aidlc/spaces/default/intents/261204-mentor-fixes/audit/` and `aidlc/spaces/default/intents/261204-mentor-fixes/aidlc-state.md` |

Team practices are in `aidlc/spaces/default/memory/team.md` and `project.md`: TDD, 80% line
coverage on changed code, trunk-based work on `main`, ask before changing the agent flow or an
MCP tool's inputs or outputs.

## Approvals and reviews

1. Requirements and the plan for each unit are written first and approved by the person before
   any code is written.
2. Each stage's output is reviewed by a separate reviewer agent; findings are fixed or recorded.
3. Code is written test-first: a failing test, the smallest change that passes, then refactor.
4. The first unit was a walking skeleton (`docker compose up` plus a scripted chat question with
   a grounded answer), approved before the other units started.
5. A unit is marked done only when verified; the issue -> change -> test map is
   [mentor-issues-checklist.md](mentor-issues-checklist.md).

## Where code goes

| Change | Folder |
|---|---|
| API routes, services | `backend/app/api/`, `backend/app/services/` |
| Agents | `backend/agent/` |
| MCP tools | `backend/mcp_server/` |
| Retrieval (chunking, embedding, search, ingest) | `backend/rag/` |
| Policies for the knowledge base | `backend/knowledge/` |
| Database changes | a new numbered file in `backend/db/migrations/` |
| UI | `frontend/src/components/`, `frontend/src/pages/`; API calls only in `frontend/src/api/` and `frontend/src/hooks/` |
| Docs | `docs/` (payload changes update `api-contract.md` first) |
| Checks and tasks | `scripts/`, their tests in `scripts/tests/` |

## The local check

`bash scripts/task.sh check` runs `scripts/check.sh --full`: lock files, structure checks
(architecture, file size, assistant context, docs paths), Ruff, ESLint, Prettier, typecheck,
backend and frontend tests with coverage, and changed-line coverage of at least 80%. The tracked
git hooks in `.githooks/` run it before a commit on `main` and before every push; a failing step
stops the commit. CI (`.github/workflows/ci.yml`) re-runs it after each push to `main`.

## Assistant context

`CLAUDE.md` stays under 150 lines (`scripts/checks/claude_context.py`) and the root
`.claudeignore` keeps generated folders out of the assistant's context, which saves tokens.
