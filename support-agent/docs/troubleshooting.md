# Troubleshooting

Start-up failures seen most often, with the symptom, the cause and the fix. Commands run from
`support-agent/`.

## Start-up failures

1. **Docker is not running.**
   Symptom: `docker compose up` or `scripts/check.sh` prints "Docker is not running; start Docker Desktop".
   Fix: start Docker Desktop, wait until it says running, then retry.

2. **Port already in use (5432, 8000 or 3000).**
   Symptom: Compose reports "port is already allocated".
   Cause: a local Postgres, an old `uvicorn` or another container holds the port.
   Fix: stop that process (`docker ps`, then `docker stop <id>`), or change the host port in
   `docker-compose.yml` for your machine only.

3. **Backend never becomes healthy; `/health/ready` answers 503.**
   Symptom: the frontend waits; `curl http://localhost:8000/health/ready` shows
   `"status": "not_ready"` with `missing` naming servers or `"database": "down"`.
   Cause: a database that is not up yet, or an MCP server that failed to start. The backend log
   names the server and the error (`docker compose logs backend`).
   Fix: fix the named error (often a missing Python package after a lock-file change: rebuild with
   `docker compose up --build`); check `backend/servers.json` exists.

4. **Backend stops at start-up naming `OPERATOR_MODE` or `OPERATOR_TOKEN`.**
   Cause: `OPERATOR_MODE` is neither `on` nor `off`, or it is `on` with a token shorter than 32
   characters or none.
   Fix: set `OPERATOR_MODE=off`, or create a token as described in [operations.md](operations.md).

5. **Chat answers with an LLM error ("Set GEMINI_API_KEY in your .env file").**
   Cause: no key for the chosen `LLM_PROVIDER`, or a model name the key cannot use.
   Fix: set the key in `.env`, run the model check (`backend/agent/check_llm.py`, step 4 of
   [setup.md](setup.md)) and set `LLM_MODEL` to a listed model that passes it. Restart the backend.
   (The message mentions an old guide; the steps now live in [setup.md](setup.md).)

6. **First start is very slow or the `init` service fails offline.**
   Cause: the first run downloads the embedding model (about 130 MB) into the `models` volume.
   Fix: run the first start with network access; later runs work offline.

7. **"too many requests" from the model.**
   Cause: free-tier rate limits.
   Fix: wait a minute, raise `LLM_MIN_INTERVAL`, or set `LLM_FALLBACK_MODELS`.

## Test and check failures

- **Backend tests cannot connect to the database:** start it (`docker compose up -d db`) and
  create `shop_test` once: `docker compose exec -T db createdb -U support shop_test`.
- **A commit is refused:** the git hook ran `scripts/check.sh` and a step failed; the step is
  named in the output. Fix it and commit again; do not skip the hook.
- **Answers cite a policy you deleted:** run `bash scripts/task.sh kb-sync` (see
  [operations.md](operations.md)); Reset never changes the knowledge base.

## Logs

`docker compose logs -f backend` shows structured lines such as
`component=mcp event=start_failed server=<name>` or `component=operator event=auth_failed`. Search for
`component=` and `error=` first.
