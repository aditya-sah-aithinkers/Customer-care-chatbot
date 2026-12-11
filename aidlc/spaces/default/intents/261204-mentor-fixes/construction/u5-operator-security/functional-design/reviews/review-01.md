## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u5-operator-security/functional-design/rules.md > BR5.1; functional-spec.md > W4 and acceptance scenarios | The nginx match is stated only as "exact paths and /api/db/ prefix". The backend redirects a trailing-slash path such as `/api/reset/` to `/api/reset`, and `GET /api/db` with a query string or `/api/db/` is not clearly covered. With exact `location =` blocks the public proxy would still forward `/api/reset/`, `/api/gateway/` and similar variants to the backend, so FR8.2 ("does not forward operator endpoints") is only partly met. The nginx test lists only three paths. | State the match form in BR5.1: use `location ^~` prefix blocks (or exact plus trailing-slash variants) for all 14 paths, with `/api/db` covering `/api/db/{name}`. Extend the nginx test to trailing-slash, query-string and percent-encoded variants of every operator path (nginx decodes and merges slashes before matching), plus a check that `/api/chat/*`, `/api/llm`, `/api/customers` and `/health/*` are still forwarded. | New |
| R-02 | Minor | rules.md > BR2.1; functional-spec.md > W2 | "404 with the same body as an unknown route" holds for the registered method only. A wrong method on an operator path (for example `GET /api/reset`) returns 405 from the router even with mode off, which reveals the route exists. | Either accept and record this as a known limit, or register the guard so that mode off answers 404 for any method on an operator path. Add a scenario for it. | New |
| R-03 | Minor | rules.md > BR2.2 and BR4.1; functional-spec.md > W3 | The status route reports `authorized` for any presented token, so it is an unthrottled token oracle just like the 401 route, and its failures are deliberately not logged (BR4.1). This is accepted in Q5/Q6 but probing via status leaves no trace, which weakens the NFR9 log of probing. | Log a low-level `event=status_probe authorized=<bool>` line (never the token), or record in the spec that status probing is unlogged and unthrottled. | New |
| R-04 | Minor | rules.md > BR2.2 | The spec says "constant-time compare" but not how. Comparing differently sized strings or str with non-ASCII input can raise or leak length. | Say that both values are encoded to bytes and compared with `hmac.compare_digest`, and that a non-ASCII or oversized header yields `invalid`, never a 500. Add a scenario. | New |
| R-05 | Minor | docker-compose.yml (ports `8000:8000`); functional-spec.md > W4 | The backend port is published directly, so the public nginx block can be bypassed on a host. The backend guard (default mode off) is the real defence, but the design does not say so. | Note in W4 that the backend guard, not nginx, is the primary control, and consider binding 8000 to 127.0.0.1 in the override or the public compose file. | New |
| R-06 | Minor | functional-spec.md > W4; Q3 | `docker-compose.operator.yml` sets `OPERATOR_MODE=on` while `.env.example` shows `OPERATOR_MODE=off`. The two can disagree (an explicit `off` in `.env` against the override). Precedence, and the failure when the token is missing under the override, are not stated. | State that `environment:` in the override wins over `env_file`, and add a scenario for the override with no token (start-up refuses with the BR1.2 message). | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Route inventory against `backend/app/api/*.py` | 14 operator routes + 7 public (incl. new status) = all registered routes in admin, admin_demos, chat, db_viewer, health, scenarios, tools | Classification matches the real routes, including `/api/db/{name}` |
| `scripts/verify.sh`, `scripts/skeleton_check.py` | Only `/api/chat/start`, `/api/chat/stream`, `/api/llm` and health are called; no operator route | The skeleton check will not break |
| Frontend `src/api/client.ts` | Calls `/api/db`, `/api/db/{table}`, `/api/reset` | Operator UI calls need the token; this is owned by u6 and should be cross-referenced there |
| traceability.json | FR8.1, FR8.2 covered; NFR5 and NFR9 are covered in rules and scenarios but not listed in `upstream_ids` | Minor tidy-up for the traceability file |

### Summary

The design is implementable: every FR8.1, FR8.2, NFR5 and NFR9 clause has a rule and a scenario, the route classification matches the code, 404 before 401 is correct, and the flow, MCP and endpoint shapes are untouched. The one Major gap is the nginx path-matching form for trailing-slash and encoded variants; the Minor items refine the 405 leak, the status oracle, the compare detail and Compose precedence. One Major is within the READY limit.
