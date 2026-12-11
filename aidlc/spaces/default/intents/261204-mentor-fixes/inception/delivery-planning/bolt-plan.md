# Bolt Plan

A **Bolt** is one build pass over one unit of work: its design stages, tests, code and checks, ending in something that runs and is squash-merged into `main` after the local check passes. This plan has 7 Bolts, one per unit (Q2), built one after another (Q3), in a visible-first order after the skeleton and the quality gates (Q1).

Sources: `inception/units-generation/unit-of-work.md`, `unit-of-work-dependency.md`, `unit-of-work-story-map.md`; `inception/requirements-analysis/requirements.md`; team practices (`team.md`: walking skeleton first, TDD, 80% coverage on new and changed code, local check gate); answers in `delivery-planning-questions.md`.

## Sequence

| # | Bolt | Unit | Kind | Mentor issues | Walking skeleton |
|---|---|---|---|---|---|
| 1 | B1 | u1-walking-skeleton | service | #6, #22 | Yes |
| 2 | B2 | u2-quality-gates | packaging | #1-#5, #11, #15 | No |
| 3 | B3 | u5-operator-security | service | #21 | No |
| 4 | B4 | u6-chat-ui | ui | #16-#18, #4, #22 | No |
| 5 | B5 | u3-knowledge-base | service | #23, #22 | No |
| 6 | B6 | u4-context-and-resilience | service | #14, #22 | No |
| 7 | B7 | u7-handoff-docs | spec | #7-#13, #19, #20, #24-#26 | No |

This order respects every edge in `unit-of-work-dependency.md` (u1 → u2 → u5 → u6; u2 → u3, u4; u3, u4, u6 → u7). The engine walks the unit graph itself; this table records the chosen order and why (`risk-and-sequencing-rationale.md`).

## B1. u1-walking-skeleton (walking skeleton)

The **walking skeleton** is the smallest working end-to-end slice: browser/API → FastAPI → Triage → Policy → Checker → MCP servers → Postgres/pgvector, started by `docker compose up`.

- **Proves:** start-up path (backend root, all five MCP servers), Compose database init, honest health reporting, and a grounded policy answer end to end.
- **Definition of Done:**
  - Failing test reproduces the backend-root bug first (systematic debugging), then passes.
  - `docker compose up` from a clean volume reaches `/health/ready` = 200 with all five MCP servers up, with no manual step.
  - `/health/ready` returns 503 naming a server when one MCP server is stopped.
  - Second `docker compose up` adds no duplicate seed rows and does not re-ingest.
  - Skeleton check script asks a policy question and passes only on a checker-approved reply citing a stored passage.
  - Existing backend suite green (`pytest -q`).
- **Confidence hypothesis:** the existing agents and MCP servers work once the start-up path and database init are fixed; no agent-flow or MCP change is needed to get grounded answers.
- **Expected demo:** `docker compose down -v && docker compose up --build`, open the app, ask "What is your return window?", see a grounded answer; then run the skeleton check script and see it pass.
- **Prerequisites:** Docker Desktop running; `support-agent/.env` with an LLM provider key (present on this machine).
- **Checkpoint:** the result is shown to you for approval before B2 starts (team.md, project.md Mandated).
- **Open item from review (Units R-03):** Functional Design confirms the check can read the checker verdict and cited passage from the existing SSE events (`app/api/chat.py` forwards agent events). If a payload change were needed, it is brought to you first.

## B2. u2-quality-gates

- **Definition of Done:** local check script + git hook block a failing commit (proved by test); real typecheck fails on a planted error; lock files committed and `httpx` declared; Vitest + RTL running; architecture, file-size, CLAUDE.md-limit and docs-path checks pass on the current tree and fail on fixtures; coverage gate on changed code; task runner targets work on Windows (Git Bash); CI workflow at `.github/workflows/`; Ruff/ESLint/Prettier configured.
- **Confidence hypothesis:** the gates can run fast enough locally on Windows to be used before every merge, and the current code passes the structure guards for issues #1-#5 without restructuring.
- **Expected demo:** plant a 201-line component and a frontend→backend import; the hook blocks the commit and names both.

## B3. u5-operator-security

- **Definition of Done:** with operator mode off every operator endpoint returns 404; with it on, 401 without or with a wrong token (logged without the token) and 200 with the right one; short token refused at start-up; `GET /api/operator/status` added contract first; nginx test shows `/api/reset` blocked; skeleton check still passes.
- **Confidence hypothesis:** operator endpoints can be locked down without changing `/api/call`'s request/response shape or any MCP tool.
- **Expected demo:** `curl` the reset endpoint in each of the three modes.

## B4. u6-chat-ui

- **Definition of Done:** `/impeccable` critique and design research note saved in `docs/design/` before the first UI change; first screen shows no operator control when operator mode is off (Vitest); operator tools appear after entering a valid token; chosen typeface loads; Knowledge tab shows `text` and score ("n/a" when missing); automated accessibility checks pass (WCAG 2.1 AA contrast, labels, keyboard path); all new components test-first.
- **Contract note (Units R-01):** B4 comes before B6, so B4 writes the "session not found" error shape into `docs/api-contract.md` and `schemas.py` (contract first) and builds the frontend handling against it; B6 implements the backend to match that shape.
- **Confidence hypothesis:** a researched, customer-first first screen fixes the "bad first impression" without changing the chat flow.
- **Expected demo:** load the app as a customer (no sidebar or operator tools), then switch to operator mode with the token.

## B5. u3-knowledge-base

- **Definition of Done:** end-to-end test removes the real policy files, runs Reset, and still gets a grounded answer; `kb-sync` adds a new file's policy and removes a deleted file's policy (tests); empty folder refused without confirmation; sync report counts; Reset reports its failing step; `rag/eval_retrieval.py --verbose` run and recorded; `make kb-sync` (or the chosen runner) works.
- **Confidence hypothesis:** answers come only from `kb_chunks`, and the explicit sync is the only thing that removes knowledge.
- **Expected demo:** delete `backend/knowledge/*`, press Reset, ask a policy question → grounded answer; run `kb-sync` with a file removed → that policy is no longer used.

## B6. u4-context-and-resilience

- **Definition of Done:** 60-turn test holds history at ≤ 50 messages with tool pairs intact; summary test keeps order ID, amount, refund outcome and ticket number; restart test rebuilds a session from `chat_turns`; unknown session returns the B4-defined error shape; every formerly swallowed exception logs component, event and error; payload stays within the budget.
- **Confidence hypothesis:** bounding and summarising context does not lower answer quality (skeleton check and existing scripted-LLM tests still pass).
- **Expected demo:** restart the backend mid-conversation; the follow-up answer still knows the order discussed earlier.

## B7. u7-handoff-docs

- **Definition of Done:** root README folder map; setup, architecture, troubleshooting, operations docs; stale guides removed or merged; API-contract test covers every registered route; cloud deployment plan; production-readiness doc with known limits; vision, research note, "how we build"; `docs/mentor-issues-checklist.md` lists all 26 issues with requirement, change and the real test or verification file from B1-B6; docs-path check passes.
- **Confidence hypothesis:** a new developer (or the mentor) can find the frontend, start the app and trace every issue to its proof using only the docs.
- **Expected demo:** walk through the checklist from issue #1 to #26, opening each proof.

## Construction Settings

- **Iteration:** unit by unit (each unit's design stages, code and tests finish before the next unit starts), serial execution (Q3).
- **Checkpoints:** the walking-skeleton checkpoint after B1 is a human approval (team.md). How later unit completions are approved (each one, or automatically) is offered after the skeleton is approved.
- **Branching:** each Bolt on its own branch from `main`, squash-merged as one commit named by the Bolt (team.md Way of Working).
