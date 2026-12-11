# Unit Test Instructions: u7-handoff-docs

## Framework and setup
- The doc checks use pytest in `support-agent/backend/`, with the venv at `support-agent/.venv`.
- `test_docs.py` reads files and `app.routes`. It needs no database or LLM.

## Run this unit's tests (from the workspace root)

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest tests/test_docs.py -q
```

Also run the existing docs-path check named in `scripts/check.sh`.

## Expected coverage
No production code changes, so coverage stays where it is. Each check in `test_docs.py` has a happy path and two failure cases, run against temporary fixture docs.

## Mocking
None. Failure cases use temporary fixture files (`tmp_path`).

## Full check (not unit-scoped)
`COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` and `bash support-agent/scripts/verify.sh`.
