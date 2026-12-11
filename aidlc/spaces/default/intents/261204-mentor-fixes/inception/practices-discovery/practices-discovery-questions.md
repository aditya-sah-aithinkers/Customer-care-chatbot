# Practices Discovery Questions

The release engineer's draft (`team-practices.md`, `discovered-rules.md`) settled what the code and your own rules already show: TDD, systematic debugging, the /impeccable critique before UI changes, asking before you touch the Triage → Policy → Checker flow or any MCP tool's inputs and outputs, and the issue → change → test checklist. The questions below cover what the evidence could not settle. The repo has only one commit, so there is no history to go on.

## Q1. [Developer] How should finished work be merged into `main`?
Each unit of work gets its own branch. This sets how that branch lands on `main`.

A. Squash-merge: each unit becomes a single commit on `main` (keeps history linear and easy to read) (Recommended)
B. Merge commit: keep every commit of the unit, plus a merge commit
C. Rebase: replay the unit's commits on top of `main` without a merge commit
X. Other (please specify)

[Answer]: A. Squash-merge

## Q2. [Release engineer] Should the repo be pushed to GitHub, with changes landing through pull requests that CI must pass?
Right now the repo is local only, so CI (`support-agent/.github/workflows/ci.yml`) cannot run anywhere.

A. Yes: push to a GitHub remote; every change goes through a PR and CI must pass before merge (Recommended)
B. Push to GitHub, but commit straight to `main`; CI runs after the push without blocking it
C. Stay local for now; run the same checks locally before each commit
X. Other (please specify)

[Answer]: B. Push to GitHub, commit straight to main; CI runs after the push without blocking it

## Q3. [Release engineer] Where should the CI workflow live?
The git repo now starts at `FDE_new/`, so GitHub will not read a workflow inside `support-agent/.github/`.

A. Move it to `FDE_new/.github/workflows/`, running its jobs inside `support-agent/` (Recommended)
B. Make `support-agent/` its own separate git repository and keep the workflow where it is
X. Other (please specify)

[Answer]: A. Move to FDE_new/.github/workflows/, jobs run inside support-agent/

## Q4. [Developer] Should the first piece of work be a thin end-to-end slice? A walking skeleton is a minimal version that runs the whole way through, built first to prove the pieces connect before the real features go in.
The end-to-end path already exists but is broken: the backend points at the wrong root folder, so the MCP servers probably don't start. The draft makes the first unit restore that path and prove it works.

A. Yes: the first unit restores a working end-to-end path, proven by one command: start the app with `docker compose up`, then send a scripted chat question that must come back with a grounded policy answer (Recommended)
B. Yes, but prove it with the backend test suite only (no full app start)
C. No: no first slice; build the units in planned order
X. Other (please specify)

[Answer]: A. Yes: first unit restores the end-to-end path, proven by docker compose up + a scripted chat question returning a grounded policy answer

## Q5. [Quality engineer] The frontend has no test runner today. Should we add Vitest and React Testing Library so TDD also covers the UI?

A. Yes: add Vitest and React Testing Library; new UI components are built test-first (Recommended)
B. Yes, and also add Playwright for a few end-to-end browser tests
C. No: test only the backend; check the UI by hand
X. Other (please specify)

[Answer]: A. Add Vitest and React Testing Library; new UI components built test-first

## Q6. [Quality engineer] How strict should test coverage be?
Your plan runs on the "classic" base, which sets no coverage floor. You first asked for the "feature" scope, which would require 80% line coverage before merge.

A. Enforce 80% line coverage on new and changed code, checked in CI (matches what "feature" would have required) (Recommended)
B. Enforce 80% line coverage across the whole backend and frontend
C. Report coverage in CI, but don't block a merge on it
X. Other (please specify)

[Answer]: A. Enforce 80% line coverage on new and changed code, checked in CI

## Q7. [Developer] Which lint and format tools, and should failures block a merge?
There is no lint or format config today.

A. Ruff for Python; ESLint + Prettier for TypeScript; failures block a merge once the existing code is cleaned up (Recommended)
B. The same tools, but warnings only (never block)
C. The same tools, blocking from day one (clean everything up in the first unit)
X. Other (please specify)

[Answer]: A. Ruff for Python; ESLint + Prettier for TypeScript; block once existing code is cleaned up

## Q8. [Developer] Should dependencies be pinned, with lockfiles committed?
Right now the Python dependencies aren't pinned and there is no npm lockfile, so two installs can produce different versions.

A. Yes: pin Python dependencies with a lock file (uv or pip-tools) and commit `package-lock.json` (Recommended)
B. Commit the npm lockfile only; leave Python with version ranges
X. Other (please specify)

[Answer]: A. Pin Python dependencies with a lock file and commit package-lock.json

## Q9. [Release engineer] Mentor issue 20 says there is no cloud deployment plan. With deployment out of scope for now, what closes that issue?

A. A written cloud deployment plan in `docs/` (target platform, services, environments, secrets, cost, rollback), with no live deploy (Recommended)
B. The written plan plus a working container build that is deploy-ready (image builds in CI)
C. An actual deploy to a cloud staging environment (that would add the deployment stages back to the plan)
X. Other (please specify)

[Answer]: A. A written cloud deployment plan in docs/, no live deploy

## Q10. [Release engineer] Your answers conflict: what should actually stop a change from reaching `main`?
In Q2 you chose to commit straight to `main`, with CI running after the push and not blocking it. In Q6 and Q7 you chose an 80% coverage floor and lint that "block". Without pull requests, CI can't block anything: by the time it runs, the code is already on `main`.

A. Run the same checks locally before every squash-merge into `main` (a pre-commit/pre-push hook plus a script); CI on GitHub re-runs them after the push as a safety net (Recommended)
B. Switch to pull requests after all, so CI blocks merges on GitHub
C. Keep coverage and lint as warnings only; nothing blocks
X. Other (please specify)

[Answer]: A. Local checks (pre-commit/pre-push hook plus script) block before every squash-merge into main; GitHub CI re-runs them after the push as a safety net
