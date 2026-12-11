## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-11T12:25:33Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | aidlc/spaces/default/intents/261211-folder-structure/construction/code-generation/code-summary.md > Files changed | The new layout is only partly staged. The git index holds the 21 file renames (retrieval modules, tooling tests, frontend folders), while the matching import and path edits are unstaged and the new `__init__.py`, `.dockerignore` and test files are untracked. A commit of only what is staged would record a broken tree, and the commit hook would not catch it because it checks the working files, not the index. | When committing, stage the whole change together (all of `support-agent/` plus `README.md`) and confirm `git status` shows nothing left over before the commit. | New |
| R-02 | Minor | support-agent/backend/app/api/admin.py > run_command error messages | A failed operator Reset now returns text such as `Reset failed at step seed: -m db.seed exited with code 1: ...` (or `could not start -m db.seed`). It begins with a bare `-m`, which reads oddly to the operator. The approved plan said the ingest hint was the only visible text change; code-summary discloses this second one. | Either accept it, or name the command in full in the message (`python -m db.seed`). | New |
| R-03 | Minor | support-agent/backend/db/migrations/003_knowledge_base.sql > header comment | The comment still says `python rag/ingest.py`. Run that way on the host, the file can no longer import `mcp_server`, so the documented command no longer works. code-summary lists it as left for human review. | Approve changing the comment to `python -m rag.ingest`, or record that it stays as it is. | New |
| R-04 | Minor | aidlc/spaces/default/intents/261211-folder-structure/construction/code-generation/code-summary.md > Failure found on the way | The 8 tests in `test_module_commands.py` were written after the code they cover, including the new restart-as-module behaviour in `agent/check_llm.py`. This departs from the team's test-first rule. It is disclosed. | Note the exception at approval; no code change needed. | New |
| R-05 | Minor | aidlc/spaces/default/intents/261211-folder-structure/construction/code-generation/code-summary.md > Deviations and open points | Tests run inside the backend container (step 4 of `verify.sh`) no longer include the tooling tests. No container count was taken before the change, so the drop cannot be measured. The host and CI total rose from 451 to 468. | Accept that the "test count is not lower" requirement is met on the host and CI run, not in the container. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `bash support-agent/scripts/check.sh --full` | PASS: all steps; 468 backend and tooling tests, 86 frontend tests, frontend line coverage 84.23%, changed-line coverage 100% of 54 lines against HEAD~1 | Matches the figures in code-summary |
| Unit test command from unit-test-instructions (`test_layout.py`) | PASS: 9 tests | Command runs as written |
| `python -m pytest -q` inside the running backend container, against `shop_test` | PASS: 314 tests | Matches code-summary |
| `python -m rag.eval_retrieval --verbose` inside the backend container | hit@1 96%, hit@4 100%, MRR 0.98, 28/28 confident, 0/6 out-of-scope | Matches code-summary |
| Running container: file layout, `servers.json`, `/health/ready` | New layout in the image, no `.env` in `/app`, ready with all five MCP servers up | Docker start works and `.dockerignore` removed nothing the backend needs |
| `python agent/check_llm.py --help` from `backend/` | PASS | The form named in the model error messages still starts |
| Search for old paths and old import names | Only the migration comment above and the intentional `agent/check_llm.py` messages | No other stale reference found |

Not run by this review: `scripts/verify.sh` as one script, `scripts/skeleton_check.py` (it calls the live model), the operator Reset against the live database, a fresh `docker compose up --build`, and GitHub Actions (nothing is pushed).

### Summary

I found no defect that breaks running the project: the host check, the container tests and the running stack all work with the new layout, and the HTTP and MCP changes are limited to the two error texts noted. The main thing to watch is committing the whole change at once, because only the renames are staged.
