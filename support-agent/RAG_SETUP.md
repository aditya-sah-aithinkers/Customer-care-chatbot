# RAG setup (adds a 5th MCP server: knowledge)

Unzip over your support-agent folder (commit first). New: knowledge/, rag/, 4 files in mcp_server/,
db/migrations/003, tests/test_rag.py. Changed: servers.json, requirements.txt, .env.example, tests/conftest.py.

1. Start the vector-enabled database with `docker compose up -d`.
   The pgvector image uses the same Postgres 16 version and named volume. Do not
   run `docker compose down -v` unless you intend to delete the database volume.

2. Install:        pip install -r requirements.txt
3. Add the table:  python db/apply_migrations.py
4. Index the docs: python rag/ingest.py
   (first run downloads the embedding model, about 130 MB, then it works offline)
5. Measure it:     python rag/eval_retrieval.py --verbose
   Put the suggested RAG_MIN_SIMILARITY value in your .env.
6. Test:           pytest -v        (tests use the offline 'hash' embedder, nothing is downloaded)
7. Start the console with `uvicorn ui.app:app --reload`. The `knowledge` server
   appears with `search_policy` and `list_policy_documents`.

To confirm the RAG tool works, call `knowledge.search_policy` with
`How long do I have to return something?`. A confident result should cite
`returns_and_refunds.md` and the `Return window` heading. Then run the retrieval
evaluation in step 5 to check the full question set and out-of-scope rejection.
From PowerShell, the tool can be called through the console API:

```powershell
$body = @{
  server = "knowledge"
  tool = "search_policy"
  arguments = @{ query = "How long do I have to return something?" }
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/call `
  -Method Post -ContentType "application/json" -Body $body
```

Edit anything in knowledge/ and run `python rag/ingest.py` again: only changed files are re-embedded.
The console reset action reapplies migrations and re-indexes the knowledge base
after reseeding. If you seed manually, rerun the migration and ingestion commands.
Both the seed script and console reset recreate the demo shop data; skip them if
you need to preserve existing order data.
