# Requirements: Mentor Fixes for the Support-Agent Chatbot

## Intent Analysis

- **Request type**: Enhancement and remediation of an existing (brownfield) system, system-wide.
- **Goal**: Every one of the 26 issues the mentor raised is closed by a concrete change and proved by a test or a recorded verification step, and the project moves from proof-of-concept toward a hand-off-ready, production-minded codebase. All work in the repository follows AI-DLC from now on.
- **Product**: "Morrow" demo shop customer-support chatbot. One orchestrator runs Triage → Policy → Checker; the Policy agent uses five MCP tool servers (orders, payments, shipping, tickets, knowledge) and RAG over pgvector (business-overview.md, architecture.md).
- **Starting point**: the reverse-engineering scan (code-quality-assessment.md) found that issues 1-5 already look resolved in the current code but are unproven; issues 6, 22 and 23 have concrete defects; the rest are partly addressed or process issues. The current layout is in code-structure.md.
- **Fixed boundaries** (the person's rules, `project.md` Mandated): the Triage → Policy → Checker flow and every MCP tool's inputs and outputs stay as they are unless the person approves a change. None of the requirements below changes either one.
- **How work is done** (team-practices.md): TDD for every behaviour change, systematic debugging for every bug, an 80% line-coverage floor on new and changed code, a local check script that blocks each squash-merge into `main`, and a walking skeleton first.

Issue numbers below (#1-#26) follow the person's list: the eight unnumbered "Code structure" items are #1-#8 in the order given, then #9-#26 as numbered.

## Functional Requirements

### FR1. Structure guards: keep the code-structure fixes fixed (#1, #2, #3, #4, #5)
Source: mentor #1-#5; Q1 = A; code-quality-assessment.md M1-M5.

- **FR1.1** The system shall include an automated architecture test that fails when any file under `support-agent/frontend/` imports from `support-agent/backend/` (or the reverse), and when the backend serves HTML other than the optional built frontend bundle mount.
  - Given the current code, When the architecture test runs, Then it passes.
  - Given a frontend file that imports a backend path, When the test runs, Then it fails and names the file.
  - Given a new backend route that returns an HTML page, When the test runs, Then it fails and names the route.
- **FR1.2** The local check script shall fail when any hand-written source file exceeds 350 lines, or any frontend page or component file exceeds 200 lines (generated files, lockfiles and test fixtures are excluded by an explicit list).
  - Given today's largest files (seed.py 330, DatabaseModal.tsx 125 lines), When the check runs, Then it passes.
  - Given a component file of 201 lines, When the check runs, Then it fails and names the file and its line count.
  - Given a 351-line Python module, When the check runs, Then it fails.
- **FR1.3** `npm run typecheck` shall type-check every file under `frontend/src/`, and `npm run build` shall succeed from a clean checkout.
  - Given a deliberate type error in `src/`, When `npm run typecheck` runs, Then it exits non-zero (today it passes, TD5).
  - Given a clean checkout with the committed lockfile, When `npm ci && npm run build` runs, Then it exits 0.
- **FR1.4** The frontend shall keep a page → components → hooks/api hierarchy, proved by component tests: the chat page renders its layout, chat and inspector components as separate components, and no component outside `src/api/` and `src/hooks/` calls `fetch`.
  - Given the chat page, When it is rendered in a test, Then the top bar, message list, composer and (in operator mode) the inspector each render from their own component.
  - Given a component that calls `fetch` directly, When the architecture test runs, Then it fails and names the file.

### FR2. A standard, findable repository layout (#7, #8, #12)
Source: mentor #7, #8, #12; Q3 of Practices Discovery (CI at root); code-structure.md.

- **FR2.1** The repository root shall contain a `README.md` with a folder map that names where the frontend, backend, MCP servers, RAG, infrastructure, docs and tests live, and that cites the layout pattern chosen in the research note (FR10.2).
  - Given a new developer reading only the root README, When they look for the frontend code, Then the README names `support-agent/frontend/src/` and its page, components, hooks and api folders.
  - Given a folder named in the folder map, When the docs-path check (FR9.4) runs, Then the path exists.
- **FR2.2** The CI workflow shall live at `.github/workflows/` at the repository root, with its jobs running inside `support-agent/`.
  - Given a push to `main` on GitHub, When CI starts, Then it runs the same checks as the local check script.
  - Given the old `support-agent/.github/workflows/ci.yml`, When the change is complete, Then that file no longer exists.

### FR3. One documented way to start the app (#6)
Source: mentor #6; Q2 = A; code-quality-assessment.md M6, TD8.

- **FR3.1** `docker compose up` (from `support-agent/`) shall start the database, run migrations and seed data through one-shot init services, ingest the policy documents only when the knowledge base is empty (first run), and then start the backend and frontend.
  - Given a clean machine with Docker and a filled-in `.env`, When `docker compose up` runs, Then the backend reports ready on `/health/ready` and the frontend loads, with no other manual step.
  - Given the database already holds data, When `docker compose up` runs again, Then migrations are not re-applied twice, seed data is not duplicated, and the knowledge base is not re-ingested or pruned.
  - Given the database container fails to start, When compose runs, Then the init services do not report success and the backend does not report ready.
- **FR3.2** A task runner at `support-agent/` shall provide at least these targets, each documented in the README: `dev` (local servers with reload), `test`, `check` (the local check script), `reset` (restore demo shop data), and `kb-sync` (FR4.2).
  - Given the task runner, When `check` runs on a clean tree, Then it runs every gate the local check script defines and exits 0.
  - Given an unknown target, When it is run, Then the runner lists the available targets and exits non-zero.

### FR4. Knowledge base is the source of truth (#23)
Source: mentor #23; Q3 (person's words) and Q9 = A; code-quality-assessment.md M16, TD6.

- **FR4.1** Policy answers shall come only from the stored knowledge base (`kb_chunks`); deleting policy source files without a sync shall not change answers.
  - Given the knowledge base has been ingested, When every file in `backend/knowledge/` is removed and a policy question is asked through the full chat pipeline, Then the reply is approved by the checker and cites a stored policy passage.
  - Given the files are removed, When Reset runs, Then the knowledge base still holds the same chunks and the same question still gets a grounded answer.
- **FR4.2** An explicit `kb-sync` operation shall add chunks for new files, re-index changed files, and remove chunks for files that no longer exist; nothing else (Reset, start-up after first run, ingest without the explicit prune option) shall remove chunks.
  - Given a new policy file, When `kb-sync` runs, Then a question answered only by that file gets a grounded answer.
  - Given a deleted policy file, When `kb-sync` runs, Then its chunks are gone and a question only it answered is no longer answered from it (the bot says it has no policy for that, or hands over).
  - Given the policy folder is empty or missing, When `kb-sync` runs, Then it refuses to empty the knowledge base unless given an explicit confirmation flag, and says why.
- **FR4.3** The ingest/sync result shall report how many files were added, re-indexed, removed and skipped, and name any file it could not read without stopping the rest.

### FR5. Fix the unstable features (#22)
Source: mentor #22; code-quality-assessment.md M14, M15, TD1, TD2, TD4, TD10; each fix follows systematic debugging (reproduce with a failing test first).

- **FR5.1** The backend root path shall resolve to `support-agent/backend/` locally and to the backend folder in the Docker image, so the web app starts all five MCP servers from `servers.json`.
  - Given the web app starts locally or in Docker, When start-up finishes, Then all five MCP servers are listed as up.
  - Given `servers.json` is missing, When the app starts, Then start-up logs an error naming the expected path.
- **FR5.2** MCP start-up failures shall be visible: a server that fails to start is marked down with its error, and `/health/ready` shall return HTTP 503 when any expected MCP server is not up.
  - Given one MCP server fails to start, When `/health/ready` is called, Then it returns 503 and names the server.
  - Given all five servers are up and the database is reachable, When `/health/ready` is called, Then it returns 200.
- **FR5.3** Reset shall run its scripts from the backend folder and report success or the failing step.
  - Given a running app, When Reset is triggered, Then demo shop data returns to the seeded state and the response reports success.
  - Given a reset script fails, When Reset is triggered, Then the response reports the failing step and the error, not success.
- **FR5.4** The inspector's Knowledge tab shall show the passage text and score the backend sends; the frontend types shall match the fields the backend already returns (`text`, `similarity`), so no MCP tool output changes.
  - Given a policy answer with retrieved passages, When the Knowledge tab is opened, Then each passage shows its text and score.
  - Given a passage with no score, When it renders, Then the score shows as "n/a", not blank or NaN.
- **FR5.5** Exceptions that are swallowed today (session store, observer events, tool console, orchestrator) shall be logged with their context; none shall be silently ignored.
  - Given a failure inside an observer event, When it happens, Then a log line names the component and error, and the chat reply still completes.

### FR6. Context management (#14, #15)
Source: mentor #14, #15; Q7 = A; Q10 = A; code-quality-assessment.md M9, TD7.

- **FR6.1** The Policy agent's in-memory message history shall be bounded (at most 50 messages, NFR6), keeping tool-call/result pairs together; older messages are folded into the rolling summary.
  - Given a session with 60 turns, When the next message is handled, Then the agent holds at most 50 messages and no tool result is separated from its call.
  - Given a single oversized tool result, When the payload is built, Then it is truncated with a visible marker and the payload stays within the budget.
- **FR6.2** The rolling summary shall keep the facts the checker relies on: order IDs, amounts, refund and store-credit outcomes, escalation ticket numbers.
  - Given a conversation where a refund of 25.00 on order E10042 succeeded and ticket T-7 was opened, When those turns are folded into the summary, Then the summary contains E10042, 25.00, the refund outcome and T-7.
- **FR6.3** After a backend restart, a session shall be rebuilt from its stored `chat_turns` when the browser sends its existing session id.
  - Given a session with stored turns, When the backend restarts and the customer sends a follow-up, Then the agent's context includes the earlier turns (via the summary) and the reply is consistent with them.
  - Given an unknown or expired session id, When a message is sent, Then the API returns a clear "session not found" error and the frontend starts a new session.
- **FR6.4** The repository shall keep AI-assistant context lean: a `.claudeignore` covering `.venv/`, `node_modules/`, `dist/`, database files, caches and vendored skills; `CLAUDE.md` files of at most 150 lines that link to `docs/` rather than repeating them; and a short "working with Claude Code" note.
  - Given the check script, When a `CLAUDE.md` exceeds 150 lines, Then it fails and names the file.
  - Given the `.claudeignore`, When it is checked, Then each listed heavy folder is matched.

### FR7. First impression and design (#16, #17, #18)
Source: mentor #16-#18; Q5 = A; project.md Mandated (/impeccable critique first); code-quality-assessment.md M10, TD15.

- **FR7.1** An `/impeccable` critique of the current chat UI shall be run and saved to `docs/design/` before any UI file changes.
  - Given the UI unit starts, When its first UI change is made, Then a dated critique file already exists in `docs/design/`.
- **FR7.2** A design research note shall compare 3-5 reference support-chat interfaces and record the decisions taken from them (layout, first screen, typography, colour, operator tools).
- **FR7.3** The first screen shall show the customer view by default: chat, welcome and suggestion chips, with no operator tools (Database, Reset, MCP status, inspector). Operator tools appear only in operator mode (FR8.1).
  - Given operator mode is off, When the app loads, Then no operator control is rendered or reachable by keyboard.
  - Given operator mode is on and a valid operator token is set, When the app loads, Then the operator controls are available.
- **FR7.4** The chosen typeface shall actually load (self-hosted or imported), with a defined fallback stack.
  - Given the built app, When the first screen renders, Then the computed font family of body text is the chosen face.
- **FR7.5** The first screen and chat flow shall be usable by keyboard alone and meet WCAG 2.1 AA contrast (NFR3), checked by automated tests.
  - Given the first screen, When an automated accessibility check runs, Then it reports no contrast or labelling violations.
  - Given keyboard-only input, When a customer picks an account, sends a message and reads the reply, Then every step is reachable with visible focus.

### FR8. Protect operator endpoints (#21)
Source: mentor #21; Q6 = A; code-quality-assessment.md Security Observations, TD3.

- **FR8.1** Operator endpoints (reset, tool console `/api/call`, gateway controls, race and scenario demos, database viewer) shall be disabled unless operator mode is enabled, and shall require a valid operator token when enabled.
  - Given operator mode is off, When any operator endpoint is called, Then it returns 404.
  - Given operator mode is on, When an operator endpoint is called without a token or with a wrong token, Then it returns 401 and the attempt is logged without the token value.
  - Given operator mode is on, When it is called with the correct token, Then it works as today.
- **FR8.2** The public nginx proxy configuration shall not forward operator endpoints.
  - Given the production proxy config, When `/api/reset` is requested through it, Then the proxy returns 404 without reaching the backend.
- **FR8.3** The demo customer sign-in (picking an account) shall be documented as a known limit of the demo in the production-readiness doc (FR9.3).

### FR9. Hand-off documentation and deployment plan (#19, #20, #21)
Source: mentor #19-#21; Practices Q9 = A; code-quality-assessment.md M11-M13, TD13.

- **FR9.1** Hand-off docs shall cover: setup from a clean machine, architecture overview, every API endpoint (request, response, errors), troubleshooting (at least the 5 most likely start-up failures), and an operations guide (reset, kb-sync, operator mode, logs). Stale guides (SETUP.md, RAG_SETUP.md, AGENT_SETUP.md) are removed or merged.
  - Given `docs/api-contract.md`, When the contract check runs, Then every route registered in the FastAPI app is documented (today 8 are missing).
- **FR9.2** A cloud deployment plan in `docs/` shall name the target platform and services, the environment matrix, secrets handling, database migration and knowledge-base sync steps, MCP server hosting (they are stdio child processes, so serverless functions don't fit), rollback, a smoke check against `/health/ready`, and a cost estimate. No live deploy.
- **FR9.3** A production-readiness document shall list what separates this from a proof of concept, with each item's status and the requirement or test that proves it (for example operator auth FR8, health checks FR5.2, pinned dependencies FR11.4, coverage FR11.3), and the known limits that remain (demo sign-in, single replica).
- **FR9.4** A docs-path check shall fail when any doc refers to a file or folder that doesn't exist.
  - Given a doc that names `ui/app.py`, When the check runs, Then it fails and names the doc and the missing path.

### FR10. Process evidence (#9, #10, #11, #12, #13)
Source: mentor #9-#13; Q4 = A.

- **FR10.1** A vision and problem statement shall state who the product is for, the problem it solves, what success looks like (measurable), and what is out of scope.
- **FR10.2** A research note shall record (a) how 2-3 comparable open-source support-bot or agent projects lay out frontend, backend, agents and infrastructure, and the pattern chosen here; and (b) 3-5 competing support-chatbot products compared on core features, grounding, escalation and pricing model.
- **FR10.3** A "how we build" doc shall explain the AI-DLC workflow in this repo: where plans, approvals and reviews live (`aidlc/`), where generated code goes (`support-agent/`), and how a change is reviewed and gated before it reaches `main`.
- **FR10.4** A mentor-issue checklist (`docs/mentor-issues-checklist.md`) shall map each of the 26 issues to its requirement, the change made, and the test or verification step that proves it, and be updated as each unit finishes.
  - Given the checklist, When the docs check runs, Then it lists all 26 issues and every "test" entry names an existing test or a recorded verification file.

### FR11. Quality gates and reproducible builds (#11, #21, #22)
Source: team-practices.md (Testing Posture, Code Style, Way of Working); Practices Q5-Q8, Q10.

- **FR11.1** A local check script, run by a pre-commit/pre-push git hook, shall run backend tests, frontend typecheck, build and tests, lint and format checks, the structure checks (FR1.1, FR1.2, FR6.4, FR9.4) and coverage, and block the merge on any failure. GitHub CI re-runs it after each push.
  - Given a failing test, When a commit to `main` is attempted, Then the hook stops it and names the failing step.
- **FR11.2** Ruff (Python) and ESLint + Prettier (TypeScript) shall be configured and run by the check script; they block once the existing code is cleaned up, and report only until then.
- **FR11.3** Line coverage on new and changed code shall be at least 80% (NFR1), measured with pytest-cov and Vitest coverage.
- **FR11.4** Python dependencies shall be pinned in a lock file and the frontend `package-lock.json` committed; `httpx` (used but undeclared) is declared.
  - Given a clean checkout, When dependencies are installed from the lock files, Then the installed versions match the lock files exactly.
- **FR11.5** Vitest and React Testing Library shall be set up so frontend behaviour is built test-first.
- **FR11.6** An end-to-end skeleton check shall start the app with `docker compose up`, send a scripted chat question, and pass only when the reply is a grounded policy answer. This is the proof for the first unit (walking skeleton).
  - Given the app is up, When the skeleton check asks a policy question, Then the reply is approved by the checker and cites a stored passage.
  - Given an MCP server is down, When the skeleton check runs, Then it fails and says which server.

## Non-Functional Requirements

- **NFR1 Test coverage**: at least 80% line coverage on new and changed code, backend and frontend, enforced by the local check script and re-checked in CI.
- **NFR2 File size**: hand-written source files at most 350 lines; frontend page and component files at most 200 lines (FR1.2).
- **NFR3 Accessibility**: the first screen and chat flow meet WCAG 2.1 AA: text contrast at least 4.5:1 (3:1 for large text and UI components), every control keyboard-operable with visible focus, every input labelled.
- **NFR4 Health reporting**: `/health/ready` answers within 2 seconds and returns 503 whenever any of the five expected MCP servers or the database is unavailable.
- **NFR5 Operator security**: the operator token is read only from the environment, is at least 32 characters (start-up refuses a shorter one when operator mode is on), is compared in constant time, and never appears in logs or responses.
- **NFR6 Context bounds**: the payload sent to the LLM stays within the configured budget (default 28,000 characters); the in-memory history holds at most 50 messages per session.
- **NFR7 Reproducibility**: the full check passes from a clean checkout using only the committed lock files and documented prerequisites.
- **NFR8 Start-up time**: from `docker compose up` with images already built, the backend reports ready within 3 minutes on the reference laptop (first run, including ingest).
- **NFR9 Observability**: every start-up failure, health change, operator action and swallowed-today exception produces a log line with component, event and error.

## Constraints

- The Triage → Policy → Checker flow and every MCP tool's inputs and outputs stay as they are; any change needs the person's approval first (project.md Mandated).
- TDD for every behaviour change; systematic debugging for every bug; /impeccable critique before any UI change (project.md Mandated).
- Stack stays Python (FastAPI) backend, React + TypeScript + Vite frontend, PostgreSQL + pgvector (technology-stack.md).
- Trunk-based on `main`, squash-merge per unit, no pull requests; the local check script is the merge gate (team-practices.md).
- No cloud deployment in this work (Operation phase skipped).

## Assumptions

- First-run ingest when the knowledge base is empty is part of initialising a new database (FR3.1), not a sync, so it doesn't conflict with "start-up leaves the knowledge base alone" (Q9). Reason: a fresh install has nothing to answer from otherwise.
- The end-to-end skeleton check (FR11.6) needs a reachable LLM endpoint; locally it uses the configured provider from `.env`. In CI it runs only when a provider key is available, otherwise it is skipped with a visible notice. Reason: no credentials are committed.
- Issues #1-#5 are treated as resolved in code and closed by guards (FR1), per Q1; no further restructure.
- The demo stays single-replica; FR6.3 rebuilds sessions from `chat_turns` but doesn't add a shared session store (Q7).
- Issues #24-#26 are closed by the person's move to a paid Claude plan (Q8); FR6.4 adds the token-saving repo hygiene the person chose (Q10).
- The inspector field mismatch (FR5.4) is fixed on the frontend side to match what the backend already sends, so no MCP tool output changes.

## Out of Scope

- Live cloud deployment, infrastructure as code that is applied, observability stack, incident runbooks (Operation phase skipped; the written plan FR9.2 covers issue #20).
- Real customer and operator accounts or sign-in (Q6 chose an operator token).
- A shared external session store for multiple replicas (Q7).
- Full market-research study (positioning, pricing, market size) (Q4).
- Changes to business rules (return window, refund limit, ticket and email limits).
- Removing the vendored third-party skills (Q10 chose hygiene only).
- Any change to the Triage → Policy → Checker flow or MCP tool inputs and outputs.

## Open Questions

- Which Python lock tool (uv or pip-tools) and which diff-coverage tool: decided in the quality-gates unit's design.
- When lint switches from report-only to blocking: decided when the clean-up unit is planned.
- Which typeface and palette: decided from the /impeccable critique and design research note (FR7.1, FR7.2).
- The exact task runner (`make` or `just`), given the person works on Windows: decided in the start-up unit's design.

## Mentor Issue Checklist

The working copy of this checklist moves to `docs/mentor-issues-checklist.md` (FR10.4) and is updated as each unit finishes. "Proof" names the test or verification step planned now; Construction fills in the final test names.

| # | Mentor issue | Requirement | Planned change | Proof |
|---|---|---|---|---|
| 1 | FE and BE not separated | FR1.1, FR1.4 | Architecture test guarding the existing split | Architecture test (no cross imports, no backend HTML) |
| 2 | Single large file | FR1.2 | File-size check in the local check script | File-size check test with a 351-line fixture |
| 3 | All-Python UI | FR1.1, FR1.3 | Guard the React/TS frontend; make typecheck real | Typecheck fails on a planted type error; clean build passes |
| 4 | No component hierarchy | FR1.4 | Component tests and "fetch only in api/hooks" rule | Vitest page-render test + architecture test |
| 5 | Oversized page files | FR1.2 | 200-line limit for pages and components | File-size check test with a 201-line component fixture |
| 6 | One root launch script | FR3.1, FR3.2 | Compose init services + task runner | Clean `docker compose up` reaches ready; runner `check` exits 0 |
| 7 | Non-standard folder structure | FR2.1, FR2.2, FR10.2 | Root README folder map, CI at root, researched pattern | Docs-path check; CI runs from root |
| 8 | Author couldn't find FE code | FR2.1, FR9.1 | README folder map; stale guides removed | Docs-path check names `frontend/src/` and finds no stale paths |
| 9 | No brainstorming or planning | FR10.3 | AI-DLC record and "how we build" doc | Verification step: record links in checklist |
| 10 | Vision not settled | FR10.1 | Vision and problem statement | Verification step: doc reviewed at gate |
| 11 | AI code not corrected | FR10.3, FR11.1, FR11.2 | Reviews per stage, lint, merge gate | Hook blocks a failing commit (test) |
| 12 | Unclear where code ends up | FR2.1, FR10.3 | Folder map + "how we build" doc | Docs-path check |
| 13 | No research on structure or competitors | FR10.2 | Research note | Verification step: note reviewed at gate |
| 14 | No context management | FR6.1, FR6.2, FR6.3 | Bounded history, richer summary, session rebuild | Context-manager tests (60-turn bound, summary facts, restart rebuild) |
| 15 | No AIDLC / control hub | FR6.4, FR10.3 | AI-DLC adopted; lean assistant context | CLAUDE.md line-limit check; AI-DLC record |
| 16 | Bad first screen (sidebar) | FR7.3 | Customer view first; operator tools behind operator mode | Vitest: no operator control rendered when mode is off |
| 17 | No design research | FR7.1, FR7.2 | Critique + research note | Verification step: dated files in `docs/design/` |
| 18 | Visible layer neglected | FR7.4, FR7.5 | Typography fixed; accessibility tests | Automated a11y and font tests |
| 19 | Thin docs | FR9.1, FR9.4 | Hand-off docs, contract check | API-contract check covers every route; docs-path check |
| 20 | No cloud deploy plan | FR9.2 | Written deployment plan | Verification step: plan reviewed at gate |
| 21 | POC level | FR8, FR9.3, FR11 | Operator auth, readiness doc, quality gates | Operator-auth tests (404/401/200); proxy config test |
| 22 | Unstable features | FR5.1-FR5.5 | Path fix, visible start-up failure, honest readiness, field fix, logged errors | Start-up and readiness tests; Knowledge-tab test; skeleton check |
| 23 | Vector DB after file removal unverified | FR4.1-FR4.3 | Explicit kb-sync; Reset never prunes | End-to-end test: remove files → Reset → grounded answer; sync removes deleted policy |
| 24 | Free AI tools limit work | (closed) | Person moved to a paid Claude plan (Q8) | Verification step: recorded decision Q8 |
| 25 | Work stalled when credits ran out | (closed), FR6.4 | Paid plan; lean context to save tokens | CLAUDE.md line-limit check |
| 26 | Coding tool didn't fit AIDLC | (closed), FR10.3 | AI-DLC running in Claude Code | Verification step: this AI-DLC record |

## Upstream Inputs Used

- `aidlc/spaces/default/codekb/FDE_new/business-overview.md`: product, actors, business rules.
- `aidlc/spaces/default/codekb/FDE_new/architecture.md`: components, data flow, start-up path, interaction diagrams.
- `aidlc/spaces/default/codekb/FDE_new/code-structure.md`: folder layout and file sizes.
- `aidlc/spaces/default/codekb/FDE_new/code-quality-assessment.md`: mentor evidence table (M1-M16), technical debt register (TD1-TD15).
- `aidlc/spaces/default/intents/261204-mentor-fixes/inception/practices-discovery/team-practices.md`: TDD, coverage, merge gate, walking skeleton, code style.
- `requirements-analysis-questions.md`: answers Q1-Q10.
