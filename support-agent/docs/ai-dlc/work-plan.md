# Work plan and demo checklist

Use this as the shared status page for the project. Update status only after
checking the code or running the relevant validation.

## Completed structure & architecture upgrades

- [x] Separate `backend/` (Python/FastAPI/MCP/RAG) and `frontend/` (React/TypeScript/Vite/Tailwind).
- [x] Split monolithic `ui/app.py` into `backend/app/api/*`, `backend/app/services/*`, `config.py`, `schemas.py`, `main.py`.
- [x] Replace monolithic `ui/static/app.js` with modular React components under `frontend/src/components/{layout,chat,inspector,modals}`.
- [x] Make the first screen clean and chat-focused (`InspectorDrawer` collapsed by default).
- [x] Add runtime `ContextManager` (`backend/agent/context_manager.py`) for token budgeting & rolling compaction.
- [x] Add `005_chat_turns.sql` migration + best-effort turn persistence + `/health/live` and `/health/ready`.
- [x] Add `test_retrieval_works_after_source_files_removed` in `backend/tests/test_rag.py` to prove pgvector independence from disk `.md` files.
- [x] Add `CLAUDE.md`, `.claudeignore`, `.claude/rules/*`, `docs/api-contract.md`, `docs/design-system.md`, `docs/deployment.md`, Dockerfiles, and GitHub Actions CI.

## Remaining local verification (requires Postgres + network for npm)

- [ ] Run `cd frontend && npm install && npm run typecheck && npm run build` to generate `node_modules` and verify the TypeScript bundle.
- [ ] Start pgvector (`docker compose up -d db`), run `backend/db/apply_migrations.py`, and run the full `backend/` `pytest -q` suite including `test_rag.py` and `test_ui_database.py`.
- [ ] Run `backend/rag/eval_retrieval.py --verbose` and rehearse the live demo flow.
