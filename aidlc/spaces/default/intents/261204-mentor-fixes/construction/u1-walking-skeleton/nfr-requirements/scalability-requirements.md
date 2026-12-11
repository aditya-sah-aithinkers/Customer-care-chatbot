# Scalability Requirements: u1-walking-skeleton

Sources: `requirements.md` Assumptions (single replica) and Out of Scope (no shared session store); `unit-of-work.md` U1.

| ID | Requirement | Target |
|---|---|---|
| NFR4.2 | Readiness reflects one backend replica's own MCP child processes | Each replica reports its own five servers; no cross-replica aggregation |
| NFR8.5 | Init step is safe to run once per `docker compose up` | Single init container; concurrent init runs are not supported and not needed for one replica |

The skeleton stays single-replica: MCP servers are stdio child processes of the backend, so scaling out means one set of servers per replica. Multi-replica concerns (session store, shared init lock) are out of scope for this work.
