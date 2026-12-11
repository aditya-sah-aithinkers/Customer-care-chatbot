# Code Quality Assessment

Nothing was run during this scan. These notes come from reading the code.

## Tests

- Backend: 42 test files in `backend/tests/{agent,app,mcp,rag,repo}/`, with scripted-LLM, concurrency, RAG and repository-rule tests. Database tests need Postgres.
- Frontend: 9 test files beside the sources, including accessibility tests.
- Coverage: 80% on changed lines (`scripts/checks/gates.conf`), enforced by `scripts/check.sh` with `diff-cover`.
- Gap for this intent: repository tests skip when a tree is absent, so a broken path can show as a skip. Compare skip counts before and after a move.

## Linting and typing

- Ruff (line length 100; E, F, W, I, B, UP) in `backend/pyproject.toml`.
- ESLint, Prettier and `tsc` through `tsconfig.app.json` for the frontend.
- Few suppressions: `# noqa: E402` after path edits; `eslint-disable` at `components/modals/DatabaseModal.tsx:39` and `test/setup.ts:16, 18`.

## CI and local gates

- `scripts/check.sh`: fast steps (locks, structure, Ruff, ESLint, Prettier, typecheck, Vitest); the full run adds database, backend tests, build and coverage.
- Git hooks run it; `.github/workflows/ci.yml` runs it on push to `main`, with report-only dependency audits.

## Documentation

Good guides in `support-agent/docs/` and clear module docstrings. Path accuracy is partly checked by `docs_paths.py`; fenced code blocks and agent rule globs are not checked.

## Technical debt

- Path edits and flat imports (`code-structure.md`, `dependencies.md`).
- `.env` loading repeated in five modules.
- MCP launch logic repeated (`architecture.md`).
- No `.dockerignore` (`code-structure.md`).
- `agent/llm.py:147` names `AGENT_SETUP.md`, which no longer exists.
- `mcp_server/common.py:1` says four servers; there are five. `db/migrations/002` says the same.
- `agent/orchestrator.py:200-206` calls private members of the policy agent.
- No TODO or FIXME markers found.

## Open work

`docs/ai-dlc/work-plan.md:6-8`: retrieval evaluation, demo rehearsal, and the CI pipeline stage of the previous intent.

## Risk for a behaviour-preserving restructure

- High: moving `mcp_server/` or changing how its modules import each other.
- Medium: moving tests, scripts or documents that other files name literally.
- Low: moving frontend components, if imports and size-limit folders are respected.
