## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u4-context-and-resilience/functional-design/rules.md > BR3.1, BR3.4; functional-spec.md > W4 | Rebuild has no rule for two simultaneous first messages on the same unknown session id. Today the per-session lock lives inside the in-memory session, which does not exist yet during rebuild. Two requests can both read the stored turns and both create a session. The second overwrites the first, so each gets its own lock and its own agent, the two turns run in parallel, and one turn's history is lost. | Add a rule that a rebuild for a session id happens at most once. The second request waits for it and reuses the session. Add an acceptance scenario with two concurrent messages on a restarted id that expects one session and both turns in order. | New |
| R-02 | Major | rules.md > BR3.3; entities.md > ChatSession; functional-spec.md > W4 step 2 | The ownership check protects nothing. Session ids are issued by `chat/start` for one email, and `ChatMessage` carries no email. "More than one email" cannot happen in normal operation, and the rebuilt owner is always the stored email. The actual protection is that the id is unguessable (a uuid4 hex). The design does not say so, and the stated risk, "one customer continues another's session", is not addressed beyond that. | State the trust basis: the session id is the credential, rebuild trusts the stored email, and the ambiguity check is only a data-integrity guard. If the request can carry or imply a customer identity, require it to match the stored email. Add that scenario, with a mismatch answering 404 `SESSION_NOT_FOUND`. | New |
| R-03 | Minor | rules.md > BR3.4, BR2.1; functional-spec.md > W3 | Stored turns hold only the user text and the assistant reply, with no tool results. On rebuild the facts therefore come from text patterns only, which BR2.1 does not say. The text pattern for a ticket id is not specified. The FR6.2 example uses `T-7`, while the spec example uses "ticket 7". A refund the reply only paraphrases will be missing from the rebuilt summary. | Say that rebuild is text-only. Give the order, amount and ticket patterns (including the `T-<n>` form). Record the limitation that outcomes missing from reply text are not recovered. | New |
| R-04 | Minor | rules.md > BR1.3; functional-spec.md > W2 | It is unclear whether evicting units to fit the payload removes them from the stored `AgentHistory` or only from the payload for that call. The 50-message bound and the summary fold depend on the answer. | State that payload-time eviction removes the units from the history and folds them into the summary, or that it only drops them from that call. Make BR1.1 and BR1.3 agree. | New |
| R-05 | Minor | rules.md > BR1.1, BR1.3 | BR1.1 has no case for the newest unit alone exceeding 50 messages. BR1.3 says the newest unit always stays. If the system prompt, a 2,000-character summary and an uncuttable newest unit together exceed 28,000, the result is undefined. | Define the bound on a unit's size. Define the last-resort behaviour, such as cutting tool results to a floor, or failing the turn with a logged error. | New |
| R-06 | Minor | rules.md > BR2.2 | When facts are over the cap, the oldest facts are dropped whatever their kind, so an old refund or ticket outcome can be dropped before a newer plain amount. These are exactly the facts the checker relies on. | Drop by priority: plain amounts and order IDs first, then notes. Drop refund, store-credit and ticket outcomes last. | New |
| R-07 | Minor | rules.md > BR3.2; functional-spec.md > W4 | Expiry has two clocks, in-memory `used` and the last stored turn. A turn whose save failed (BR4.2) leaves a rebuilt or in-memory session with a different age. The in-memory check also runs before the lock is taken. The spec does not say what a rebuilt session's `last_used` is. | Set `last_used` on rebuild to the time of the rebuild. State that expiry uses the in-memory clock when the session is in memory. | New |
| R-08 | Minor | rules.md > BR4.1, BR4.2; session_store.py `persist_turn_best_effort` | The `to_regclass` early return, which silently skips saving when the table is missing, is also a swallowed case that BR4.1 does not list. The list of swallowed sites is by example ("the orchestrator"). | Enumerate every swallowed site from a search of the code, and log the missing-table case. State that log lines carry no customer message text. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Stage validation tools | Not run | No validation tool was named in the brief. I checked the references by hand. FR5.5 and FR6.1-FR6.3 each have a rule and a scenario. Triage, Policy and Checker, MCP tool I/O and SSE shapes are unchanged. The coded 404 is the only API change, and it is contract first. |

### Summary

The design covers every acceptance criterion and keeps the fixed boundaries. The main gaps are the missing rule for concurrent rebuild and an ownership check that only guards against an impossible case, so it needs a clear trust statement. Both are fixable in the spec before code. Two Majors fall within the READY threshold, so the verdict is READY.

READY
