# Code Structure

## Layout

Workspace root: `.github/`, `.githooks/`, `.gitattributes`, `.gitignore`, `.claudeignore`, `README.md`, `support-agent/`.

```
support-agent/
  AGENTS.md  CLAUDE.md  .claude/rules/  skills-lock.json  .env.example
  docker-compose.yml  docker-compose.operator.yml
  backend/
    agent/ (12 .py)   app/ (api/, services/)   mcp_server/ (13 .py)
    rag/   db/ (migrations/)   knowledge/ (7 .md)
    tests/ (agent, app, mcp, rag, repo, shared helpers)
    servers.json  pyproject.toml  requirements*.in  requirements*.txt
  frontend/src/ (api, components/{chat,inspector,layout,modals}, hooks, pages, test, theme, types)
  scripts/ (check.sh, task.sh, verify.sh, lib.sh, skeleton_check.py, checks/)
  infra/ (2 Dockerfiles, nginx.conf, nginx.local.conf)
  docs/ (guides, ai-dlc/work-plan.md, design/, research/)
```

- No `__init__.py` in `mcp_server/`, `rag/`, `db/`, `app/services/`, or `tests/`. Test file basenames must stay unique.
- `app/` and `agent/` use dotted imports (`app.*`, `agent.*`). No code uses `mcp_server.x`, `rag.x` or `db.x`.

## sys.path manipulations

| Place (in `backend/`) | Adds | Imports that depend on it |
|---|---|---|
| `agent/chat.py:24-25` | `backend/` | `agent.*` (`:27-29`) |
| `agent/check_llm.py:16-17` | `backend/` | `agent.llm` (`:19`) |
| `db/init_db.py:24-27` | `db/` | `apply_migrations`, `seed` (`:29-30`) |
| `db/init_db.py:68-70` | `rag/` | `ingest` (`:71`) |
| `db/seed.py:26-28` | `db/` | `seed_data` (`:30`) |
| `rag/ingest.py:23-24` | `mcp_server/` | `chunker`, `embedder`, `database` (`:26-29`) |
| `rag/eval_retrieval.py:24-25` | `mcp_server/` | `retriever`, `embedder` (`:27-28`) |
| `tests/conftest.py:15-16, 25-29` | `mcp_server/`, `rag/` | flat imports in tests |
| `tests/agent/test_agent.py:18-19`, `test_agent_mcp.py:13-14`, `test_fast_paths.py:12-13`, `test_multi_agent.py:12-13`, `test_orchestrator.py:14-15` | `backend/` | `agent.*` |
| `tests/app/test_init_db.py:18-21`, `test_ui_database.py:12-13` | `db/` or `backend/` | `import init_db` (`test_init_db.py:23`) |
| `tests/rag/test_rag.py:17-18` | `rag/` | `import ingest` (`:19`) |
| `tests/repo/test_check_architecture.py:8-13`, `test_check_claude_context.py:8-13`, `test_check_docs_paths.py:8-13`, `test_check_file_size.py:8-13`, `test_lockfiles.py:8-14` | `scripts/checks/` | check modules |
| `tests/repo/test_skeleton_check.py:12-19` | `scripts/` | `skeleton_check` (`:21-22`) |

Related path settings:

- `backend/pyproject.toml:13-14`: pytest `pythonpath = [".", "tests"]`, `testpaths = ["tests"]`.
- `backend/pyproject.toml:28`: Ruff `known-first-party` lists `app, agent, mcp_server, rag, db, database`. Moving flat modules can change import-sort results.
- `infra/backend.Dockerfile:12`: `ENV PYTHONPATH=/app`.
- `scripts/checks/*.py` use `from check_common import`, found through the script's own folder.

## Folder-depth anchors

These compute a root from `__file__`, so changing a file's depth changes behaviour:

- `app/config.py:14-15` (backend and repo root), `:34` `frontend/dist`, `:40` `.env`
- `agent/llm.py:32-33`, `agent/mcp_tools.py:25, 81` (`servers.json`)
- `mcp_server/database.py:8-9`
- `db/apply_migrations.py:15-16, 25`; `db/seed.py:39-40, 252` (`schema.sql`); `db/init_db.py:41`
- `rag/ingest.py:31` (`knowledge/`), `rag/eval_retrieval.py:45` (`eval_questions.json`)
- `scripts/checks/check_common.py:29`, `scripts/lib.sh:7-8, 23` (`.venv`), `scripts/verify.sh:16-17`

## Path references a move would break

### Runtime, containers, CI and hooks

- `backend/servers.json:3-7`: five `mcp_server/*_server.py` paths.
- `infra/backend.Dockerfile`: `:5` `backend/requirements.txt`, `:10` `COPY backend/ ./`, `:16-17` `/health/ready`, `:19` `app.main:app`.
- `infra/frontend.Dockerfile`: `:4` package files, `:8` `frontend/`, `:14` `infra/nginx.conf`, `:15` `dist`.
- `docker-compose.yml:21-24` (init: context `.`, `db/init_db.py`), `:25-26` `.env`, `:37-40`, `:63-66` Dockerfile paths.
- `docker-compose.operator.yml:15`: `./infra/nginx.local.conf`.
- `.github/workflows/ci.yml:18` (`support-agent`), `:35, 38, 50, 54, 58, 62, 69, 70`.
- `.githooks/pre-commit:14`, `pre-push:5`: `support-agent/scripts/check.sh`. `.gitattributes:3-4`.

### Scripts and check lists

- `scripts/check.sh:18` coverage targets `app agent mcp_server rag db ../scripts`; `:23-30`, `:34-35`, `:49`, `:68`.
- `scripts/task.sh:16, 23, 33, 42-52, 62-64, 85` (`db/seed.py`, `db/apply_migrations.py`, `rag/ingest.py`).
- `scripts/lib.sh:41` `checks/gates.conf`; `scripts/verify.sh:35, 80-88, 102`; `scripts/skeleton_check.py:24`.
- `scripts/checks/size-exclusions.txt:6-25` (literal paths); `docs-report-only.txt` (empty).
- `file_size.py:19, 23`: `frontend/src/components/` and `pages/` have a 200-line limit, 350 elsewhere.
- `architecture.py:20` skips any `tests` folder; `:23` allows `fetch` only in `frontend/src/{api,hooks,test}/`; `:32, 69`.
- `lockfiles.py:15-16, 79, 90`: lock files and `SOURCE_DIRS = app, agent, mcp_server, rag, db`.
- `claude_context.py:36, 44`: `.claudeignore` at repo root.
- `docs_paths.py:22-23, 95`: checks Markdown links and backticked paths, resolved from the document folder, `support-agent/` and the repo root; fenced code is ignored.

### Tests that assert paths

- `tests/app/test_config_paths.py:16-29, 32-35, 71-75`: backend root, `servers.json`, exactly 5 entries whose first arg is a file (a switch to `-m` would fail), `frontend/dist`.
- `tests/app/test_reset.py:59-66, 87-88`: `db/seed.py`, `db/apply_migrations.py`.
- `tests/app/test_init_db.py:19, 75-85, 155, 163, 176-177`.
- `tests/rag/test_ingest_sync.py:201-205` runs `rag/ingest.py` from `backend/`; `test_rag.py:49, 64, 69, 94, 134, 203`.
- `tests/mcp/test_mcp_startup.py:42-52, 72`; `tests/context_helpers.py:152-157`; `tests/app/test_operator_config.py:117-123`; `tests/conftest.py:60-67, 97`.
- `tests/repo/` resolves two ways:

| Root | Tests |
|---|---|
| `parents[3]` = `support-agent/` | check_architecture, check_claude_context, check_docs_paths, check_file_size, lockfiles, nginx_config (`infra/`), skeleton_check, task_runner, diff_coverage (`:136` `pyproject.toml`), frontend_typecheck (writes a file in `frontend/src`) |
| `repo_paths.ancestor(..., 4)` = repo root | ci_workflow, git_hooks, line_endings (list of LF files) |
| `ancestor(..., 3)` | docs |

Most skip when the tree is absent, so a wrong root can pass as a skip.

### Documents and agent rules

- `.claude/rules/backend.md:3`, `frontend.md:3`, `rag-and-safety.md:3-6, 13` (path globs; a move silently switches them off).
- `docs/mentor-issues-checklist.md:15-39` names `backend/tests/...::test_name`; `tests/repo/test_docs.py:37, 63-86` requires them to exist.
- `docs/ai-dlc/work-plan.md` is linked from `AGENTS.md:10` (a link checked by `docs_paths`), `:25`, `:29`; `CLAUDE.md` imports `AGENTS.md`; the team memory rules name it. No script or test names it.
- Other path mentions: `docs/architecture.md:21-54`, `api-contract.md`, `cloud-deployment-plan.md`, `setup.md`, `operations.md`, `troubleshooting.md`, `how-we-build.md`, `production-readiness.md`, `vision.md`, `design/design-system.md:10`, `work-plan.md:6`, root `README.md:7-44`.
- `docs/research/project-structure-and-competitors.md:15-19` records a decision to keep backend and frontend side by side.
- Strings in code: `mcp_server/knowledge_server.py:30, 49` (`python rag/ingest.py`); `app/api/admin.py:100-101` (reset runs `db/seed.py`, `db/apply_migrations.py` with `cwd=BACKEND_ROOT`).

## Frontend imports

- `components/modals/{DatabaseModal,ResetModal}.tsx` are imported only by `pages/SupportChatPage.tsx:5-6`; each imports `../../api/client`. They have no tests of their own.
- `layout/InspectorDrawer.tsx` imports `../inspector/*`; `TopBar.tsx` imports `./OperatorSignIn`.
- `src/a11y.test.tsx:5-7` imports `./pages/SupportChatPage`, `./test/axe`, `./test/fakeApi`; nothing imports it. It is named in `docs/mentor-issues-checklist.md:32`, `production-readiness.md:18`, `vision.md:37`.
- Other cross-folder test imports: `hooks/useChatStream.test.ts:6-7`, `test/setup.test.tsx:5-6`, `pages/SupportChatPage.test.tsx:5`.
- Config paths: `index.html:14`, `vitest.config.ts:11-19`, `tailwind.config.ts:3`, `theme/colors.test.ts:3`, `tsconfig.app.json` (`src`), `tsconfig.node.json:14`.

## Code patterns

- Thin routers in `app/api/`, logic in `app/services/`. Two routers import from others: `admin_demos.py:8` and `scenarios.py:7`.
- MCP tools wrap a `work(cur)` function in `common.run_tool` (transaction and audit).
- Frontend API and SSE calls are in `src/api/client.ts` and `src/hooks/`.

## Container build context

No `.dockerignore` exists. The build context is `support-agent/`, so `.venv`, `.env`, `.agents` and `node_modules` are sent to the Docker daemon. `COPY backend/ ./` also copies caches and coverage files. `COPY frontend/ ./` can lay host `node_modules` and `dist` over the clean install (a risk; no build was run).
