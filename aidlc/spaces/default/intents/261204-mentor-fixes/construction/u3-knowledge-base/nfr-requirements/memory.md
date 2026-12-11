<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-07T08:10:00Z — asked no questions: the knowledge base is 7 files, the functional answers Q1-Q6 settle behaviour, and the targets follow from NFR8 and from unchanged files not being re-embedded.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-07T08:10:00Z — PostgreSQL advisory lock for "no overlap" rather than a file lock; it works between the host command, the container and start-up with no new table.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-07T08:10:00Z — NFR8.5 (200 files / 5,000 chunks in one transaction) is an assumption, not load-tested here.
