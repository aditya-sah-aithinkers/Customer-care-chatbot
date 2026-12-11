<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-07T11:30:00Z — asked no questions: NFR6 fixes the payload and history bounds and Q1-Q7 settled the behaviour.
- 2026-12-07T11:30:00Z — added NFR9.5 (database down during rebuild gives 503, not SESSION_NOT_FOUND) so an outage is not mistaken for an ended chat.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-07T11:30:00Z — the 200-turn rebuild cap (NFR6.4) is a chosen limit, not from the requirements; revisit if demo sessions grow longer.
