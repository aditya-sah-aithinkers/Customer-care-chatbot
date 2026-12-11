# Observability Requirements: u1-walking-skeleton

Sources: `requirements.md` NFR9; `functional-design/rules.md` BR2.1, BR3.3, BR4.5. Logging of exceptions swallowed elsewhere (session store, observers, tool console) belongs to u4.

| ID | Event | Log content (component, event, detail) |
|---|---|---|
| NFR9.5 | MCP server failed to start | `mcp`, `start_failed`, server name + error message (replaces today's bare stderr print) |
| NFR9.6 | MCP servers started | `mcp`, `started`, list of up and down names |
| NFR9.7 | `servers.json` not found | `mcp`, `config_missing`, expected path |
| NFR9.8 | Init step decisions | `init`, `seeded` / `skipped_seed`, `ingested` / `skipped_ingest`, with counts |
| NFR9.9 | Init step failure | `init`, `failed`, step name + error; exit code non-zero |
| NFR9.10 | Readiness turned not ready | `health`, `not_ready`, missing names / database state (logged on change, not every probe) |

Format: Python `logging` with a single line per event, `component=<x> event=<y> ...` key-value style, to stdout/stderr so `docker compose logs` shows it. No metrics or tracing stack in this work (Operation phase skipped). SLI for the skeleton: `/health/ready` = 200 and skeleton check passing on every merge.
