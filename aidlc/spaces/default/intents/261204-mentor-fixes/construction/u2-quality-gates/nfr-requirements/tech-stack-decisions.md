# Tech Stack Decisions: u2-quality-gates

Sources: `inception/requirements-analysis/requirements.md` (FR1.1-FR1.4, FR2.2, FR3.2, FR6.4, FR9.4, FR11.1-FR11.6, NFR1, NFR2, NFR7; Open Questions on the lock tool, the diff-coverage tool, lint timing and the task runner); `aidlc/spaces/default/codekb/FDE_new/technology-stack.md` (current stack, no lock files, no test runner or linter in the frontend); answers Q1-Q6 in `nfr-requirements-questions.md`; team.md Code Style and Testing Posture. There is no `functional-spec.md` or `rules.md` for this unit: Functional Design did not run for this tooling-only (packaging) unit, and the choices it would have held are settled by Q1-Q6.

The app stack does not change (Python 3.11 / FastAPI, React + TypeScript + Vite, PostgreSQL + pgvector). Everything below is development and CI tooling. New tools are dev-only: none is installed into the runtime Docker image.

## Decisions

| ID | Area | Choice | Rationale |
|---|---|---|---|
| NFR7.9 | Python locking | `uv pip compile --generate-hashes`: `backend/requirements.in` -> `backend/requirements.txt` (runtime), `backend/requirements-dev.in` -> `backend/requirements-dev.txt` (pytest, pytest-cov, ruff, diff-cover, pip-audit). Installs stay plain `pip install --require-hashes -r ...` | Q1. `uv` is already on this machine; the Docker image and CI need no new tool; hashes give exact, tamper-evident installs (NFR7) |
| NFR7.10 | Frontend locking | Committed `package-lock.json`, installed with `npm ci` | Already created in u1; `npm ci` refuses a lock that disagrees with `package.json` |
| NFR7.11 | Task runner | `support-agent/scripts/task.sh <target>` in Bash: `setup`, `dev`, `test`, `check`, `reset`, `kb-sync` (prints "not available yet" and exits non-zero until u3 adds it); unknown target lists the targets and exits non-zero | Q3. Runs in Git Bash on Windows and on Linux CI with nothing to install; `make` and `just` are not installed here |
| NFR7.12 | Check script | `support-agent/scripts/check.sh` with `--fast` and `--full` modes, called by `task.sh check`, the hooks and CI, so all three run the same steps (FR11.1) | One definition of "the check"; CI cannot drift from local |
| NFR1.3 | Git hooks | Tracked `.githooks/pre-commit` (full check when the branch is `main`, `--fast` otherwise) and `.githooks/pre-push` (full check); enabled by `task.sh setup` via `git config core.hooksPath .githooks` | Q5. The squash-merge commit on `main` gets the full gate; branch work stays fast |
| NFR1.4 | Backend coverage | `pytest-cov` writing Cobertura XML (`coverage.xml`), `--cov=app --cov=agent --cov=mcp_server --cov=rag --cov=db` | FR11.3; the XML is what `diff-cover` reads |
| NFR1.5 | Frontend tests and coverage | Vitest + `@vitest/coverage-v8` (Cobertura reporter) + React Testing Library + `@testing-library/jest-dom` + `jsdom` | FR11.5; Vitest shares Vite's config, so no second build setup |
| NFR1.6 | Changed-line coverage | `diff-cover` over both Cobertura reports with `--fail-under=80`, compared with the merge base with `main` on a branch, and with the previous commit (`HEAD~1`) in CI and on `main` | Q2; one tool for both languages; matches the team's "new and changed code" floor |
| NFR1.7 | Python lint and format | Ruff (`ruff check`, `ruff format --check`) configured in `backend/pyproject.toml` | team.md Code Style (Q7 of practices) |
| NFR1.8 | TypeScript lint and format | ESLint 9 flat config with `typescript-eslint` and `eslint-plugin-react-hooks`; Prettier (`prettier --check`) | team.md Code Style |
| NFR1.9 | Lint gate timing | Blocking before this unit merges: safe auto-fixes (`ruff check --fix`, `ruff format`, `eslint --fix`, `prettier --write`) plus hand fixes with no behaviour change, proved by the existing suites staying green | Q4; the units plan put the switch in this unit |
| NFR1.10 | Typecheck | `npm run typecheck` = `tsc -p tsconfig.app.json --noEmit` (checks `src/`), with `src/vite-env.d.ts` kept | FR1.3; today's root `tsc --noEmit` checks nothing |
| NFR2.2 | Structure checks | Python standard-library scripts under `support-agent/scripts/checks/`: architecture (no frontend/backend cross-imports, no backend HTML routes except the built-bundle mount, `fetch` only in `src/api/` and `src/hooks/`), file size (350 / 200 lines, explicit exclusion list), `CLAUDE.md` 150-line limit, docs paths. Each has pytest tests with passing and failing fixtures | FR1.1, FR1.2, FR1.4, FR6.4, FR9.4; no new dependency, and pytest already runs on the host and in CI |
| NFR7.13 | Dependency audits | `pip-audit` (dev lock) and `npm audit --omit=dev`, in CI, report-only | Q6 |
| NFR7.14 | CI | One workflow at `.github/workflows/ci.yml`, triggered on push to `main`, jobs with `working-directory: support-agent`, a `pgvector/pgvector:pg16` service for the backend tests, running `scripts/check.sh --full`; the skeleton check runs only when the LLM key secret exists. `support-agent/.github/workflows/ci.yml` is deleted | FR2.2, FR11.1, FR11.6 |

## Rejected

- **`uv` project mode / `uv.lock`** (Q1 B): would add `uv` to the Docker image and CI for no gain over a hashed requirements file.
- **`pip-tools`** (Q1 C): a second tool to install when `uv` is already here.
- **Own diff-coverage script** (Q2 B): more code to test and maintain than `diff-cover`.
- **Whole-project coverage** (Q2 C): measures old code the team has not touched yet and does not match the "new and changed code" rule.
- **`just` / `make`** (Q3 B, C): not installed on this Windows machine; each new clone would need an extra install.
- **npm scripts at the root** (Q3 D): puts a Node manifest at the repo root for Python tasks.
- **Full check on every branch commit** (Q5 B): minutes per commit would push people to `--no-verify`.
- **Blocking audits** (Q6 B): an upstream advisory with no fix yet would stop all work.
