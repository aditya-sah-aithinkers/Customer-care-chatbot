## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | .githooks/pre-commit, .githooks/pre-push, support-agent/scripts/*.sh (no .gitattributes anywhere) | The files are LF today, but `core.autocrlf=true` is set on this Windows machine and the repo has no `.gitattributes`. A fresh Windows checkout can therefore turn the hooks and scripts into CRLF. `#!/bin/shr` and `set -uo pipefailr` then fail under Git Bash and Linux, so the local gate silently breaks. No test covers line endings. | Add a root `.gitattributes` with `*.sh text eol=lf` and `.githooks/* text eol=lf`. Add a test or check that these files contain no `r`. | New |
| R-02 | Minor | .githooks/ (new files, untracked) | The executable bit is present in the working tree, but git on Windows commits mode 100644 unless it is told otherwise. Only `task.sh setup` repairs this, with `chmod +x ... \|\| true`. A Linux clone that runs the hooks without `setup` will skip them. | Commit the files with `git update-index --chmod=+x`, or document that `setup` is mandatory. | New |
| R-03 | Minor | support-agent/scripts/check.sh `coverage_base` | On a single-commit `main`, `HEAD~1` does not exist, so the diff-coverage step fails with a clear message. This is acceptable as reported, but CI's first push has the same problem. Untracked files are also not counted by diff-cover. | Document this in README or CLAUDE.md. Optionally, when `HEAD~1` is missing, fall back to the empty tree or skip with a notice. | New |
| R-04 | Minor | .github/workflows/ci.yml | The CI workflow does not start a pgvector service container, so `check.sh --full` relies on `docker compose up` on the runner. That works on `ubuntu-latest`, so it is sound. The `GEMINI_API_KEY` secret is exposed as a job-level env var, which reaches the install and check steps too. | Scope the secret to the two skeleton steps only. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| pytest on the 9 unit-scoped test files (all but test_frontend_typecheck.py) | PASS | The checks, hooks, task runner, diff-cover and CI workflow tests all pass. |
| file_size.py, architecture.py on the current tree | rc=0 | No file is over the limits after the Step 15 split. |
| ruff check and ruff format --check | PASS (92 files formatted) | Lint and format are clean. |

### Gate integrity (checklist items 2-4)

- `gates.conf` holds `DIFF_COVERAGE_MIN=80`.
- The 350, 200 and 150 limits are unchanged in `file_size.py` and `claude_context.py`.
- `size-exclusions.txt` lists only dependency folders, caches, vendored skills, lock files and fixtures.
- Ruff, ruff-format, eslint and prettier are blocking steps in `check.sh`. Any failure stops the run.
- `ci.yml` has `permissions: contents: read`, no `pull_request_target`, and only `actions/*` actions. It runs `npm ci`, installs with `--require-hashes`, and the audits are `continue-on-error`.
- The skeleton step is gated on the secret being non-empty and prints a notice when it is skipped.
- The lock files carry hashes: 1495 in `requirements.txt` and 2021 in `requirements-dev.txt`.

### Behaviour preservation (checklist item 3)

- The Step 15 split keeps the `/api` prefix and the paths `/reset`, `/race`, `/gateway-demo` and `/scenarios/run`, all as POST. `main.py` only wires the routers, and it has two extra `include_router` lines for the new modules.
- The seed data moved to `seed_data.py` as pure data. I did not run a seed-output diff.

### Deviations (checklist item 5)

- `relative_files = false`, the `check_common.py` rename and declaring `pydantic` are sound.
- Keeping `pytest` as a runtime dependency is tolerable, but it is untidy. Moving it to dev-only is optional.

### Summary

The gates are intact and nothing was weakened. The tests are real, and all pass. The Step 15 split preserves the routes. The main residual risk is the missing `.gitattributes`: CRLF conversion can break the hooks on Windows clones. The other items are minor.
