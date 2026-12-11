# NFR Requirements Questions: u2-quality-gates

Functional Design did not run for this unit (it is tooling only), so the choices the units plan left "for Functional Design" are settled here. Each question names the requirement it serves.

## Q1. [Developer] Which tool pins the Python dependencies?

The backend has no lock file today, so installs differ by day (FR11.4, NFR7 reproducibility). `uv` is already installed on this machine; `pip-tools` is not. The Docker image installs with `pip install -r requirements.txt`.

A. `uv pip compile`: keep the direct dependencies in `requirements.in`, generate a hashed `requirements.txt` lock with `uv pip compile --generate-hashes`; Docker, CI and local installs stay `pip install --require-hashes -r requirements.txt`, so only the person regenerating the lock needs `uv` (Recommended)
B. `uv` project mode: dependencies in `pyproject.toml`, `uv.lock`, and `uv sync` everywhere (the Docker image and CI also install `uv`)
C. `pip-tools` (`pip-compile --generate-hashes`), installed into the dev environment
X. Other (please specify)

[Answer]: A

## Q2. [Developer] How is "80% coverage on new and changed code" measured?

The team rule is 80% line coverage on new and changed code (FR11.3, NFR1), measured with pytest-cov and Vitest coverage. Something must compare the coverage report with the lines a change touched.

A. `diff-cover` (a Python dev tool) reads the Cobertura XML from both pytest-cov and Vitest and fails below 80% on lines changed against the merge base with `main` (on a unit branch) or against the previous commit (in CI after a push) (Recommended)
B. A small project script that parses `git diff` and the two coverage reports itself
C. Measure whole-project coverage instead and fail below 80% overall
X. Other (please specify)

[Answer]: A

## Q3. [Developer] Which task runner provides `dev`, `test`, `check`, `reset` and `kb-sync`?

FR3.2 needs one runner documented in the README, working on Windows (Git Bash) and Linux. Neither `make` nor `just` is installed on this machine.

A. A Bash script, `support-agent/scripts/task.sh <target>` (runs in Git Bash and Linux, nothing to install; unknown target lists the targets and exits non-zero) (Recommended)
B. `just` with a `justfile` (needs installing on every machine and in CI)
C. `make` with a `Makefile` (needs installing on Windows)
D. npm scripts in a root `package.json`
X. Other (please specify)

[Answer]: A

## Q4. [Developer] When do Ruff, ESLint and Prettier start blocking the merge?

FR11.2 says lint reports only until the existing code is cleaned up, then blocks. The units plan put the switch inside this unit; the requirements left the timing open.

A. Inside this unit: apply the safe automatic fixes (`ruff check --fix`, `ruff format`, `eslint --fix`, `prettier --write`), fix the rest by hand without changing behaviour (the existing test suite stays green), and make lint blocking before this unit merges (Recommended)
B. Report-only through this unit; switch to blocking in a later unit once the code is cleaned
C. Blocking only for files a change touches; report-only for the rest of the code
X. Other (please specify)

[Answer]: A

## Q5. [Developer] What do the git hooks run?

The full check (FR11.1) includes the backend tests, which need Postgres, so it takes minutes. The team rule is that it runs before every squash-merge into `main` and blocks on failure.

A. pre-commit: the full check when committing on `main` (that is the squash-merge), fast checks (lint, format, typecheck, structure checks, frontend unit tests) on other branches; pre-push: the full check. Hooks live in a tracked `.githooks/` folder, switched on with `git config core.hooksPath .githooks` by a `setup` target (Recommended)
B. The full check on every commit and every push, on every branch
C. Fast checks at pre-commit only; the full check at pre-push only
X. Other (please specify)

[Answer]: A

## Q6. [DevSecOps] Should the checks also look for known-vulnerable dependencies?

Pinning dependencies (FR11.4) makes it possible to check them against published vulnerability lists (`pip-audit` for Python, `npm audit --omit=dev` for the frontend). No requirement asks for this yet; adding it would be a new security requirement for this unit.

A. Yes, report-only: CI runs both audits and shows findings, but they do not block (Recommended)
B. Yes, blocking: a high or critical finding fails the local check and CI
C. No, leave dependency audits out of this work
X. Other (please specify)

[Answer]: A
