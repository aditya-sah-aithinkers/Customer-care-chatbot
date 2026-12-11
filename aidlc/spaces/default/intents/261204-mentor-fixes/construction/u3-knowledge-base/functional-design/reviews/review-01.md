## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u3-knowledge-base/functional-design/rules.md > BR1.5 and BR1.6/BR1.7 (also functional-spec.md > W2 steps 1-2) | The empty-folder refusal checks only whether the folder holds any .md file. A folder whose only .md files are unreadable or empty passes the check. Sync then skips those files, keeps their chunks, treats every other stored source as orphaned and removes it. The knowledge base is emptied except for the skipped sources, with no confirmation flag. This is the accidental-wipe case BR1.5 exists to stop. For example, one blanked file in an otherwise deleted folder. | Make the refusal fire when sync finds zero readable files, not zero .md files. Add a scenario: a folder with only an empty or unreadable file, sync run without the flag, nothing removed, run refused. State what the flag means in that case. | New |
| R-02 | Major | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u3-knowledge-base/functional-design/rules.md > BR1.1-BR1.2 (FR4.2 "nothing else removes chunks") and functional-spec.md > W1 | The current `rag/ingest.py` has a `--rebuild` option that empties `kb_chunks` completely. The design says only `--sync` may delete rows, but never says what happens to `--rebuild`. As written, plain ingest with that option still wipes the knowledge base without the empty-folder guard, which contradicts FR4.2 and BR1.1. | Decide the fate of `--rebuild`. Either remove it, or make it a mode of sync that is subject to BR1.5, BR1.8 and BR1.9. Record the decision as a rule and in the W1 and W2 run lines. Add a scenario for it. | New |
| R-03 | Minor | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u3-knowledge-base/functional-design/functional-spec.md > W1 step 5 and rules.md > BR1.6 | First-start loading (`init_db`) calls the ingest function directly, not the command, so the "exit non-zero when a file is skipped" rule has no defined effect there. FR4.2's "start-up after first run never removes" is satisfied because `init_db` loads only when `kb_chunks` is empty. The design never states this precondition or what start-up does when a file is skipped. | Add one sentence to W1 saying start-up loads only when the knowledge base is empty, runs plain ingest, and logs skipped files without failing start-up (or state the alternative). | New |
| R-04 | Minor | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u3-knowledge-base/functional-design/rules.md > BR2.3 and functional-spec.md > W3 step 3 | The failing-step error is specified only as "an error naming the step and its output". The status code and body shape are not given. Today a failure returns HTTP 500 with a "Reset failed: ..." message, and the step name is not in it. The 409 cases and the failure case are the only non-contract responses. | State that failure keeps the HTTP 500 error body and adds the step name (seed or migration), and that `docs/api-contract.md` records this. | New |
| R-05 | Minor | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u3-knowledge-base/functional-design/rules.md > BR2.2 | The chunk count in Reset's `knowledge` text needs a database read. Behaviour is undefined if that read fails, or if the knowledge base is empty (for example Reset on a database that was never loaded). The empty case would report "unchanged: 0 chunks" with no hint. | Define both cases. A read failure should not turn a successful reset into a failure. An empty knowledge base should add a pointer to kb-sync or first-start load. | New |
| R-06 | Minor | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u3-knowledge-base/functional-design/rules.md > BR1.9 | One transaction per run covers rollback, but nothing says what happens if two runs overlap, for example sync during Reset or during a running ingest. | State that concurrent runs are either serialized or out of scope for this unit. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| traceability.json read | FR3.2, FR4.1, FR4.2, FR4.3, FR5.3 all mapped to rules | Coverage matches the requirements. Every FR4.1-FR4.3 and FR5.3 acceptance bullet has a rule and a scenario; FR3.2 is covered for the U3 part (`kb-sync` target) only. |
| Code spot-check (`rag/ingest.py`, `app/api/admin.py`, `db/init_db.py`) | Confirmed: ingest prunes unconditionally and has `--rebuild`; Reset runs ingest; `init_db` loads only when empty | Supports the rules' premise and the two Major findings above. |

### Summary

The design covers FR4.1-FR4.3, FR5.3 and the U3 part of FR3.2, and it respects the fixed boundaries. It leaves the MCP tool shapes, the Triage→Policy→Checker flow and the Reset response fields alone. Two Majors, both within the two-Major allowance, would let a wipe through: the empty-folder guard counts files rather than readable files, and `--rebuild` is not addressed. Fix both at the gate. The Minors are small clarifications.
