<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-07 — the settings live in `app.config.OPERATOR`; the guard, middleware and status route read it through `operator.active_settings()`, so the `operator_on` / `operator_off` fixtures patch one attribute that bare test apps and `app.main` both see.
- 2026-12-07 — the existing tests that call operator routes are `test_reset.py`, `test_chat_sessions.py` (Reset), `test_ui_database.py`, `test_swallowed_errors.py` (`/api/tools`) and `test_kb_end_to_end.py`; there are no demo or scenario HTTP tests.
- 2026-12-07 — FastAPI 0.165 wraps included routers in `app.routes`; the route inventory uses the public `fastapi.routing.iter_route_contexts`.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-07 — `require_operator` attached at router level on the five operator routers rather than per route; every route on them is an operator route.
- 2026-12-07 — 12 nginx prefix blocks (as BR5.1 lists them) cover the 14 operator paths.
- 2026-12-07 — after the full run, fixed a docs path (`backend/tests/test_route_inventory.py`) and replaced direct `starlette` imports with `fastapi` ones (undeclared package, lockfile check).
- 2026-12-07 — Step 11 incomplete: `check.sh --full` was stopped by Claude Code for low memory during backend-tests; `verify.sh` and a full-suite re-run were not started.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-07 — the mode log runs in the lifespan (after logging is configured) rather than at config import, where the INFO line would be dropped; the lifespan line is the one new line the unit tests do not run.
- 2026-12-07 — the docs test builds a second copy of `app/main.py` under another module name rather than reloading `app.main`, so other test modules keep the same app object.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-07 — `check.sh`'s diff-cover has no `--include-untracked`, so new uncommitted files are not in its changed-line figure; and `COVERAGE_BASE=HEAD` measures all uncommitted u1-u5 changes. Whether to change the check (u2's) is the person's call.
