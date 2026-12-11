## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | support-agent/backend/app/operator.py:27-42, 55-56, 120-123 | The backend matches most operator paths exactly (for example `/api/gateway`, `/api/race`, `/api/audit`, `/api/refunds`), but nginx.conf:13-24 blocks them by prefix. With mode off, a sub-path such as `/api/audit/<id>` is not 404'd by the middleware. If such a route exists it answers 401 instead of 404. nginx still hides it on the public path. | Check the router for sub-paths under these prefixes. Make the middleware prefix-match them, or add them to OPERATOR_PATHS as `{name}` entries. | New |
| R-02 | Minor | support-agent/backend/app/api/operator.py:18-27 | `/api/operator/status` is public and checks the token with no rate limit. Each false answer writes a warning log line. A 32-character minimum token makes brute force impractical, but the log can grow without bound. | Rate-limit at nginx, or record the limit as an accepted risk. | New |
| R-03 | Minor | support-agent/infra/nginx.conf:13-24 vs support-agent/backend/app/operator.py:27-42 | The two lists are kept in sync by hand. `/api/scenarios/run` is listed in the backend, but nginx blocks all of `/api/scenarios/`. `/api/gateway-demo` is covered only through the `/api/gateway` prefix. The mismatch is safe, because nginx blocks more than the backend does. | Add a test that compares the two lists, or note the superset rule in the comment. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Final full check, coverage, verify.sh | NOT RUN, by the person's choice (low memory and usage limits) | Known gap, not a code defect. Quote it at the gate. Run it before merging into `main`. |
| Manual trace of the five points | See Summary | All hold. |

### Summary

Mode off gives 404 from the middleware before routing (operator.py:170-177). CORS wraps it, because it is added after (main.py:42-49). Mode on gives 401 from the `require_operator` dependency (operator.py:150-161). The compare is `hmac.compare_digest` on UTF-8 bytes (operator.py:141). The token never reaches a log, a response or an error message: it is `repr=False`, the config error names only the variable, and only the path is logged with control characters escaped. The `docker-compose.operator.yml` override turns the mode on and swaps in a local nginx config. main.py stays wiring only: settings, middleware, docs flags and routers. The only gaps are the minor prefix-matching and rate-limit points above. The final full check was not run, by the person's choice.

READY
