# Code Summary: u7-handoff-docs

Docs-only unit. No backend app code, API, agent flow, MCP tool or frontend was changed.

## TDD record

- **Red:** `backend/tests/test_docs.py` written first (18 tests: 6 checks, each a real-docs happy
  path plus 2 fixture failure cases in `tmp_path`). Run: 6 failed (contract lacked access levels,
  no checklist, stale guides present, no root README, no operations guide, no cloud plan), 12
  fixture tests passed.
- **Green:** docs written; `pytest tests/test_docs.py tests/test_check_docs_paths.py -q`: 26
  passed. Docs-path check (`scripts/checks/docs_paths.py`): exit 0, no findings (it failed before
  on `src/...` paths in `docs/ai-dlc/work-plan.md` and the two u6 design notes, now fixed).
- Ruff check and format clean on `test_docs.py`. Full check and `verify.sh` not run (token-saving
  mode; they run once at Build and Test).

## Files

| File | Change |
|---|---|
| `README.md` (workspace root) | new: folder map, layout pattern, doc index, quick start (BR1.1) |
| `support-agent/docs/setup.md` | new: clean-machine setup; merges SETUP, RAG_SETUP, AGENT_SETUP |
| `support-agent/docs/architecture.md` | new: components (Mermaid + text fallback), request flow, boundaries |
| `support-agent/docs/troubleshooting.md` | new: 7 numbered start-up failures, test/check failures, logs |
| `support-agent/docs/operations.md` | new: reset, kb-sync, operator mode (NFR5.31 terms), logs, health |
| `support-agent/docs/api-contract.md` | route index: all 22 routes with access, request, response, errors |
| `support-agent/docs/cloud-deployment-plan.md` | new: ECS Fargate + RDS; 4 rejected alternatives; Secrets, Rollback, manual approval |
| `support-agent/docs/production-readiness.md` | new: 19 items with status/proof; 9 known limits (FR8.3 picker, u4/u5 limits) |
| `support-agent/docs/vision.md` | new: who, problem, measurable success, out of scope |
| `support-agent/docs/research/project-structure-and-competitors.md` | new: 3 layouts, 5 competitors, from general knowledge (stated) |
| `support-agent/docs/how-we-build.md` | new: AI-DLC records, approvals, reviews, where code goes, local check |
| `support-agent/docs/mentor-issues-checklist.md` | new: issues 1-26 with requirement, change, proof, status |
| `support-agent/docs/ai-dlc/work-plan.md` | u7 entry; `src/` paths prefixed with `frontend/` |
| `support-agent/docs/design/2026-12-07-chat-ui-critique.md`, `...-support-chat-research.md` | path fix only (`frontend/src/theme/colors.ts`) |
| `support-agent/scripts/checks/docs-report-only.txt` | emptied (its own comment said u7 empties it) |
| `support-agent/SETUP.md`, `RAG_SETUP.md`, `AGENT_SETUP.md` | deleted after merging |
| `support-agent/backend/tests/test_docs.py` | new: 18 tests |

## Notes for the person

- `support-agent/backend/agent/llm.py:147` still says "see AGENT_SETUP.md" in its missing-key
  error. Left unchanged (no app-code changes allowed); `docs/troubleshooting.md` item 5 points to
  `setup.md` instead. A one-word change would fix it if you approve.
- `docs/deployment.md` (older image notes) was kept; the cloud plan links to it. It could be
  folded into `cloud-deployment-plan.md` later.
- Checklist statuses come from the U1-U6 summaries; issues stay "in progress" in `work-plan.md`
  until Build and Test re-runs the full check and `verify.sh`.
- Cost figures in the cloud plan are rough list-price estimates, marked as such.
