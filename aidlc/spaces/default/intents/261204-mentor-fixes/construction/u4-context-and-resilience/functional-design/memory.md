<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-07T11:20:00Z — applied the 24-hour expiry (Q2) to in-memory sessions too (last use), so a session expires the same way whether or not the backend restarted.
- 2026-12-07T11:20:00Z — capped the rendered summary at 2,000 characters (BR2.2) so it cannot break the 28,000 payload budget; FR6.2 asks what it keeps, not its size.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-07T11:20:00Z — no frontend-components.md: the frontend handling of SESSION_NOT_FOUND belongs to u6 (story map FR6.3 row).

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-07T11:20:00Z — rebuild folds stored turns into the summary only (Q1 B, the person chose it over replaying recent turns); chat_turns holds no tool results, so rebuilt facts come from text only.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
