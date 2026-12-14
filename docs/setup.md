# Setup

Replaces the old `SETUP`, `RAG_SETUP` and `AGENT_SETUP` guides. Commands run from the
repository root in Git Bash (Windows) or a Linux/macOS shell unless a step says otherwise.

## Prerequisites

- Docker Desktop (or Docker Engine with Compose v2)
- Python 3.11+, Node.js 20+ and npm (only for the local dev servers and tests)
- An LLM provider: a Gemini or Groq API key (free tiers work), or a local Ollama model

## 1. Configure `.env`

```bash
cp .env.example .env
```

Set `LLM_PROVIDER` (`gemini`, `groq` or `ollama`) and the matching key (`GEMINI_API_KEY` or
`GROQ_API_KEY`). Never commit `.env` or paste a key anywhere public. Optional settings:
`LLM_MODEL`, `LLM_FALLBACK_MODELS` (comma separated), `LLM_MIN_INTERVAL` (seconds between calls
on free tiers), `AGENT_TRIAGE` (`auto`, `model`, `off`) and `AGENT_CHECKER` (`auto`, `full`,
`code`, `off`). Leave `OPERATOR_MODE` off unless you need the operator tools (see
[operations.md](operations.md)).

Local, private option: install Ollama, run `ollama pull qwen3:8b`, set `LLM_PROVIDER=ollama`.
On a CPU keep `LLM_REASONING_EFFORT=none`; a GPU or `qwen3:4b` is faster.

## 2. Whole stack with Docker (recommended)

```bash
docker compose up --build     # db -> one-shot init -> backend (healthy) -> frontend
bash scripts/verify.sh        # health, blocked operator paths, scripted chat question
```

Open `http://localhost:3000`. The first run seeds the database, applies migrations, loads the
policy documents and downloads the embedding model (about 130 MB, kept on the `models`
volume), so it takes a few minutes. `docker compose down -v` deletes the data and starts over.

- Order: `db` becomes healthy, the one-shot `init` service runs `python -m db.init_db`, then
  `backend` becomes healthy, then `frontend` starts.
- `init` only fills what is missing: it seeds and migrates when a shop table is missing, and
  loads the policy documents when `kb_chunks` is empty, so data survives `down` / `up`. If it
  fails, its log names the step (`component=init event=failed step=...`).
- The backend API is on `http://localhost:8000`; health probes are described in
  [operations.md](operations.md).
- `scripts/verify.sh` also runs the backend tests in the container and the frontend typecheck
  and build, and stops at the first failing step. Its chat question needs a working LLM key.

## 3. Local dev servers

```bash
bash scripts/task.sh setup    # once per clone: .venv, hashed Python install, npm ci, git hooks
docker compose up -d db       # Postgres + pgvector on port 5432
docker compose exec -T db createdb -U support shop_test   # test database, once
cd backend
../.venv/Scripts/python -m db.seed              # recreates the demo shop data
../.venv/Scripts/python -m db.apply_migrations
../.venv/Scripts/python -m rag.ingest           # indexes backend/knowledge/
cd ..
bash scripts/task.sh dev      # uvicorn on :8000 and Vite on :5173
```

On Linux/macOS use ../.venv/bin/python instead. Backend commands run from `backend/` as modules
(`python -m <package>.<module>`). Vite proxies `/api` and `/health` to port 8000.
`backend/db/seed.py` recreates the shop schema: skip it when you want to keep existing order data.

## 4. Check the model before relying on it

```bash
cd backend
../.venv/Scripts/python -m agent.check_llm --list-models   # names your key can use
../.venv/Scripts/python -m agent.check_llm                 # 3 checks, the last is tool calling
```

A model that fails the tool-calling check is not usable; set `LLM_MODEL` to another.
Terminal chat (signed in as the email you pass, which limits the orders the agent can touch):
`../.venv/Scripts/python -m agent.chat --email ravi@example.com`.

## 5. Tests and checks

```bash
bash scripts/task.sh test     # backend pytest (needs Postgres) + frontend Vitest
bash scripts/task.sh check    # the full local check, the same one CI runs
```

Other targets: `reset` and `kb-sync` (see [operations.md](operations.md)). What the check runs and
when is in [how-we-build.md](how-we-build.md). Quick backend tests that need no database, from
`backend/`: `../.venv/Scripts/python -m pytest tests/agent/test_context_manager.py tests/mcp/test_policy.py`.

Backend tests use the `shop_test` database, the offline hash embedder and a scripted stand-in
for the model (`backend/tests/scripted.py`), so no key or internet is needed. Retrieval quality:
`../.venv/Scripts/python -m rag.eval_retrieval --verbose` from `backend/`; put the suggested
`RAG_MIN_SIMILARITY` in `.env`.

Something fails? See [troubleshooting.md](troubleshooting.md).
