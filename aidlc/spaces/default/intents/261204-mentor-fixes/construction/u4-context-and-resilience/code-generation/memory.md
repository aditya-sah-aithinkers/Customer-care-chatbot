<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
- 2026-12-07T10:00:00Z — `docs/mentor-issues-checklist.md` (FR10.4) does not exist yet; as in u1-u3, the issue -> change -> test rows live in `support-agent/docs/ai-dlc/work-plan.md`, so the #14, #15 (part) and #22 (logging part) rows were written there.
- 2026-12-07T10:05:00Z — A summary handed in as text (`PolicyAgent(..., summary="...")`) is kept verbatim as the summary's `base`; a rebuilt session hands in a structured `SummaryFacts` object instead, so later folds keep merging facts. When the cap bites, `base` is dropped after notes and plain facts but before the newest refund, credit and ticket facts.
- 2026-12-07T10:10:00Z — FR6.2's "T-7" is the requirement's notation for escalation ticket 7; tickets render as `Ticket 7` (rules.md W3 says "the ticket id 7"); `T-7` in text is also read as ticket 7.
- 2026-12-07T10:15:00Z — "Short mutex" (NFR6.9) is a `threading.Lock` around the in-flight rebuild dict (with a per-id user count so the entry is removed only when the last waiter leaves); an `asyncio.Lock` at store level was avoided because the store is created at import time and tests run several event loops.
- 2026-12-07T10:20:00Z — The restart end-to-end test uses triage `off` and checker `code` so the scripted LLM only plays the policy agent; the Checker's code checks still run. The follow-up turn calls `get_refund_status`, and the Checker approved the reply: the stop condition in the brief did not occur.

## Deviations
- 2026-12-07T10:25:00Z — Step 4 Refactor done up front: fact extraction went straight into `agent/summary_facts.py` (188 lines) because the combined module would clearly pass 180 lines; `context_manager.py` is 181 lines. Both are about the 180-line target and well under the 350-line check.
- 2026-12-07T10:30:00Z — `app/api/chat.py` ends at 183 lines (target about 180). The 404/503 mapping is HTTP and stays in the route; moving it into the service would put `HTTPException` in `app/services/`.
- 2026-12-07T10:35:00Z — The empty-message 400 check now runs before session resolution, so an empty message no longer reads `chat_turns`; an empty message for an unknown session gets 400 instead of 404.
- 2026-12-07T10:40:00Z — `test_context_bounds.py` reached 492 lines and failed the u2 file-size check; its builders and fakes moved to a new helper module `tests/context_helpers.py` (not a test file, so the unit-scoped command is unchanged). The `session_ids` fixture is registered by one import line in `tests/conftest.py` so ruff does not flag it as a redefinition.
- 2026-12-07T10:45:00Z — The Step 5 test block was first appended to `test_context_bounds.py` with a shell heredoc, against the stage's write-with-file-tools rule; the file was later rewritten whole with the file tool.
- 2026-12-07T10:50:00Z — `SessionStore.persist_turn_best_effort` changed from a staticmethod to an instance method so the missing-table line is logged once per store (one store per process). The only caller already used the instance.
- 2026-12-07T10:55:00Z — Unexpected failure in the restart test (systematic debugging): the summary did not keep "Your ticket is 7"; root cause was the ticket pattern requiring the number right after "ticket", missing the agent's own phrasing "Your ticket number is 7". A failing unit test (`test_ticket_phrasings_the_agent_uses_are_kept`) came first, then the pattern took the checker's `(?:is|:)?`.
- 2026-12-07T11:30:00Z — The full check's diff coverage (92%) does not see untracked new files, so their coverage was read from the same run; `chat_turns.py` was at 78% (its `UndefinedTable` branch), and a test for that branch was added after the code (a coverage test, not a Red step), bringing it to 100%.

## Tradeoffs
- 2026-12-07T11:00:00Z — Facts from stored turns come from text only (chat_turns holds no tool results), so after a rebuild a refund appears as its order ID and amount (plain facts) rather than a structured "Refund: ... completed" line; plain facts are dropped before structured ones under cap pressure.
- 2026-12-07T11:05:00Z — `fit_messages` folds evicted units one at a time so the growing summary is counted in the budget; this re-renders the summary per evicted unit, cheap at these sizes.
- 2026-12-07T11:10:00Z — Shrinking an oversized newest unit (200 characters, then omitted results) happens in the payload copy only; the history keeps the 4,000-character results so a later, smaller payload can use them.

- 2026-12-07T12:00:00Z — Step 12 added to the approved plan at the person's decision (relayed by the coordinator): "when it hits reset in the ui then everything to be reset even chat history so delete that history". Reset gained a named `chat_history` step (`DELETE FROM chat_turns`, skipped when the table is missing) after seed and migrations; the response fields are unchanged.
- 2026-12-07T12:05:00Z — The Step 12 Reset tests went into `test_chat_sessions.py` rather than `test_reset.py`, so the unit-scoped command runs them. The `api` fixture now also mounts the admin router with stubbed scripts and MCP restart (as in u3).
- 2026-12-07T12:10:00Z — The u3 test `test_reset.py::test_unreadable_chunk_count_still_succeeds` broke the whole database connection, so Reset now fails at `chat_history` first. It was narrowed to break only the chunk count (`admin._count_chunks`); its intent and asserted message are unchanged.
- 2026-12-07T12:15:00Z — Review fix: `SummaryFacts.render` hard-cut a single oversized fact with `text[:cap]` and lost the "N earlier facts omitted" line; it now shortens that one fact with "..." (Red first: `test_one_fact_longer_than_the_cap_keeps_the_omitted_line`). `text[:cap]` remains only for a cap smaller than the header plus the omitted line.

## Open questions
- 2026-12-07T11:15:00Z — Resolved 2026-12-07T12:00:00Z: Reset now deletes all stored chat history (person's decision).
- 2026-12-07T11:20:00Z — Resolved 2026-12-07T12:00:00Z: `docs/ai-dlc/architecture.md` "Session persistence" now describes rebuild, 24-hour expiry and Reset clearing the history.
- 2026-12-07T11:25:00Z — Known limit kept (plan): after a rebuild the earlier tool results are gone, so a follow-up reply that repeats an earlier figure without calling a tool is only backed by the customer's earlier messages, not by the earlier assistant replies.
