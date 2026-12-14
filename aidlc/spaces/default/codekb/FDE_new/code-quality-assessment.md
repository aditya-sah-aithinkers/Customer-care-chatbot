# Code Quality Assessment

Nothing was run during this scan. These notes come from reading the code.

## Tests

- 28 test files in `backend/tests/`, 16 in `scripts/tests/`, 9 beside the frontend sources. Database tests need Postgres.
- Coverage: 80% on changed lines (`scripts/checks/gates.conf`), enforced by `scripts/check.sh` with `diff-cover`.
- Tooling tests skip whole modules when a folder is not found, so a broken path can look like a pass. Compare skip counts before and after a move.

## Linting and typing

- Ruff (line length 100; E, F, W, I, B, UP) in `backend/pyproject.toml`.
- ESLint, Prettier and `tsc` through `tsconfig.app.json` for the frontend.
- Structure checks: boundaries, file size (350 lines, 200 for frontend views), CLAUDE.md size and `.claudeignore`, docs paths, lock files.
- Few suppressions: `eslint-disable` at `components/operator/DatabaseModal.tsx:39` and `test/setup.ts:16, 18`; `# noqa: E402` at `agent/check_llm.py:26`.

## CI and local gates

- `scripts/check.sh`: fast steps (locks, structure, Ruff, ESLint, Prettier, typecheck, Vitest); the full run adds database, backend tests, build and coverage.
- Git hooks run it (`core.hooksPath=.githooks`); `.github/workflows/ci.yml` runs it on push to `main`, with report-only dependency audits.
- No git remote is configured in this clone, so CI cannot be proven by a run from here.

## Documentation

Good guides in `support-agent/docs/` and clear module docstrings. Path accuracy is partly checked by `docs_paths.py`; fenced code blocks and agent rule globs are not checked.

## Technical debt

- The folder name and the one-level nesting are hard-coded (`code-structure.md`).
- The data volume name depends on the folder name (`dependencies.md`).
- `.env` loading is repeated in five modules.
- `agent/llm.py:147` names `AGENT_SETUP.md`, which no longer exists.
- `mcp_server/common.py:1` and `db/migrations/002_payments_tickets.sql:1` say four MCP servers; there are five.

## Open work

`support-agent/docs/ai-dlc/work-plan.md:8-10`: retrieval evaluation, demo rehearsal, and the CI pipeline stage of intent `261204-mentor-fixes`.

## Risk for the current intent

- High: Compose volume naming; repository checks that skip or look at the wrong root.
- Medium: merging `support-agent/.claude/rules/` into the AI-DLC `.claude/` (no file-name clash); the app's `AGENTS.md` taking the root name; the file-size check walking AI-DLC files.
- Low: backend and frontend source, which move as whole folders.
