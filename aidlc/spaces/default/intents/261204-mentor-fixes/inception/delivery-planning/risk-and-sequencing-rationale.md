# Risk and Sequencing Rationale

A **Bolt** is one build pass over one unit of work, ending in merged, running code. The **walking skeleton** is the smallest working end-to-end slice, built first to prove the whole system hangs together.

## Heuristic

Walking-skeleton-first (Cockburn), then a gates-first step, then **value-first** for the rest (Cohn's value-driven ordering), as you chose (Q1 = Visible-first). No WSJF scoring: with one developer and serial Bolts (Q3), the order is driven by what the mentor sees and by the dependency graph, not by a numeric score.

## Why this order

1. **B1 u1-walking-skeleton first.** Your biggest worry is the demo failing (Q4). Today the app likely does not start its MCP servers (wrong backend root) and Compose does not initialise the database (code-quality-assessment M6, M14). Nothing else can be demonstrated until this works, and team.md requires the skeleton to be approved before later units.
2. **B2 u2-quality-gates second.** Every later Bolt is held to the local check, coverage and structure guards from the moment it merges (Units Q3), so regressions in the demo path are caught by the skeleton check on every merge.
3. **B3 u5-operator-security, then B4 u6-chat-ui.** Visible-first (Q1): the first screen and the open admin endpoints are what the mentor sees first (#16-#18, #21). u6 depends on u5 for operator mode, so u5 goes right before it.
4. **B5 u3-knowledge-base, then B6 u4-context-and-resilience.** Behaviour fixes the mentor tests by asking questions (#23, #14). u3 goes first because #23 was raised as an explicit doubt about the core feature.
5. **B7 u7-handoff-docs last.** Docs describe the finished system, and the checklist cites the real test names from B1-B6.

## Deviations from the dependency graph

None. The order u1, u2, u5, u6, u3, u4, u7 is a valid topological order of `unit-of-work-dependency.md`.

One contract consequence (Units review R-01): u6 (B4) runs before u4 (B6), but u6's frontend handles the "session not found" error that u4 produces. Resolution: B4 writes that error shape into `docs/api-contract.md` and `backend/app/schemas.py` first (contract first, team.md Code Style) and builds against it; B6 implements the backend to match. Serial order (Q3) removes the shared-file conflict the review raised (R-02): u4 and u5 never edit `schemas.py`, `api-contract.md` or the API wiring at the same time.

## Risks

| Risk | Likelihood | Impact | Mitigation | Bolt |
|---|---|---|---|---|
| Skeleton check cannot read the checker verdict / cited passage from the current SSE events | Medium | High | Confirm in B1 Functional Design; any payload change brought to you first (project.md) | B1 |
| LLM provider rate limits or outages make the skeleton check flaky | Medium | Medium | Retry with backoff in the check; provider switch in `.env` (Gemini, Groq keys present); scripted-LLM tests for logic | B1, every merge |
| Git hooks and the task runner behave differently on Windows | Medium | Medium | Run hooks through Git Bash; test the runner on this machine in B2 | B2 |
| Lint clean-up of existing code grows large | Medium | Low | Report-only until clean; clean-up scoped in B2 Functional Design | B2 |
| UI redesign changes behaviour customers rely on | Low | Medium | /impeccable critique first; component tests on current behaviour before changing it | B4 |
| Non-pruning ingest leaves stale policy text answering | Low | Medium | `kb-sync` documented and tested; operations guide in B7 | B5, B7 |
| Context bounding lowers answer quality | Low | Medium | Existing scripted-LLM tests + skeleton check on every merge | B6 |
