# Requirements: move support-agent/ to the top of the project

## Intent analysis

The person wants the repository to show a clean shape: `frontend/`, `backend/`, `infra/`, `docs/` and `README.md` at the top, as their reviews asked. The application must keep working and keep its data. Sources: their request in this work, the three answers in `requirements-analysis-questions.md`, and the code scan (`business-overview.md`, `architecture.md`, `code-structure.md`).

Today everything lives in `support-agent/`. Below, "root" means the repository's top folder.

## Functional requirements

- FR1: Layout
  - FR1.1: Every tracked file under `support-agent/` moves to the same relative path under the root, keeping git history (`git mv`).
  - FR1.2: After the move no `support-agent/` folder exists.
  - FR1.3: `support-agent/.claude/rules/` files join the root `.claude/rules/`; no existing AI-DLC file or setting is changed or overwritten.
  - FR1.4: `AGENTS.md` and `CLAUDE.md` move to the root, changed only where paths require it.
- FR2: Data
  - FR2.1: `docker-compose.yml` fixes the project name to `support-agent`, so the existing volumes `support-agent_pgdata` and `support-agent_models` are used.
  - FR2.2: The name is set before any Compose command, hook or full check runs from the root.
- FR3: Local files
  - FR3.1: `.env`, `.agents/` and `frontend/node_modules/` move to the root; `.env` is never printed or committed.
  - FR3.2: `.venv` is rebuilt at the root from the locked requirement files.
  - FR3.3: The old folder is deleted once it holds only regenerable caches and build output.
- FR4: References
  - FR4.1: Git hooks, the CI workflow, scripts, tests, docs and agent rules refer to the new paths.
  - FR4.2: Code that assumes the repository is the parent of the app folder uses the root itself.
  - FR4.3: Structure checks skip the AI-DLC folders (`.claude/`, `aidlc/`) and still check all application files.
  - FR4.4: Paths in `aidlc/spaces/default/memory/team.md` are updated, with no rule changed.
- FR5: `README.md` has a setup section and a short structure map.

## Non-functional requirements

- NFR1: HTTP routes and payloads, MCP tool names, inputs and results, and the Triage, Policy, Checker flow do not change.
- NFR2: The full local check passes. No fewer tests run than before the move (baseline recorded first), and no test is newly skipped.
- NFR3: Changed lines keep at least 80% coverage.
- NFR4: `docker compose up -d --build --wait` from the root works, `/health/ready` reports ready, one scripted chat question gets a grounded answer, and the database row counts match the ones recorded before the move.
- NFR5: No new third-party dependency. Commits are local; nothing is pushed.

## Constraints

- Test first for behaviour changes in scripts and checks.
- `aidlc/` stays at the root.
- Do not remove Docker volumes or reset the database.
- Other Docker projects on this machine are not touched.

## Assumptions

- Docker Desktop is running and `.env` holds a working model key.
- No git remote is configured, so the CI workflow cannot be proven by a run; its test covers it.
- Components and pages stay under `frontend/src/`, and API and services under `backend/app/`, which already matches the requested shape.

## Out of scope

- New features and UI changes.
- Renaming or regrouping folders inside `backend/` or `frontend/`.
- The migration comment that names the old ingest command.

## Open questions

None.
