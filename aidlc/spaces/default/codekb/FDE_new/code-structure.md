# Code Structure

## Layout

Repository root: `.claude/` (AI-DLC), `aidlc/`, `.github/`, `.githooks/`, `.gitattributes`, `.gitignore`, `.claudeignore`, `README.md`, `support-agent/`.

```
support-agent/
  AGENTS.md  CLAUDE.md  .claude/rules/  skills-lock.json  .env.example  .dockerignore
  docker-compose.yml  docker-compose.operator.yml
  backend/
    agent/   app/ (api/, services/)   mcp_server/   rag/   db/ (migrations/)
    knowledge/ (7 .md)   tests/ (agent, app, mcp, rag, shared helpers)
    servers.json  pyproject.toml  requirements*.in  requirements*.txt
  frontend/src/ (api, components/{chat,inspector,layout,operator}, hooks, pages, test, theme, types)
  scripts/ (check.sh, task.sh, verify.sh, lib.sh, skeleton_check.py, checks/, tests/)
  infra/ (2 Dockerfiles, nginx.conf, nginx.local.conf)
  docs/ (guides, ai-dlc/work-plan.md, design/, research/)
```

## Code patterns

- `backend/` is the Python import root. Code imports by package name (`app.*`, `agent.*`, `mcp_server.*`, `rag.*`, `db.*`) and runs with `python -m`. `scripts/tests/test_layout.py` forbids `sys.path` edits.
- Thin routers in `app/api/`, logic in `app/services/`.
- MCP tools wrap their work in `mcp_server/common.run_tool` (transaction and audit).
- Frontend API and SSE calls are in `src/api/client.ts` and `src/hooks/`; imports never leave `frontend/`.

## Folder-depth anchors

These compute a root from a file's location.

**Meaning changes if the app folder becomes the repository root**

| Place (in `support-agent/`) | Problem after a move |
|---|---|
| `scripts/checks/claude_context.py:44`, `docs_paths.py:84` (`root.parent` = repo) | would point outside the repository |
| `scripts/task.sh:16` (`REPO_DIR`) | same |
| `scripts/tests/test_docs.py:22` (`SA.parent`) | same |
| `scripts/tests/test_ci_workflow.py:14`, `test_git_hooks.py:17`, `test_line_endings.py:14` (`ancestor(..., 3)`) | wrong folder; the modules then skip (`:17`, `:37`, `:15`) |
| `scripts/checks/file_size.py` (walks the app root) | would also walk `.claude/` and `aidlc/` |

**Stay valid:** `backend/` anchors (`app/config.py:14-15`, `agent/llm.py:32-33`, `agent/mcp_tools.py:25`, `mcp_server/database.py:8-9`, `db/`, `rag/`, `tests/`), `scripts/lib.sh:7-8`, `scripts/verify.sh:16-18`, `scripts/checks/check_common.py:29`, `parents[2]` in the other `scripts/tests/`, and `backend/pyproject.toml:14-15` (`../scripts`).

## Literal folder names

`support-agent` is hard-coded in `.githooks/pre-commit:14`, `pre-push:5`, `.github/workflows/ci.yml:18, 38, 62`, root `README.md:7-44`, tests in `scripts/tests/` (`test_ci_workflow`, `test_git_hooks`, `test_line_endings`, `test_task_runner:86`), several test fixtures, `docs/`, and script comments and messages.

## Local-only files

`.env`, `.venv/`, `.agents/`, `frontend/node_modules/` and build output are git-ignored, so `git mv` leaves them behind. `.venv` was created at another path and should be recreated after a move.
