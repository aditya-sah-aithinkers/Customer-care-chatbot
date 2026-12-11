<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-04T12:27:00Z — numbered the eight unnumbered "Code structure" items #1-#8 so the person's list runs #1-#26 continuously.
- 2026-12-04T12:27:00Z — Q3 free-text answer read as "DB is the source of truth, but it must follow file additions and deletions"; that conflicts with "survives removal" unless timing is fixed, so asked follow-up Q9 (explicit sync only).
- 2026-12-04T12:27:00Z — Q8 free-text read as: close issues 24-26 by the move to paid Claude, plus a question about token saving; answered it and asked Q10 instead of recommending a download.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-04T12:27:00Z — first-run ingest on an empty KB kept in FR3.1 as an assumption, though Q9 says start-up leaves the KB alone; reviewer flagged it for the person to confirm at the gate.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-04T12:27:00Z — fixed the inspector field mismatch on the frontend (match text/similarity) rather than the backend, so no MCP tool output changes.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-04T12:27:00Z — reviewer Major: FR8.1, FR5.2, FR6.3, FR6.1 change HTTP interfaces/agent internals; person's rule covers MCP tool I/O and the flow. Surface at gate so the person can confirm none counts as a flow/MCP change.
- 2026-12-04T12:27:00Z — skeleton check needs an LLM key; CI behaviour without one is unresolved.
