# Units of Work: Mentor Fixes

Source: `inception/requirements-analysis/requirements.md` (FR1-FR11, NFR1-NFR9), the code knowledge base (`aidlc/spaces/default/codekb/FDE_new/`), and the answers in `units-generation-questions.md` (Q1-Q4). Domain Design was skipped in this plan, so units are cut by concern over the existing components rather than from a component catalogue.

**Deployment model (all units):** the app stays one Docker Compose deployment from `support-agent/` (Postgres + pgvector, FastAPI backend that spawns five MCP stdio servers, nginx-served React frontend). Units are slices of change to that one deployment, not separately deployed services. Every unit is merged into `main` by squash-merge after the local check passes (from u2 on).

**Fixed boundaries for every unit:** no change to the Triage → Policy → Checker flow and no change to any MCP tool's inputs or outputs without the person's approval first.

## Unit Index

| Unit ID | Directory | Kind | Complexity | Deployment | Mentor issues closed |
|---|---|---|---|---|---|
| U1 | u1-walking-skeleton | service | M | shared (Compose) | #6 (part), #22 (part) |
| U2 | u2-quality-gates | packaging | L | shared (repo tooling + CI) | #1-#5, #7 (part), #11 (part), #15 (part), #25 (part) |
| U3 | u3-knowledge-base | service | M | embedded (backend RAG + scripts) | #23, #22 (part) |
| U4 | u4-context-and-resilience | service | M | embedded (backend agent + API) | #14, #22 (part) |
| U5 | u5-operator-security | service | M | embedded (backend API + nginx) | #21 (part) |
| U6 | u6-chat-ui | ui | L | embedded (frontend) | #4 (part), #16, #17, #18, #22 (part) |
| U7 | u7-handoff-docs | spec | L | shared (repo docs) | #7-#13, #19, #20, #21 (part), #24-#26 (recorded) |

## U1. u1-walking-skeleton (service)

**Description:** Restore the working end-to-end path and prove it: `docker compose up` brings up a working system and a scripted chat question gets a grounded policy answer. This is the walking skeleton (team.md): it is built, verified and approved by the person before any later unit starts.

**Responsibilities:**
- Fix the backend root path so the web app finds `servers.json` and starts all five MCP servers, locally and in the Docker image (FR5.1).
- Mark an MCP server that fails to start as down with its error; `/health/ready` returns 503 naming any missing server or an unreachable database, and answers within 2 s (FR5.2, NFR4).
- Add one-shot Compose init services: migrations, seed, and policy ingest only when `kb_chunks` is empty; all idempotent; backend waits for them (FR3.1, NFR8).
- Add the scripted end-to-end skeleton check: asks a policy question through the chat API, passes only on a checker-approved reply that cites a stored passage, fails naming a down MCP server (FR11.6).

**Boundaries:** touches `backend/app/config.py`, start-up/lifespan wiring, the health route, `docker-compose.yml`, the backend Dockerfile, and a new `scripts/`-level check. Does not change agents, MCP tools or the frontend.

**Implementation notes:** systematic debugging first for the path bug (reproduce with a failing test). The skeleton check needs a real LLM key from `.env`; it is the human-authorised Construction verification command for this intent. Ingest-on-empty is the only knowledge-base write at start-up (requirements Assumptions).

## U2. u2-quality-gates (packaging)

**Description:** The gates that keep every fix fixed: a local check script wired to a git hook, linters, lock files, frontend test tooling, the structural guards for issues #1-#5, the task runner, and CI at the repo root.

**Responsibilities:**
- Local check script + pre-commit/pre-push hook that works on Windows (Git Bash) and Linux; blocks on failure; CI at `.github/workflows/` re-runs it on push to `main` (FR11.1, FR2.2).
- Ruff for Python, ESLint + Prettier for TypeScript; report-only until clean-up, then blocking (FR11.2).
- 80% coverage on new and changed code via pytest-cov and Vitest coverage with a diff-coverage step (FR11.3, NFR1).
- Python lock file and committed `package-lock.json`; declare `httpx` (FR11.4, NFR7).
- Vitest + React Testing Library set up (FR11.5).
- `npm run typecheck` checks `src/`; add the missing `vite-env.d.ts` (FR1.3).
- Architecture test: no frontend↔backend imports, no backend HTML routes, `fetch` only in `src/api/` and `src/hooks/` (FR1.1, FR1.4 rule part).
- File-size check: 350 lines per source file, 200 per page/component (FR1.2, NFR2).
- `.claudeignore` and a `CLAUDE.md` line-limit check (150 lines) (FR6.4).
- Docs-path check: every path named in docs exists (FR9.4).
- Task runner with `dev`, `test`, `check`, `reset`, `kb-sync` targets (`kb-sync` wired to U3's command once it exists; until then it reports "not available yet") (FR3.2).

**Boundaries:** tooling, config and test files only; no behaviour change to the app. Existing code is cleaned up only as far as needed to make the checks run.

**Implementation notes:** lint switches to blocking within this unit once the existing code is clean (Open Question in requirements, decided in Functional Design). Task runner choice (`make` vs `just`, Windows) decided in Functional Design.

## U3. u3-knowledge-base (service)

**Description:** Make the stored knowledge base the source of truth, changed only by an explicit sync (Q3, Q9).

**Responsibilities:**
- Ingest without the prune option never deletes chunks (FR4.1).
- `kb-sync` command: add new files, re-index changed ones, remove chunks of deleted ones; refuses to empty the KB when the folder is empty or missing unless confirmed; reports added / re-indexed / removed / skipped and names unreadable files (FR4.2, FR4.3).
- Reset runs its scripts from the backend folder, restores shop data only, leaves the KB untouched, and reports success or the failing step (FR5.3).
- Strengthen `test_retrieval_works_after_source_files_removed` into an end-to-end test that really removes the files, runs Reset and checks an agent answer; plus the after-sync test (FR4.1, FR4.2).
- Run `rag/eval_retrieval.py --verbose` for the retrieval change.

**Boundaries:** `rag/ingest.py`, the reset path, the task-runner target. The `knowledge` MCP server's tool inputs and outputs do not change.

## U4. u4-context-and-resilience (service)

**Description:** Context management for the agents and the end of silent failures.

**Responsibilities:**
- Bound the Policy agent's in-memory history to 50 messages, keeping tool-call/result pairs together, folding older turns into the summary; truncate oversized tool results with a marker within the payload budget (FR6.1, NFR6).
- Rolling summary keeps order IDs, amounts, refund and store-credit outcomes and ticket numbers (FR6.2).
- Rebuild a session from `chat_turns` after a backend restart; unknown or expired session id returns a clear "session not found" error (FR6.3).
- Log every exception that is swallowed today (session store, observer events, tool console, orchestrator) with component, event and error (FR5.5, NFR9).

**Boundaries:** `agent/context_manager.py`, `agent/policy_agent.py` internals, the session store and the chat route's error response. The Triage → Policy → Checker sequence and MCP tool I/O are unchanged; the new "session not found" response is added to `docs/api-contract.md` and `schemas.py` first (contract first).

## U5. u5-operator-security (service)

**Description:** Operator endpoints are off unless operator mode is on, and need a token when on (Q6).

**Responsibilities:**
- Operator mode setting and operator token from the environment; start-up refuses a token shorter than 32 characters when operator mode is on (NFR5).
- Operator endpoints (reset, `/api/call`, gateway controls, race and scenario demos, database viewer) return 404 when operator mode is off, 401 without a valid token (logged without the token, constant-time compare), and work as today with it (FR8.1).
- `GET /api/operator/status` tells the UI whether operator mode is enabled (Q4); it reveals nothing else.
- Production nginx config does not forward operator endpoints (FR8.2).

**Boundaries:** backend API dependencies/middleware, settings, nginx config, contract doc. MCP tool schemas are unchanged; `/api/call` keeps its request and response shape and only gains the token header requirement.

## U6. u6-chat-ui (ui)

**Description:** The visible layer: a researched, customer-first first screen with operator tools behind operator mode, proven by component and accessibility tests.

**Responsibilities:**
- Run the `/impeccable` critique of the current chat UI and save it to `docs/design/` before any UI file changes (FR7.1).
- Design research note: 3-5 reference support-chat interfaces and the decisions taken from them (FR7.2).
- Customer view by default: chat, welcome and suggestion chips; Database, Reset, MCP status and inspector appear only when `GET /api/operator/status` says operator mode is on and the operator has entered a token (kept in session storage, sent as a header) (FR7.3).
- Load the chosen typeface with a fallback stack (FR7.4).
- Keyboard-only use and WCAG 2.1 AA contrast and labels, checked by automated tests (FR7.5, NFR3).
- Page → components → hooks/api hierarchy proved by component tests (FR1.4).
- Knowledge tab shows `text` and `similarity` from the backend; missing score shows "n/a" (FR5.4).

**Boundaries:** `support-agent/frontend/` only, plus `docs/design/`. Built test-first with Vitest + RTL.

## U7. u7-handoff-docs (spec)

**Description:** The written evidence and hand-off material that closes the process and documentation issues; written last so it describes the finished system.

**Responsibilities:**
- Root `README.md` with a folder map that cites the chosen layout pattern (FR2.1).
- Hand-off docs: setup from a clean machine, architecture overview, troubleshooting (5 start-up failures), operations guide (reset, kb-sync, operator mode, logs); stale SETUP/RAG_SETUP/AGENT_SETUP guides removed or merged (FR9.1).
- `docs/api-contract.md` documents every registered route, checked by a contract test (FR9.1).
- Cloud deployment plan with no live deploy (FR9.2).
- Production-readiness doc listing POC-to-production items with status and proof, and known limits including the demo customer picker (FR9.3, FR8.3).
- Vision and problem statement; research note on project structure and 3-5 competitors; "how we build" doc (FR10.1-FR10.3).
- `docs/mentor-issues-checklist.md`: all 26 issues with requirement, change and proof; started in this unit from the requirements checklist and filled with final test names from U1-U6 (FR10.4).

**Boundaries:** documentation and the contract test only.
