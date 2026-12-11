<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-04T11:59:22Z — treated the person's opening rules (TDD skill, systematic debugging, /impeccable before UI edits, ask before flow/MCP changes, issue->change->test checklist) as human-stated hard constraints, so they go to Mandated without re-asking.
- 2026-12-04T11:59:22Z — Construction checkpoint autonomy left out of the interview; it is offered at Construction entry, and the person's "stop at every approval gate" points to gated review.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-04T11:59:22Z — lead worked alone (collaborators off); no blind support review ran.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-04T11:59:22Z — Q2 (commit straight to main, non-blocking CI) conflicted with Q6/Q7 (blocking coverage and lint); resolved by follow-up Q10: local hook/script blocks before squash-merge, GitHub CI re-runs as safety net.
- 2026-12-04T11:59:22Z — 80% coverage floor on new/changed code adopted even though the classic base sets none, matching the feature scope the person first named.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-04T11:59:22Z — uv vs pip-tools for the Python lock; which diff-coverage tool; when lint flips to blocking; how the scripted end-to-end chat check runs without LLM credentials or network. Settle in NFR Requirements / Functional Design of the relevant unit.
