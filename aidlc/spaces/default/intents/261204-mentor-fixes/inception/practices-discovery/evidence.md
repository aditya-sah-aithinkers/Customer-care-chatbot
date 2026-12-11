# Practices Discovery Evidence

Lead: aidlc-pipeline-deploy-agent (draft in Step 2, integration in Step 5). Collaborators: off (no support contributions; the lead draft stood as the practices and the interview resolved them). Project type: brownfield. Active space: default; `memory/team.md` and `memory/project.md` had no affirmed content, so `memory/org.md` supplied the suggested defaults where the code was silent. Interview: `practices-discovery-questions.md`, 10 questions answered.

## Sources Inspected

### Upstream code knowledge (`aidlc/spaces/default/codekb/FDE_new/`)

| Artifact | Used for |
|---|---|
| code-structure | Repository layout; app code lives one level down in `support-agent/`, which carries its own `.github/` and `.gitignore` |
| technology-stack | Python 3.11 / FastAPI / pytest; React 18 + TS strict + Vite + Tailwind; no frontend test runner or linter; GitHub Actions CI; Docker Compose + nginx |
| dependencies | Runtime dependencies (Postgres+pgvector needed by most tests, LLM endpoint, fastembed download); unpinned Python deps |
| code-quality-assessment | No lint/format/coverage tooling (TD14); typecheck script checks nothing (TD5); no lockfiles (TD5, TD9); CI has no lint, coverage, scan or deploy; mentor-issue status M1-M16; vector-DB removal test weakness (TD6) |
| architecture | Existing end-to-end path browser -> FastAPI -> Triage/Policy/Checker -> MCP stdio servers -> Postgres; modular monolith; used for the walking-skeleton stance |
| business-overview | Demo shop context; human-review boundaries (refund rules, escalation); no production users |

### Repository and configuration

- **Git**: `FDE_new/` is a git repo on `main` with one commit `6ec0247`; no other branches, no remote (`git remote -v` empty). No history, so branching strategy and cadence cannot be inferred; org default (trunk-based, squash, `main`) used.
- **`support-agent/.github/workflows/ci.yml`**: triggers on push to `main` and on pull requests; `backend` job runs `pip install -r backend/requirements.txt` and `pytest -q` against a `pgvector/pgvector:pg16` service; `frontend` job runs `npm install`, `npm run typecheck`, `npm run build` on Node 22. No lint, coverage, security scan, image build or deploy job. Because the repo root is now `FDE_new/`, GitHub will not read a workflow under `support-agent/.github/`; it would have to move to `FDE_new/.github/workflows/` with `working-directory` paths prefixed by `support-agent/`.
- **`support-agent/backend/pyproject.toml`**: pytest config only (`testpaths = ["tests"]`, `-q`); no Ruff/Black/coverage config.
- **`support-agent/frontend/package.json`**: scripts `dev`, `build` (`tsc -b && vite build`), `typecheck` (`tsc --noEmit`), `preview`; no test, lint or format scripts; no lockfile. `tsconfig.json` has `"files": []` with references only, confirming TD5.
- **`support-agent/docker-compose.yml`** and `infra/`: db (pgvector), backend, frontend (nginx) services; no seed/migrate/ingest step. Local-only deployment target.
- **`support-agent/docs/deployment.md`**: outline of a possible cloud deployment (Cloud Run/ECS, managed pgvector, secrets list, probes); no IaC or pipeline.
- **`support-agent/CLAUDE.md`, `AGENTS.md`, `.claude/rules/{backend,frontend,rag-and-safety}.md`**: existing team conventions carried into Code Style and Way of Working (FE/BE separation, contract first, file-size discipline, ContextManager for history, RAG reads only `kb_chunks`, keep `test_retrieval_works_after_source_files_removed` passing, human review before changing refund behaviour, migrations, tool permissions or customer-data handling).
- **Workspace `.gitignore`**: ignores `.env`, `*.db`, `.venv/`, `node_modules/`, `dist/`, `coverage/` plus the AI-DLC block. Not opened: `.env`, `.venv`, `node_modules`, `shop.db`.
- **Knowledge**: `.claude/knowledge/aidlc-pipeline-deploy-agent/{branching-strategies,cicd-patterns,deployment-strategies}.md`, `.claude/knowledge/aidlc-shared/{rules-reading,brownfield,verification,ai-dlc-principles,adding-a-repo}.md`. No space-level team knowledge exists.

### Human-stated rules (from the dispatch brief / initial description)

TDD via the superpowers skill during Code Generation; systematic debugging for any bug; `/impeccable` critique before changing the chat UI; ask before changing the Triage -> Policy -> Checker flow or any MCP tool's inputs/outputs; keep an issue -> change -> test checklist; all work follows AI-DLC; no cloud deployment yet (Operation skipped). These became the first seven `## Mandated` items in `discovered-rules.md` and set `Methodology: tdd`; the interview added three more (see Interview Decisions).

## Lead Draft Inferences (Step 2)

| Practice | Inference | Basis |
|---|---|---|
| Integration branch | `main` | Only branch; CI triggers on `main`; org default |
| Merge style | squash per Bolt | Org default; no history to contradict it |
| Walking skeleton | First Unit restores a verified working end-to-end path | architecture shows the path exists; code-quality-assessment M6/M14 shows it is broken or hard to start (BACKEND_ROOT, no DB init in Compose) |
| Testing methodology | tdd | Human-stated rule; strong backend suite supports it |
| Coverage | report-only drafted | No tooling today; `classic` scope sets no new-test floor |
| Deployment | local only; cloud plan as documentation | Human said Operation is skipped; deployment.md is an outline |
| Code style | Ruff; ESLint + Prettier | No config today; language-standard choices; org.md defers to project config |

## Interview Decisions (Step 4)

| Q | Topic | Decision | Change from draft |
|---|---|---|---|
| Q1 | Merge style | Squash-merge each unit branch into `main` | Confirmed |
| Q2 | Remote and PRs | Push to GitHub, commit straight to `main`, no PRs; CI after push, non-blocking | New: no PR gate |
| Q3 | CI location | Move workflow to `FDE_new/.github/workflows/`, jobs run in `support-agent/` | Confirmed |
| Q4 | Walking skeleton | Yes; first unit restores the end-to-end path, proven by `docker compose up` + a scripted chat question returning a grounded policy answer | Confirmed; proof command settled |
| Q5 | Frontend tests | Add Vitest + React Testing Library; UI built test-first | Confirmed |
| Q6 | Coverage | Enforce 80% line coverage on new and changed code | Stricter than draft (was report-only) |
| Q7 | Lint/format | Ruff (Python), ESLint + Prettier (TS); blocking once existing code is cleaned up | Confirmed |
| Q8 | Dependency pinning | Python lock file (uv or pip-tools); commit `package-lock.json` | Confirmed |
| Q9 | Mentor issue 20 | Closed by a written cloud deployment plan in `docs/`, no live deploy | Confirmed |
| Q10 | Gatekeeping conflict | Q2 (non-blocking CI, no PRs) conflicted with Q6/Q7 (blocking floors). Resolved: local checks (pre-commit/pre-push hook plus a script) block before every squash-merge into `main`; GitHub CI re-runs them after push as a safety net | Conflict resolved |

Hard constraints added to `discovered-rules.md` from the interview: run the local check script before every squash-merge into `main` (Q10); keep 80% line coverage on new and changed code (Q6); prove the first unit end to end before later units (Q4).

## Remaining Uncertainty

1. **Scope mismatch** - the initial description asked for the `feature` scope, but `aidlc-state.md` records `Scope: classic`. Q6 adopted the 80% coverage floor `feature` would have required, so the testing outcome is the same, but the recorded scope itself was not changed here; the orchestrator should confirm it with the person if it matters for later stages.
2. **Construction checkpoints** - not asked in the interview. The person's request to stop at every approval gate suggests "review each checkpoint" (gated); the choice is offered at Construction entry after the skeleton is approved, per org.md.
3. **Python lock tool** - Q8 left the choice between uv and pip-tools open; to be settled when the first unit adds the lock file.
4. **Lint blocking date** - "once the existing code is cleaned up" has no fixed unit; delivery planning should place the cleanup so lint becomes blocking at a known point.
5. **Coverage measurement on changed code** - "new and changed code" needs a diff-coverage tool (for example `diff-cover` on top of `pytest-cov`/Vitest coverage); the exact tool is not yet chosen.
6. **Scripted chat check** - the grounded-answer check needs a reachable LLM endpoint (dependencies); how it runs without network access or credentials, if at all, is not settled.
