## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261204-mentor-fixes/construction/u5-operator-security/nfr-requirements/security-requirements.md > NFR5.5 | `backend/app/main.py` does not disable FastAPI's `/docs`, `/redoc` and `/openapi.json`. With mode off these list every operator route and its request shape, and the published backend port 8000 reaches them. No requirement or limit covers this, so "mode off: operator tools cannot be found" (FR8.1) is only partly met. | Add a requirement that the schema and docs routes are disabled or hidden when mode is off. Otherwise record it in NFR5.8 as a known limit. Test either choice. | New |
| R-02 | Minor | nfr-requirements/tech-stack-decisions.md > NFR5.14, NFR5.15 | Mode-off 404 is built twice: a dependency (404) and a middleware or handler for wrong methods. The spec does not say which is authoritative or how they stay in sync. The route inventory (NFR5.6) is also the source for the middleware path set, and path-parameter routes such as `/api/db/{name}` and `/api/scenarios/run` need matching. | Choose one mechanism, for example a router-level guard plus a 405-to-404 translation scoped to the operator route set derived from the same inventory. Add a test that sends every wrong method to every operator path with mode off. | New |
| R-03 | Minor | nfr-requirements/security-requirements.md > NFR5.7 | The nginx claim "percent-encoded and double-slash forms" depends on `^~` prefix blocks and on nginx matching the decoded, merged URI. This is sound, but only a config-parse test is named. Prefix blocks also block siblings such as `/api/dbx`. This is harmless, but it should be stated. `/api/gateway` also covers `/api/gateway-demo`, which is intended. | Make the `verify.sh` requests explicit (`/api//reset`, `/api/%72eset`, `/api/reset/`, `/api/db/x?y=1`). Note the prefix over-match. | New |
| R-04 | Minor | nfr-requirements/security-requirements.md > NFR5.8 | Known limits omit that the Bearer token travels over plain HTTP (nginx listens on port 80 with no TLS), and that traceback or debug logging could capture request headers. NFR5.4 covers only the logs the unit writes. | Add both to the limits list handed to u7. | New |
| R-05 | Minor | nfr-requirements/security-requirements.md > NFR5.5, NFR5.3 | "14 operator routes" is ambiguous. The code has 14 paths but 15 method-route handlers (`/api/gateway` has GET and POST). NFR5.3 says "no early return on length", but `compare_digest` still leaks length; this is acceptable for a fixed-length token and should be said. | State "14 paths (15 method-route handlers)". Add one line that length is not protected. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Spot-check of `main.py`, `api/*.py`, `infra/nginx.conf`, `docker-compose.yml` | Router prefixes and route set match the 14 operator paths. The nginx config has no operator blocks yet. `docs_url` is not disabled. Port 8000 is published. | Supports the Major finding. Confirms NFR5.8 on the published port. |
| Cross-reference of IDs and `traceability.json` | NFR5.12 sits in scalability, and NFR5.10 and NFR5.11 sit in performance. All listed IDs resolve. | OK |

### Summary

The requirements are measurable and consistent with BR1.1-BR5.2. The `compare_digest` on UTF-8 bytes, the `repr` hiding, the dependency guard, and the unchanged handler shapes and MCP flow all fit FastAPI. The main gap is that the OpenAPI and docs routes disclose the operator routes when mode is off. The rest are Minor clarifications, so the verdict is READY with one Major.
