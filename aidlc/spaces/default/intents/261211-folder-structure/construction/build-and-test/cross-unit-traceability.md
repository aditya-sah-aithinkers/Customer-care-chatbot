# Cross-Unit Traceability: folder structure refactor

## Verdict

Pass. All 18 requirement IDs are covered; none are uncovered. No Units: everything was built in the single Code Generation step.

## Coverage

Paths are relative to `support-agent/` unless they name `code-summary.md` (in `../code-generation/`).

| ID | Covered | Target |
|---|---|---|
| FR1.1 | Yes | code-summary.md |
| FR1.2 | Yes | code-summary.md |
| FR2 | Yes | .dockerignore |
| FR3 | Yes | backend/rag/retriever.py |
| FR4.1 | Yes | backend/rag/__init__.py |
| FR4.2 | Yes | scripts/tests/test_layout.py |
| FR4.3 | Yes | backend/servers.json |
| FR4.4 | Yes | backend/tests/app/test_module_commands.py |
| FR5 | Yes | scripts/tests/test_task_runner.py |
| FR6.1 | Yes | frontend/src/components/operator/ResetModal.tsx |
| FR6.2 | Yes | frontend/src/test/a11y.test.tsx |
| FR7 | Yes | docs/ai-dlc/work-plan.md |
| FR8 | Yes | docs/setup.md |
| NFR1 | Yes | backend/tests/mcp/test_tools.py |
| NFR2 | Yes | code-summary.md |
| NFR3 | Yes | scripts/check.sh |
| NFR4 | Yes | scripts/skeleton_check.py |
| NFR5 | Yes | code-summary.md |
