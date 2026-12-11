# Performance Requirements: u1-walking-skeleton

Sources: `requirements.md` NFR4, NFR8; `functional-design/functional-spec.md` W1-W3; `functional-design/rules.md` BR2.3, BR2.4, BR3.4, BR4.5.

| ID | Requirement | Target | How measured |
|---|---|---|---|
| NFR4.1 | `/health/ready` answers in bounded time | ≤ 2 s per call, including when the database is down (DB probe timeout ≤ 1.5 s) | Test with an unreachable database asserts 503 within 2 s |
| NFR8.1 | First start-up on a clean volume (images built), split into two budgets: (a) init step (seed, migrations, model download ~130 MB, ingest) ≤ 3 min, with the download timing out after 5 min and failing init with a clear message; (b) backend start after init until healthy ≤ 90 s | Total ≤ 3 min target on this machine (Windows 11, Docker Desktop); **provisional** until the first `verify.sh` timing, then confirmed or revised in Build and Test | `verify.sh` logs init duration and backend-ready duration separately |
| NFR8.2 | Repeat start-up on an initialised volume | Backend healthy ≤ 60 s (no seed, ingest or download; five MCP servers load the cached model). **Provisional**, measured in Build and Test | Same timing on a second `up` |
| NFR8.3 | Health probing does not mark a starting backend unhealthy | The backend's own Compose healthcheck (it overrides the image `HEALTHCHECK`) has `start_period` 180 s, measured from backend container start (after init), which covers budget (b) with margin; probe every 10 s | Clean-volume `up --wait` succeeds |
| NFR8.4 | Skeleton check run time | ≤ 120 s for the chat exchange (one retry of 10 s allowed on a provider rate limit) | Check's own timeout |
