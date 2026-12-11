# Requirements: folder structure refactor

Sources: the person's request and answers (`requirements-analysis-questions.md`), and the code knowledge base `business-overview.md`, `architecture.md` and `code-structure.md`.

## Intent analysis

The person wants a folder structure good enough to rate about 9 out of 10, with the project still working exactly as before. The rating is a judgement. The measurable test of success is that every requirement below is met and every check in the non-functional requirements passes. This is a refactor: no feature changes.

## Functional requirements

Paths are relative to `support-agent/`.

- **FR1** Safe starting point.
  - **FR1.1** The staged restructure is committed on `main` before any further change, locally, with no push. `.env` and other secrets are not in the commit.
  - **FR1.2** Before any file move, record the backend test results (passed, failed, skipped), and the frontend type check, build and test results.
- **FR2** A `.dockerignore` keeps `node_modules`, `.venv`, `.env`, `.agents`, `__pycache__`, test and coverage output, and `dist` out of the build context.
- **FR3** Retrieval code (`retriever`, `chunker`, `embedder`) lives in `backend/rag/`. The MCP knowledge server imports it from there.
- **FR4** The backend is one set of packages.
  - **FR4.1** Code imports other backend code by package name.
  - **FR4.2** No file in `backend/` changes `sys.path`.
  - **FR4.3** The five MCP servers start from both the web app and the agent command line, locally and in Docker.
  - **FR4.4** Every documented or scripted command that runs a backend file (database setup, seeding, migrations, ingest, retrieval evaluation, operator reset) still works, or is updated in the same change.
- **FR5** The tests of repository tooling move from `backend/tests/repo/` to beside `scripts/`, and the local check still runs them.
- **FR6** Frontend folders.
  - **FR6.1** `components/modals/` is replaced by a folder named for the feature its files serve.
  - **FR6.2** `src/a11y.test.tsx` moves into `src/test/`.
- **FR7** `docs/ai-dlc/work-plan.md` stays where it is and gains one line saying how it differs from the `aidlc/` records.
- **FR8** Every reference to a moved path is updated: imports, `servers.json`, Dockerfiles, check scripts and their lists, test paths, agent rule globs in `.claude/rules/`, and documents, including the mentor issues checklist.

## Non-functional requirements

- **NFR1** Behaviour is unchanged: HTTP routes and payloads, MCP tool names, inputs and outputs, and the Triage, Policy, Checker flow.
- **NFR2** After the change no test that passed before fails or is newly skipped, and the total number of tests run is not lower. Lines changed keep at least 80% coverage.
- **NFR3** The local check script passes.
- **NFR4** `docker compose up --build` starts the app, `/health/ready` succeeds, and one scripted chat question returns a grounded policy answer.
- **NFR5** No new third-party dependency is added, and nothing is pushed.

## Constraints

- Test first for any behaviour that could change, as the team's testing posture requires.
- Ask the person before changing the Triage, Policy, Checker flow or any MCP tool input or output.
- The `support-agent/` wrapper folder, the two `.claude/` folders and the `aidlc/` records stay.

## Assumptions

- Docker Desktop is available and `support-agent/.env` holds a working LLM API key, needed for NFR4.
- `database.py` may stay in `mcp_server/`; `rag/` and `db/` import it by package name.

## Out of scope

- New features and UI changes.
- The `AGENT_SETUP.md` mention in an `llm.py` error message.
- Merging the two places that launch the MCP servers.

## Open questions

- None.
