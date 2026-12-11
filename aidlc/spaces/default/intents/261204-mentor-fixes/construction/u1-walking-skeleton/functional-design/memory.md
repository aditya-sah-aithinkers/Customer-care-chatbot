<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-04T12:52:00Z — advisory review NOT-READY (4 Major, 3 Minor); all fixed in the design after the review rather than accepted: init completeness = all expected tables exist (not just customers), FASTEMBED_CACHE_PATH wired explicitly, /health/ready body defined for both 503 cases, health start_period 180 s + frontend waits healthy, test DB URL overridden in verify.sh, checker-off and "30-day" cases, 120 s timeout + one retry.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
