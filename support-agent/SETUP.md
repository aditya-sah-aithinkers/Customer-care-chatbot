# Support-agent setup

Run these commands from the `support-agent` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d
python db/seed.py
python db/apply_migrations.py
python rag/ingest.py
```

The database image in `docker-compose.yml` includes pgvector. The seed script
recreates the shop schema, so always apply migrations and re-index the documents
after reseeding.
For an existing database you want to preserve, skip `db/seed.py` and the
console reset action; apply migrations and run `python rag/ingest.py` instead.

Run the test suite with `pytest -v`. Tests use the separate `shop_test` database
and the offline hash embedder. Start the MCP servers and test console with:

```powershell
uvicorn ui.app:app --reload
```

The console starts five MCP servers: orders, payments, shipping, tickets, and
knowledge. The knowledge server provides `search_policy` and
`list_policy_documents`. See [README.md](./README.md) for a RAG smoke test and
retrieval-quality evaluation.

To run the LLM-powered terminal agent, configure a provider key in `.env`, then
follow [AGENT_SETUP.md](./AGENT_SETUP.md). The static customer-chat preview is
not wired to the agent.
