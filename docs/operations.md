# Operations guide

Day-to-day running of the demo: reset, knowledge-base sync, operator mode and logs. Commands
run from the repository root. All tasks go through one runner, `scripts/task.sh`.

## Reset the demo data

Refunds, cancellations and tickets are real rows in the demo database, so data changes as you
use it (an order refunded once is reported as already refunded).

- With operator mode on: `POST /api/reset` with the operator token, or the Reset button in the UI.
- From a terminal: `bash scripts/task.sh reset` (seed, migrations, then a plain ingest that
  adds new or changed policy files but never removes any).

`POST /api/reset` re-seeds the shop data, applies migrations and deletes all stored chat history;
every open chat ends. It never changes the knowledge base: the answer says
`knowledge base unchanged: <n> chunks`. A failing step answers HTTP 500 naming the step
(`seed`, `migrations` or `chat_history`).

## Knowledge base (kb-sync)

Policy documents live in `backend/knowledge/` and are indexed into the `kb_chunks` table.

```bash
bash scripts/task.sh kb-sync          # add new, re-index changed, remove deleted files
```

- Plain `python -m rag.ingest` (from `backend/`, and on first start) only adds or re-indexes; it never removes.
- `kb-sync` is the only way to remove chunks of deleted files. It refuses to empty the knowledge
  base unless you pass `--allow-empty`; `--rebuild` re-embeds every file.
- An empty or non-UTF-8 file is skipped and keeps its chunks.
- Exit codes: 0 done, 1 refused or a file skipped, 2 usage error, 3 failed with nothing changed.
- After a retrieval change, run `python -m rag.eval_retrieval --verbose` from `backend/`.

## Operator mode

Operator endpoints (reset, tool console, gateway, demos, database viewer, inspector lists; the
14 paths are listed in [api-contract.md](api-contract.md)) are for the person running the demo.

- **Off by default.** `OPERATOR_MODE` unset or `off`: every operator path answers 404 and the API
  docs are off. The public proxy `infra/nginx.conf` also answers 404 for them.
- **Token from the environment only.** `OPERATOR_TOKEN` must be at least 32 characters; there is
  no default, config file or flag. Generate one and put it in `.env`:
  `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
- **Sent as a Bearer header.** Each operator request needs `Authorization: Bearer <OPERATOR_TOKEN>`;
  anything else gets 401. In the UI, use "Operator sign-in"; the token stays in `sessionStorage`.
- **Local only.** Start the stack with the operator override:

  ```bash
  docker compose -f docker-compose.yml -f docker-compose.operator.yml up --build
  ```

  `docker-compose.operator.yml` sets `OPERATOR_MODE=on` and swaps in `infra/nginx.local.conf`,
  which forwards the operator paths. Never use either file on a public deployment.
- From a terminal:
  `curl -X POST -H "Authorization: Bearer $OPERATOR_TOKEN" http://localhost:8000/api/reset`.
- For the local dev servers, set `OPERATOR_MODE=on` and `OPERATOR_TOKEN` in `.env`.
- `GET /api/operator/status` (public) tells the UI whether the mode is on and a token is valid.

## Logs

- `docker compose logs -f backend` (or the `uvicorn` terminal in dev).
- Lines are `component=<name> event=<what> ...`, for example `component=operator event=auth_failed
  path=<path> reason=<missing|invalid>` or `component=mcp event=start_failed`.
- Logs never contain the operator token, request headers or customer message text; session ids
  are cut to 8 characters.

## Health

- `GET /health/live`: the process is up.
- `GET /health/ready`: 200 only when the database and all five MCP servers are up, otherwise 503
  naming what is missing. The backend container's health check uses it.
- `bash scripts/verify.sh` runs the whole-stack check (six steps, ending with a scripted chat
  question that must return a grounded policy answer).
