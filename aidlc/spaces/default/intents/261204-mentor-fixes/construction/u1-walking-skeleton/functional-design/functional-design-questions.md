# Functional Design Questions: u1-walking-skeleton

What the code shows (read for this design):
- `backend/app/config.py:8` sets `BACKEND_ROOT = parents[2]`. Locally that is `support-agent/`, and in the Docker image (`/app/app/config.py`) it is `/`. In both places `servers.json` is not found, so no MCP server starts. Reset also runs its scripts from that wrong folder.
- `McpManager` marks a server "down" and prints to stderr. `/health/ready` then still returns HTTP 200 with `"status": "degraded"`.
- Compose has no init step. `db/seed.py` runs `schema.sql`, which DROPs the shop tables. Migration `002` DROPs and recreates the gateway, ticket and store-credit tables. Re-running either on every start-up would wipe demo state.
- The first ingest with the default `fastembed` provider downloads about 130 MB of model. The knowledge MCP server needs the same model to embed each question.
- The chat stream (`POST /api/chat/stream`) already sends a `check` event with `approved`, a `tool_end` event for `search_policy` with the retrieved passages, and a final `reply` event with `stopped`. **So the skeleton check can read the checker verdict and the passages without any API, flow or MCP change** (Units review R-03).

## Q1. [Architect] When `docker compose up` finds a database that already has shop data, what should the init step do?

A. Nothing to shop data: seed and migrations run only on a brand-new database (no `customers` table). Policy ingest runs only when `kb_chunks` is empty. Restoring demo data stays the job of Reset (Recommended)
B. Reseed every time: every `docker compose up` restores the demo data (conversations and refunds from the last session are lost)
X. Other (please specify)

[Answer]: A. First-run only: seed and migrations on a brand-new database, ingest only when kb_chunks is empty

## Q2. [Architect] Where should the embedding model (about 130 MB) live, so first start-up is predictable and questions don't trigger a second download?

A. A named Docker volume shared by the init step and the backend: downloaded once on the first run, reused after (Recommended)
B. Baked into the backend image at build time: a bigger image and a slower first build, but no download at run time
X. Other (please specify)

[Answer]: A. Shared named volume for the embedding model cache

## Q3. [Quality] What must the scripted skeleton check see before it passes?
It runs from your machine with only standard Python (no installs), against the running Compose stack.

A. As demo customer `ravi@example.com`, ask "How long do I have to return an item?". Pass only when all hold: `/health/ready` is 200 with all five MCP servers up; the stream shows a `search_policy` call that returned at least one passage from `returns_and_refunds.md`; the checker approved; the reply finished normally; and the reply mentions 30 days. Any miss fails with a message naming it (Recommended)
B. Same, but without the "mentions 30 days" content check (less brittle if the model words the answer differently, but it no longer proves the answer used the passage)
X. Other (please specify)

[Answer]: A. Full criteria including the 30-day content check
