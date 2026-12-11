# Functional Specification: u3-knowledge-base

Sources: `inception/units-generation/unit-of-work.md` (U3), `inception/units-generation/unit-of-work-story-map.md` (FR3.2, FR4.1-FR4.3, FR5.3), `inception/requirements-analysis/requirements.md`, answers Q1-Q6 in `functional-design-questions.md`; data shape in `entities.md`, decision logic in `rules.md`. There is no `stories.md` and no `components.md`; the existing code (`rag/ingest.py`, `app/api/admin.py`, `scripts/task.sh`) is the de-facto domain design.

Fixed boundaries: the `knowledge` MCP server's tool inputs and outputs, the Triage -> Policy -> Checker flow and the `POST /api/reset` response shape do not change.

## W1. Ingest (add and update only)

Run: `python rag/ingest.py` (by hand after editing a policy). At first start, `init_db` runs it only when `kb_chunks` is empty; a skipped file is reported but does not stop start-up (BR1.12).

1. Look for `.md` files in the knowledge folder (missing folder = no files).
2. Wait for any other run to finish (BR1.11). For each file, in name order, classify it (`PolicyFile.state`):
   - unreadable or empty -> add to `skipped` with its reason; keep its chunks (BR1.6, BR1.7).
   - readable -> chunk it and compare with the stored chunks: add (BR1.4), re-index (BR1.3) or leave unchanged.
3. Find sources that have chunks but no file; list them as `orphaned` and keep them (BR1.1).
4. Commit everything in one transaction (BR1.9).
5. Print the report (BR1.8). Exit 0, or 1 when any file was skipped (BR1.6).

## W2. kb-sync (the only path that removes chunks)

Run: `python rag/ingest.py --sync [--allow-empty]`, or `bash scripts/task.sh kb-sync [--allow-empty]` (BR3.1).

Option: `--rebuild` re-embeds every file; it is accepted only with `--sync` (plain `--rebuild` is refused, BR1.10).

1. Classify the files (W1 step 2). If no file is readable (folder missing, no `.md` file, or only unreadable or empty files) and `--allow-empty` is absent: remove nothing, set `refused` ("no readable policy file in <path>; pass --allow-empty to empty the knowledge base"), print the report, exit 1 (BR1.5).
2. Otherwise do W1 steps 2-3, but delete the chunks of every orphaned source and count it in `removed` (BR1.2). A skipped file is not orphaned: its chunks stay.
3. Commit in one transaction (BR1.9); print the report; exit 0, or 1 when any file was skipped.

Report format (one block, same for both modes):

```
Embedder: <name>  Mode: <ingest|sync>
added <a> | re-indexed <r> | unchanged <u> | removed <d> | skipped <s> | chunks now <n>
skipped: <file> (<reason>)            # one line each, if any
no file (run kb-sync to remove): <source>   # ingest mode, if any
refused: <reason>                     # if refused
```

## W3. Reset

Run: `POST /api/reset`.

1. Refuse with 409 if a reset is running or a reply is being written (unchanged).
2. Run `db/seed.py`, then `db/apply_migrations.py`, each with the backend folder as working folder (BR2.1).
3. If a step fails: HTTP 500 with the existing error body, message `Reset failed at step <seed|migrations>: <output>`; no success (BR2.3).
4. Do not run ingest. Read the chunk count and set `knowledge` to `knowledge base unchanged: <n> chunks`, or `knowledge base unchanged (chunk count unavailable: <error>)` when the count cannot be read (BR2.1, BR2.2). Reset never touches `kb_chunks`, so it cannot conflict with a running sync.
5. Restart the MCP servers, end the chats, respond with the same fields as today.

## State: a knowledge source across runs

```mermaid
stateDiagram-v2
    [*] --> Stored: ingest or sync, file readable (add)
    Stored --> Stored: ingest or sync, file changed (re-index) or same (unchanged)
    Stored --> Kept: file unreadable or empty (skipped)
    Kept --> Stored: file readable again
    Stored --> Orphaned: file deleted
    Orphaned --> Orphaned: ingest or Reset (kept, listed)
    Orphaned --> [*]: kb-sync (removed)
    Orphaned --> Stored: file restored
```

Text version: a source is stored when its file is ingested. Changing the file re-indexes it. An unreadable or empty file keeps the old chunks. Deleting the file leaves the chunks in place through ingest and Reset (they are listed as having no file). Only `kb-sync` removes them.

## Entity relationships (derived from `entities.md`)

```mermaid
erDiagram
    PolicyFile ||--o{ KnowledgeChunk : "name = source"
    SyncReport ||--o{ PolicyFile : "reports on"
```

## Rules summary (derived from `rules.md`)

| Workflow | Rules |
|---|---|
| W1 Ingest | BR1.1, BR1.3, BR1.4, BR1.6, BR1.7, BR1.8, BR1.9, BR1.11, BR1.12 |
| W2 kb-sync | BR1.2, BR1.5, BR1.6-BR1.11, BR3.1 |
| W3 Reset | BR2.1, BR2.2, BR2.3 |

## Acceptance scenarios (tests in Code Generation)

| Scenario | Expected | Covers |
|---|---|---|
| Ingest, remove every policy file, ask a policy question through the full chat pipeline (scripted LLM, real retrieval) | Checker approves; reply cites a stored passage | FR4.1, Q5 |
| Same, then Reset, ask again | Chunk count unchanged; grounded answer again | FR4.1, BR2.1 |
| Add a new policy file, kb-sync, ask a question only it answers | Grounded answer from the new file | FR4.2, BR1.4 |
| Delete a policy file, kb-sync, ask a question only it answered | Its chunks are gone; not answered from it | FR4.2, BR1.2 |
| kb-sync with an empty folder, without and with `--allow-empty` | Refused and unchanged; then emptied | FR4.2, BR1.5 |
| kb-sync where every file is unreadable or empty, without `--allow-empty` | Refused; nothing removed | FR4.2, BR1.5 |
| `--rebuild` without `--sync`; then `--sync --rebuild` | Refused; then every file re-embedded under the sync rules | FR4.2, BR1.10 |
| First start with one unreadable file | Others loaded; file named; start-up continues | FR4.2, BR1.12 |
| One unreadable and one empty file among good ones | Others processed; both named; chunks kept; exit 1 | FR4.3, BR1.6, BR1.7 |
| Plain ingest after deleting a file | Chunks kept; source listed as having no file | BR1.1, Q6 |
| Reset with a failing seed step | Error names the step; no success | FR5.3, BR2.3 |
| `task.sh kb-sync` | Runs the sync; exit code passed through | FR3.2, BR3.1 |

Retrieval changes also run `rag/eval_retrieval.py --verbose` (team practice).
