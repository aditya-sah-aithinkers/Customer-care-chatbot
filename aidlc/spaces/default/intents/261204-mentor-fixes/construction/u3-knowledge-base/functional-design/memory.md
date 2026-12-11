<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-07T08:05:00Z — named the empty-folder confirmation flag `--allow-empty` and the sync option `--sync`; FR4.2 asks for "an explicit confirmation flag" without naming it.
- 2026-12-07T08:05:00Z — the one-transaction rule (BR1.9) is drawn from FR4.2 "re-index changed files": a half-applied sync would leave mixed old and new text; today's ingest already runs in one transaction.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-07T08:05:00Z — no frontend-components.md: the unit has no UI change (Q2 chose a command-only kb-sync).

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-07T08:05:00Z — kept the Reset response field `knowledge` and changed only its text (Q1 A), so the REST contract and frontend stay as they are.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
