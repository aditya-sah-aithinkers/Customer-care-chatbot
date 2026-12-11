# Team-Level Rules

> This team's affirmed practices and corrections. Loaded after `org.md` as
> strict-additive guidance.
> Populated by the practices-discovery affirmation gate. Edit at the gate,
> not directly.

## Way of Working

We work trunk-based on one repository rooted at the workspace (`FDE_new/`), with `main` as the only long-lived branch.

- **Integration branch**: main
- Each unit of work gets its own branch (AI-DLC Construction worktrees branch from `main`) and is squash-merged back into `main` as one commit named by the Bolt slug (Q1).
- We push the repository to GitHub and commit straight to `main`; we do not use pull requests (Q2).
- Local checks are the gate: before every squash-merge into `main` we run the local check script (backend tests, frontend typecheck/build/tests, lint and format checks, coverage on new and changed code), wired into a pre-commit/pre-push hook. A failing check stops the merge (Q10).
- GitHub Actions CI re-runs the same checks after every push to `main` as a safety net; it does not block the push, and a red CI run is fixed next, before new work lands (Q2, Q10).
- A commit we ask for goes on the branch we are on; AI-DLC creates a branch only when we ask or for a Construction Bolt.
- All work in this repository follows AI-DLC.
- Every mentor issue becomes a requirement and is tracked in a checklist that maps issue -> change -> test that proves it is fixed.
- Before a change that spans components or alters customer-visible behaviour, we write the plan and acceptance criteria first (`support-agent/AGENTS.md`).
- We update `support-agent/docs/ai-dlc/work-plan.md` and `architecture.md` when status or boundaries change, and mark work complete only when it is verified (code-quality-assessment records items marked done but not verified).

## Walking Skeleton

The system already has an end-to-end path (browser -> FastAPI -> Triage/Policy/Checker -> MCP servers -> Postgres/pgvector, per architecture), but it is broken today (wrong backend root, so the MCP servers likely do not start; no database initialisation in Compose; code-quality-assessment M6/M14).

- We build a walking skeleton first (Q4): the first unit restores the working end-to-end path and is verified before any later unit starts.
- Proof of the skeleton: start the app with `docker compose up` (from `support-agent/`), then send a scripted chat question that must come back with a grounded policy answer. That script is the end-to-end verification for this work.
- The skeleton result is shown to us for approval before later units begin.

## Testing Posture

- **Methodology**: tdd
- **Methodology evidence**: We require the superpowers test-driven-development skill during Code Generation and systematic debugging (reproduce with a failing test first) for any bug. The backend already has a 10-module pytest suite with scripted-LLM, concurrency and RAG tests (code-quality-assessment); for the frontend we add Vitest and React Testing Library and build new UI components test-first (Q5).
- **Ordering**: For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.
- Coverage: 80% line coverage is enforced on new and changed code (Q6), measured with `pytest-cov` for the backend and Vitest coverage for the frontend, and checked by the local check script before every squash-merge and again in CI.
- Frontend test tooling: Vitest + React Testing Library, added before any frontend behaviour change (Q5).
- Brownfield baseline: before changing code we run the existing backend suite (`pytest -q`, needs Postgres) and the frontend `npm run typecheck` + `npm run build`, and record the result.
- Every mentor issue has at least one test (or, where a test is not meaningful, such as documentation, a recorded verification step) named in the issue -> change -> test checklist.
- Each test file covers the happy path and at least two error or edge cases.
- We keep `tests/test_rag.py::test_retrieval_works_after_source_files_removed` passing and strengthen it so it really removes the source files and checks an agent answer (code-quality-assessment M16/TD6).
- Retrieval changes also run `rag/eval_retrieval.py --verbose` (`support-agent/AGENTS.md`).
- Coverage floors and quality targets are never weakened to make a step pass.

## Guard Policy

<!-- Affirmed by the team. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless project.md or the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

- There is no cloud deployment in this work; the Operation phase is skipped. The deploy target is local: `docker compose up --build` from `support-agent/` and the local dev servers.
- Mentor issue 20 is closed by a written cloud deployment plan in `docs/` (target platform, services, environments, secrets, cost, rollback), with no live deploy (Q9).
- CI: the workflow moves from `support-agent/.github/workflows/ci.yml` to `FDE_new/.github/workflows/`, with its jobs running inside `support-agent/` (`working-directory`) (Q3). It runs on push to `main`.
- When a cloud deployment happens later, the org default applies: deploy on merge to staging, production behind a separate manual approval, every deploy with a rollback step and a smoke check against `/health/ready`.

## Code Style

- Python: **Ruff** for lint and format in `support-agent/backend/`, configured in `pyproject.toml` (Q7).
- TypeScript: **ESLint + Prettier** in `support-agent/frontend/` (Q7).
- Lint and format failures block the squash-merge into `main` (through the local check script) once the existing code has been cleaned up; until then they are reported (Q7, Q10).
- Dependencies are pinned: Python with a lock file (uv or pip-tools) and `package-lock.json` committed for the frontend, so builds are reproducible (Q8; code-quality-assessment TD5/TD9).
- Naming is language-idiomatic: snake_case in Python, camelCase for TS values, PascalCase for React components (matches the current code).
- TypeScript stays in `strict` mode; the `typecheck` script must actually check `src/` (today `tsc --noEmit` on the root `tsconfig.json` checks nothing, TD5).
- Keep files focused (about 50-180 lines for handlers, services and components), strict frontend/backend separation, all API and SSE calls in `src/api/client.ts` and `src/hooks/`, Tailwind classes rather than inline styles, and `backend/app/main.py` as pure wiring (`support-agent/CLAUDE.md`, `.claude/rules/*`).
- Any REST or SSE payload change updates `docs/api-contract.md` and `backend/app/schemas.py` first (contract first).
## Forbidden

<!-- Team-specific forbidden patterns -->

## Mandated

<!-- Team-specific mandates -->

## Corrections

<!-- Self-learning loop appends here. -->
