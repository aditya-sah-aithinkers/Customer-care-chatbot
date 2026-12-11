# Unit Test Instructions: u2-quality-gates

## Framework and setup
- Backend and tooling tests: pytest (configured in `support-agent/backend/pyproject.toml`: `pythonpath = ["."]`, `testpaths = ["tests"]`), run with the project virtualenv `support-agent/.venv` after installing `backend/requirements-dev.txt` (Step 2/3 of the plan).
- The check, hook and task-runner tests call `bash` and `git` as subprocesses in a temporary directory (`tmp_path`); on Windows they run under Git Bash. Each is skipped with a stated reason when `bash` or `git` is missing.
- `test_frontend_typecheck.py` calls `npm run typecheck` in `support-agent/frontend/` and needs `node_modules` (`npm ci`); it is skipped with a reason otherwise.
- Frontend tests: Vitest with jsdom and React Testing Library, configured in `support-agent/frontend/vitest.config.ts`, setup file `src/test/setup.ts`.
- No test in this unit needs Postgres, the LLM or Docker, except the final full check (Step 14), which starts the database itself.

## Run this unit's tests (from the workspace root)

Backend and tooling tests:

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q tests/test_lockfiles.py tests/test_check_architecture.py tests/test_check_file_size.py tests/test_check_claude_context.py tests/test_check_docs_paths.py tests/test_task_runner.py tests/test_git_hooks.py tests/test_frontend_typecheck.py tests/test_diff_coverage.py tests/test_ci_workflow.py
```

Frontend tests:

```bash
cd support-agent/frontend && npx vitest run src/api/client.test.ts src/test/setup.test.tsx
```

Coverage of this unit's checks (a separate command, so a threshold exit stops nothing else):

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q tests/test_lockfiles.py tests/test_check_architecture.py tests/test_check_file_size.py tests/test_check_claude_context.py tests/test_check_docs_paths.py --cov=../scripts/checks --cov-report=term-missing
```

## Expected coverage
- At least 80% line coverage on new and changed code (team.md, NFR1). From this unit on, `check.sh --full` measures it with `diff-cover` over both coverage reports; Build and Test checks it on the full suite. The command above reports the new check modules only.
- Each test file covers the happy path and at least two error or edge cases.

## Mocking and stubbing
- Structure checks: fixture trees written into `tmp_path` (a frontend file importing a backend path, a 351-line module, a 201-line component, a 151-line `CLAUDE.md`, a doc naming a missing path). The checks take the root folder as an argument, so tests never touch the real tree except the one "current tree passes" case per check.
- Git hooks: a temporary git repo with a copy of `.githooks/` and a stub `support-agent/scripts/check.sh` that records its arguments and exits with a chosen code; pushes go to a local bare repo.
- Diff coverage: a temporary git repo with two commits and a fixture Cobertura XML report.
- Frontend: `fetch` replaced with `vi.fn()` / `vi.stubGlobal`; no network.

## Test data
- All fixtures live in `tmp_path`; nothing is written into the working tree except the planted type-error file, which the test always removes in a `finally` block.
- No test touches the demo `shop` database.

## Full check (not unit-scoped)
`bash support-agent/scripts/check.sh --full` runs every gate (lock files, structure checks, lint, format, typecheck, backend tests against `shop_test`, frontend build and tests, both coverage reports and diff coverage). It needs Docker for Postgres. The intent's end-to-end verification command stays `bash support-agent/scripts/verify.sh`.
