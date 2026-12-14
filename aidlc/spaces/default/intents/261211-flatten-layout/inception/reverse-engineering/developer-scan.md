## Developer Code Scan Results

Scan: full rescan, depth Minimal, repo `FDE_new`, HEAD `4b1a1ee7affebb6007ad2be318d35c071bbe631b`, 2026-12-11. Read only: no tests or builds run. Paths below are repo-relative. `SA/` means `support-agent/`.

### Scan Coverage
- **Analyzed deeply**:
  - Root: `.gitignore`, `.claudeignore`, `.gitattributes`, `.githooks/`, `.github/workflows/ci.yml`, `README.md`
  - `SA/docker-compose.yml`, `SA/docker-compose.operator.yml`, `SA/infra/`, `SA/.dockerignore`, `SA/.env.example` (`SA/.env`: key names only)
  - `SA/scripts/*.sh`, `SA/scripts/checks/`
  - `SA/AGENTS.md`, `SA/CLAUDE.md`, `SA/.claude/rules/`, `SA/skills-lock.json`
  - `SA/backend/pyproject.toml`, `SA/backend/servers.json`, `SA/backend/app/config.py`, `SA/backend/tests/repo_paths.py`
  - Every line in `SA/` and the root that matches `support-agent` or computes a path from a file location (found by search, then read)
- **Skimmed only**:
  - `SA/backend/{agent,app,db,mcp_server,rag,knowledge,tests}/`
  - `SA/frontend/`
  - `SA/docs/`
  - `SA/scripts/skeleton_check.py`; `SA/scripts/tests/` (path, skip and layout lines only)
  - Root `.claude/` (collisions only; AI-DLC install not documented)
- **Left out**:
  - `SA/.venv/` (only `pyvenv.cfg`, one line of `activate`, `.pth` names)
  - `SA/frontend/node_modules/`, `SA/frontend/dist/`, `SA/frontend/coverage/`
  - `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`
  - `SA/.agents/` (folder names only)
  - `aidlc/` (except the previous codekb timestamp and memory references)

### Packages Found
- `support-agent-backend` 0.2.0: application (API, agents, 5 MCP servers, RAG, database) - Python - `SA/backend/`
- `morrow-support-frontend` 0.2.0: web UI - TypeScript/React - `SA/frontend/`
- Container and proxy config - Docker, Compose, nginx - `SA/infra/`, `SA/docker-compose*.yml`
- Developer tooling and its tests - Bash, Python - `SA/scripts/`

### Build System
- **Type**: pip with hashed locks (uv-compiled); npm with `package-lock.json`; Docker Compose. Task runner `scripts/task.sh`, gate `scripts/check.sh`.
- **Config Files**: `SA/backend/{pyproject.toml,requirements.in,requirements.txt,requirements-dev.in,requirements-dev.txt}`, `SA/frontend/{package.json,package-lock.json,vite.config.ts,vitest.config.ts,tsconfig*.json,eslint.config.js,.prettierrc.json,tailwind.config.ts,postcss.config.js}`, `SA/docker-compose.yml`, `SA/infra/*`
- **Build Dependencies**: frontend image -> `frontend/`, `infra/nginx.conf`; backend and init images -> `backend/`. Frontend calls backend over REST/SSE only. No Python code is at the repo root and there is no root `package.json`.

### APIs Discovered
- REST and SSE - `SA/backend/app/api/` - 23 route decorators (chat and customers, health, operator status, reset and demos, tool console, database viewer, scenarios). Contract: `SA/docs/api-contract.md`.
- MCP (stdio) - `SA/backend/mcp_server/`, listed in `SA/backend/servers.json` - 5 servers: orders, payments, shipping, tickets, knowledge. Started with `-m` and `cwd=BACKEND_ROOT`; unaffected by the move.

### Frameworks & Libraries
- FastAPI, Pydantic, uvicorn, `mcp<2`, psycopg, fastembed, openai, python-dotenv - exact pins in `backend/requirements.txt` - backend
- React 18.3, Vite 6, TypeScript 5.7, Tailwind 3.4 - frontend
- pytest, pytest-cov, ruff, diff-cover, pip-audit - dev tools
- Postgres 16 with pgvector (`pgvector/pgvector:pg16`), nginx 1.27, Python 3.11 and Node 22 images

### Test Coverage
- **Test Directories**: `SA/backend/tests/{agent,app,mcp,rag}/`, `SA/scripts/tests/` (both collected by `pyproject.toml:15`), `*.test.ts(x)` under `SA/frontend/src/`
- **Test Frameworks**: pytest; Vitest with React Testing Library
- **Coverage Config**: present - `pyproject.toml:31-40`, `scripts/checks/gates.conf` (`DIFF_COVERAGE_MIN=80`), `check.sh:18` and `check.sh:67-78`

### Code Quality Indicators
- **Linting**: Ruff (`backend/pyproject.toml`, run over `.` and `../scripts`); ESLint and Prettier in `frontend/`; structure checks in `scripts/checks/` (architecture, file size, CLAUDE.md context, docs paths, lock files)
- **CI/CD**: `.github/workflows/ci.yml` (push to `main`), `.githooks/pre-commit` and `pre-push` (`core.hooksPath=.githooks` is set in this clone). `git remote -v` printed nothing, so there is no remote and CI cannot be proven by a run from this clone.
- **Documentation**: root `README.md`; hand-off docs in `SA/docs/`; module docstrings are good.

### Technical Debt Signals
- The folder name `support-agent` is hard-coded in hooks, CI, README and tooling tests, and "app root" and "repo root" are treated as two folders in `claude_context.py`, `docs_paths.py`, `file_size.py`, `task.sh` and several tests.
- The Compose project name is implicit (no `name:` key), so the database volume depends on the folder name.
- `SA/.venv` was created at another path (`pyvenv.cfg` and `Scripts/activate:38` name `C:\Users\balin\Desktop\FDE\support-agent\.venv`). It has already been moved once; `python -m` works by design of the checks, but `activate` is stale.
- Several tooling tests skip a whole module when a folder is not found, so a layout change can hide them.

---

## Move impact inventory

### 1. Every `support-agent` reference outside `aidlc/` and dependency folders

**Must change (behaviour depends on it)**

| File:line | Content / effect |
|---|---|
| `.githooks/pre-commit:14` | `bash "$root/support-agent/scripts/check.sh"` - fails loudly and refuses every commit if stale |
| `.githooks/pre-push:5` | same, for push |
| `.github/workflows/ci.yml:18` | `working-directory: support-agent` (job default) |
| `.github/workflows/ci.yml:38`, `:62` | `working-directory: support-agent/frontend` |
| `SA/scripts/tests/test_ci_workflow.py:16,17,54,84` (plus name `:53`) | old-workflow path, skip guard, asserts `working-directory: support-agent`, secret-scan folder |
| `SA/scripts/tests/test_git_hooks.py:37,58,64,71` | skip guard; throwaway repo builds `support-agent/scripts` |
| `SA/scripts/tests/test_line_endings.py:15,23-26,47,51` | skip guard; paths checked for `eol=lf` and CRLF |
| `SA/scripts/tests/test_task_runner.py:86` | asserts cwd ends with `support-agent/backend` - will fail |

**Self-contained fixtures (pass unchanged, but mimic the old layout; rewrite if the code under test changes)**
- `SA/scripts/tests/test_check_claude_context.py:19,21,43,50,58,64,70,73` - fixture assumes repo = parent of app folder. Will need rewriting with `claude_context.py:44`.
- `SA/scripts/tests/test_check_docs_paths.py:25` (test name `:71`) - same, for `docs_paths.py:84`.
- `SA/scripts/tests/test_diff_coverage.py:65` - builds `repo/support-agent`.
- `SA/scripts/tests/test_task_runner.py:124` - builds `tmp/support-agent/scripts`.
- `SA/scripts/tests/test_repo_paths.py:13` - made-up path string, no filesystem use.

**Docs, comments and messages**
- `README.md:7,8,17-27,29,35-44` (links and folder map; row 17 "the application" goes away)
- `SA/docs/setup.md:4`, `SA/docs/operations.md:4`, `SA/docs/troubleshooting.md:4`, `SA/docs/mentor-issues-checklist.md:7`, `SA/docs/research/project-structure-and-competitors.md:15-17` (records the decision to keep this layout, which the move reverses)
- `SA/.dockerignore:1`; `SA/backend/requirements.in:1`; `SA/backend/pyproject.toml:34`
- `.githooks/pre-commit:2`, `.githooks/pre-push:3`
- `SA/scripts/check.sh:4,108` (`:108` is a user message); `lib.sh:4-5`; `task.sh:4,19,28`; `verify.sh:4,35` (`:35` is a user message)
- `SA/scripts/checks/check_common.py:28,45`; `architecture.py:3`; `claude_context.py:3,5`; `docs_paths.py:3,10`; `file_size.py:3,9`; `lockfiles.py:3`; `size-exclusions.txt:3,16`
- Skip messages: `test_check_architecture.py:10`, `test_check_claude_context.py:10`, `test_check_docs_paths.py:10`, `test_check_file_size.py:10`, `test_lockfiles.py:11`, `test_nginx_config.py:18`, `test_skeleton_check.py:16`, `test_diff_coverage.py:30`, `test_task_runner.py:44`; comments `test_ci_workflow.py:13`, `test_git_hooks.py:16`, `test_docs.py:17`
- `SA/scripts/tests/test_layout.py:36` (assert message); `SA/backend/tests/app/test_config_paths.py:38` (comment)

**Names, not paths (leave as they are)**
- `backend/pyproject.toml:6` (`support-agent-backend`), `app/config.py:24,27` and `tests/mcp/test_mcp_startup.py:109` (`support_agent` log-handler flag), `tests/conftest.py:54` (module alias), `app/main.py:1`, `app/schemas.py:1`
- Root `.claude/` hits are AI-DLC's `support_agents` field, unrelated.
- `SA/backend/coverage.xml:6-11` holds old absolute paths; generated and ignored, rebuilt by the next full check.

**Outside the requested search, but will go stale:** `aidlc/spaces/default/memory/team.md` names `support-agent` in several lines (including "start the app with `docker compose up` (from `support-agent/`)" and the CI `working-directory` rule). Memory files are edited at a gate. The codekb is also path-based.

### 2. Paths computed from a file's location

**Wrong after the move (repo root vs app root)**

| File:line | Today | After the move | Failure mode |
|---|---|---|---|
| `scripts/checks/claude_context.py:44` `repo = root.parent` | repo root | `C:\Users\balin\Desktop` | Walks every CLAUDE.md on the Desktop and finds no `.claudeignore`: fails |
| `scripts/checks/docs_paths.py:84` `repo = root.parent` (used `:94-96`) | repo root | Desktop | Walks every Markdown file on the Desktop: fails and is slow |
| `scripts/task.sh:16` `REPO_DIR=dirname PROJECT_DIR` (used `:23-24`) | repo root | Desktop | `task.sh setup` runs `git config` outside the repo |
| `scripts/tests/test_docs.py:22` `REPO = SA.parent` (used `:199`; `:94` also takes `sa.parent/README.md`) | repo root | Desktop | `test_docs_contain_no_secrets` fails |
| `scripts/tests/test_ci_workflow.py:14` `ancestor(..., 3)` | repo root (needs 2) | Desktop | **Whole module skips** (`:17`) |
| `scripts/tests/test_git_hooks.py:17` `ancestor(..., 3)` | repo root (needs 2) | Desktop | **Whole module skips** (`:37`) |
| `scripts/tests/test_line_endings.py:14` `ancestor(..., 3)` | repo root (needs 2) | Desktop | **Whole module skips** (`:15`) |

For the last three, fixing the depth alone is not enough: the guard also tests for a `support-agent/` folder.

**Same code, meaning changes (app root becomes the repo root)**
- `scripts/checks/file_size.py` (root from `check_common.py:29`; walk at `file_size.py` `source_files`): it will now walk `.claude/` and `aidlc/`. **98 source files under `.claude/` are over 350 lines**, so the check fails unless `size-exclusions.txt` excludes the AI-DLC folders. `aidlc/` has none over the limit today.
- `scripts/lib.sh:7-8`, `verify.sh:16-18`, `check.sh` (`PROJECT_DIR` throughout): stay correct. `.venv` is looked up at `$PROJECT_DIR/.venv` (`lib.sh:23`, `task.sh:26,29`).
- `scripts/checks/check_common.py:29` `parents[2]`: stays correct.
- `check.sh:67-78` diff coverage: report paths and git paths will now share one root. `COVERAGE_BASE` / `HEAD~1` is compared across a rename; changed lines inside moved files are still measured.

**Unaffected (both files move together, depth unchanged)**
- `scripts/tests/`: `parents[2]` in `test_check_architecture.py:7`, `test_check_claude_context.py:7`, `test_check_docs_paths.py:7`, `test_check_file_size.py:7`, `test_lockfiles.py:7`, `test_layout.py:10`, `test_nginx_config.py:14`, `test_frontend_typecheck.py:13`, `test_skeleton_check.py:12`, `test_diff_coverage.py:136`, `test_docs.py:17`; `parents[1]` in `test_diff_coverage.py:15`, `test_task_runner.py:9`
- `backend/app/config.py:14-15,34,40`: `REPO_ROOT = BACKEND_ROOT.parent` becomes the true repo root, which still holds `frontend/dist` and `.env`
- `backend/agent/llm.py:32-33`, `db/seed.py:32-33`, `db/apply_migrations.py:15-16`, `mcp_server/database.py:8-9` (`backend/.env`, then its parent)
- `backend/agent/mcp_tools.py:25`, `agent/check_llm.py:22`, `rag/ingest.py:28`, `rag/eval_retrieval.py:27`, `db/init_db.py:26`, `tests/**` `parents[1]` or `[2]` (all stay inside `backend/`)
- `backend/pyproject.toml:14-15` and `check.sh:18,34-35` use `../scripts`, relative to `backend/`: still valid
- `frontend/`: relative imports only; nothing reaches outside `frontend/`

### 3. Collisions between `SA/` and root entries

| Name | Root | `SA/` | Result |
|---|---|---|---|
| `.claude/` | AI-DLC install: `CLAUDE.md`, `settings.json`, `settings.local.json(.example)`, `rules/aidlc.md`, `agents/`, `skills/`, `hooks/`, `tools/`, `knowledge/`, `sensors/`, `scopes/`, `aidlc-common/` | `rules/{backend,frontend,rag-and-safety}.md` only; no settings, skills or CLAUDE.md | **The one directory merge.** No file-name clash |
| `README.md` | project overview | none | no clash |
| `.gitignore` | app patterns plus AI-DLC block | none | no clash; unanchored patterns keep the same effect |
| `.claudeignore` | present | none | no clash |
| `.github/` | `workflows/ci.yml` | none | no clash |
| `docs/` | none | hand-off docs | no clash |
| `CLAUDE.md` | only `.claude/CLAUDE.md` | `CLAUDE.md` (`@AGENTS.md`, line 3) | root `CLAUDE.md` loads alongside `.claude/CLAUDE.md`; keep `AGENTS.md` beside it |
| `AGENTS.md` | none | app coding instructions | becomes the root `AGENTS.md`. `.claude/CLAUDE.md` text refers to a root `AGENTS.md` for AI-DLC "Shared onboarding", which this file does not contain. An AI-DLC upgrade or doctor may treat that name specially (not verified) |
| `.dockerignore`, `.env`, `.env.example`, `.agents/`, `.venv/`, `.pytest_cache/`, `skills-lock.json`, `docker-compose*.yml`, `backend/`, `frontend/`, `infra/`, `scripts/` | none | present | no clash |

- `SA/.claude/rules/*` use `paths:` frontmatter (`backend/**`, `frontend/**`). These become correct relative to the repo root once merged.
- `.claude/rules/aidlc.md` imports `@../../aidlc/active-memory/*`; unaffected.
- `.claude/settings.local.json` allow rules use `../.venv/Scripts/python` from `backend/`: still valid.
- `.claude/CLAUDE.md` is 136 lines (limit 150). `claude_context.py` already checks it.
- `.claude/` and `aidlc/` stay excluded from the docs-path check (`docs_paths.py:23`).

### 4. Docker Compose naming, volumes and paths
- No `name:` in either compose file, no `COMPOSE_PROJECT_NAME` in the shell or `.env`. The project name is the folder name: `support-agent` today, **`fde_new` after the move**.
- `docker volume ls` today: **`support-agent_pgdata`** and **`support-agent_models`** (labels: project `support-agent`, volumes `pgdata`, `models`). Images: `support-agent-{init,backend,frontend}:latest`. No `support-agent` containers exist at scan time.
- Unrelated and not to be touched: `venv_pgdata` (project `venv`, from the older `Desktop\FDE` checkout), `magic-connectors_postgres-data`.
- Without a fix, the first Compose command after the move creates empty `fde_new_pgdata` and `fde_new_models`. The data is not deleted but appears lost. This includes `check.sh --full` (`:43`, `docker compose up -d --wait db`), which the pre-commit hook runs on `main`, so **committing the move itself would trigger it**.
- Fix to weigh: top-level `name: support-agent` in `docker-compose.yml` (keeps both volume names and the image names). It must be in place before any Compose command runs from the root. Worktrees would share that project name, as they do today.
- `.env`: `env_file: .env` (`docker-compose.yml:26,42`) resolves beside the compose file, so `.env` must move to the root.
- Relative paths: `build.context: .` and `dockerfile: infra/backend.Dockerfile` (`:22-23,39-40`), `infra/frontend.Dockerfile` (`:65-66`); bind mount `./infra/nginx.local.conf` (`docker-compose.operator.yml:15`). All move together; no edit needed.
- Dockerfile `COPY` paths (`backend.Dockerfile:5,10`; `frontend.Dockerfile:4,8,14`) are context-relative: no edit needed.
- `.dockerignore` moves with the context. The root context then also holds `aidlc/`, `.git/`, `.github/`, `.githooks/`; `**/.claude` and `**/.agents` are already excluded. Image contents do not change; only context handling does.

### 5. Local-only (git-ignored) items
`git mv` moves tracked files only. These stay behind in `SA/` unless moved by hand.

| Item | Action |
|---|---|
| `SA/.env` | move to the root (holds keys; do not recreate or print). Compose and `verify.sh` fail loudly without it |
| `SA/.venv/` | recreate at the root (`bash scripts/task.sh setup`, after `task.sh:16` is fixed); venvs are not relocatable |
| `SA/frontend/node_modules/` | travels if the folder is moved on disk; otherwise `npm ci` |
| `SA/.agents/skills/design-taste-frontend` | move, or reinstall from `skills-lock.json` |
| `backend/coverage.xml`, `backend/.coverage`, `frontend/{coverage,dist}/`, `*.tsbuildinfo`, caches, `__pycache__/` | delete; regenerated |

A left-over `SA/` folder holding these would keep the `is_dir("support-agent")` guards true on this machine and false in a clean clone, giving different results in the two places.

### 6. Checks that would silently skip or weaken
1. `test_ci_workflow.py` - module skip: no checks on CI triggers, permissions, locked installs or literal keys.
2. `test_git_hooks.py` - module skip: hook refusal behaviour untested.
3. `test_line_endings.py` - module skip: CRLF protection untested.
4. `test_frontend_typecheck.py:15-16` - skips if `frontend/node_modules` was not moved or reinstalled.
5. `test_ci_workflow.py:29` - `OLD_WORKFLOW` would point at a path that can no longer exist, so the assertion becomes empty.
6. Compose data (section 4) - no error; the app starts on a freshly seeded database.
7. Not silent but easy to misread: `claude_context.py`, `docs_paths.py` and `file_size.py` fail loudly; they must be fixed to look at the right root, not loosened.
- The skip count before and after the move is a direct way to detect items 1-4.

## Handoff Summary
- **Intent-relevant finding**: The move is not only a path rename. (a) The Compose project name, and so the database volume `support-agent_pgdata`, comes from the folder name (`docker-compose.yml` has no `name:`, volumes at `:73-75`). (b) Code that treats `root.parent` as the repository (`claude_context.py:44`, `docs_paths.py:84`, `task.sh:16`, `test_docs.py:22`) would point at the Desktop. (c) Three test modules would skip (`test_ci_workflow.py:17`, `test_git_hooks.py:37`, `test_line_endings.py:15`). (d) `file_size.py` would start scanning the AI-DLC install and fail.
- **Risks / follow-up**:
  - Set the Compose project name before running any Compose command, hook or `check.sh --full` from the new root.
  - Record a baseline (passed and skipped counts, `docker volume ls`, a data row count) before the move and compare after.
  - Move `.env` by hand; recreate `.venv`; fix `task.sh:16` before running `setup`.
  - Merge `SA/.claude/rules/` into `.claude/rules/` without touching `aidlc.md` or the settings.
  - Decide whether `AGENTS.md` at the root is acceptable given AI-DLC's use of that name.
  - `team.md` names `support-agent/` and needs a gated update; the verification command recorded for AI-DLC work (`bash support-agent/scripts/verify.sh`, `verify.sh:4`) changes too.
  - No git remote is configured, so CI changes can be checked only by `test_ci_workflow.py`, which must therefore not be left skipping.
