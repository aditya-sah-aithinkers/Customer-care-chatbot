# Entities: u3-knowledge-base

Sources: `inception/units-generation/unit-of-work.md` (U3), `inception/requirements-analysis/requirements.md` (FR3.2, FR4.1-FR4.3, FR5.3), answers Q1-Q6 in `functional-design-questions.md`, and the existing code (`rag/ingest.py`, `app/api/admin.py`, `db/migrations/003_knowledge_base.sql`, `docs/api-contract.md`). There is no `components.md`; the existing code structure stands in for the domain design. `KnowledgeChunk` and `ResetResult` already exist and keep their shape; `PolicyFile` and `SyncReport` describe behaviour this unit adds. No new database table or column.

```yaml
entities:
  - name: PolicyFile
    description: A Markdown policy document in the knowledge folder, as one ingest or sync run sees it. Not stored; read at run time only.
    attributes:
      - { name: name, type: string, required: true, unique: true, constraints: "file name ending in .md; the chunk source key" }
      - { name: state, type: enum, required: true, allowed: [readable, unreadable, empty],
          constraints: "unreadable = cannot be opened or decoded as UTF-8; empty = no characters other than whitespace" }
      - { name: content, type: text, required: false, constraints: "present only when state is readable" }
    relationships:
      - { to: KnowledgeChunk, cardinality: "1 to 0..n", direction: "PolicyFile.name = KnowledgeChunk.source" }

  - name: KnowledgeChunk
    description: One searchable passage stored in the knowledge base (kb_chunks). The only source policy answers are read from.
    attributes:
      - { name: source, type: string, required: true, constraints: "the PolicyFile name it came from" }
      - { name: position, type: integer, required: true, min: 0 }
      - { name: heading, type: string, required: true }
      - { name: content, type: text, required: true }
      - { name: content_hash, type: string, required: true, constraints: "hash of heading and content" }
      - { name: embedder, type: string, required: true, constraints: "name of the embedding provider used" }
      - { name: embedding, type: vector, required: true }
    constraints:
      - "(source, position) is unique"
      - "chunks of one source are replaced together, never partly"

  - name: SyncReport
    description: The result of one ingest or sync run, printed by the command and used for its exit code.
    attributes:
      - { name: mode, type: enum, required: true, allowed: [ingest, sync] }
      - { name: embedder, type: string, required: true }
      - { name: added, type: integer, required: true, min: 0, constraints: "files with no chunks before this run" }
      - { name: reindexed, type: integer, required: true, min: 0, constraints: "files whose chunks were replaced" }
      - { name: unchanged, type: integer, required: true, min: 0 }
      - { name: removed, type: integer, required: true, min: 0, constraints: "sources whose chunks were deleted; always 0 in ingest mode" }
      - { name: skipped, type: list of string, required: true, constraints: "names of unreadable or empty files, each with its reason" }
      - { name: orphaned, type: list of string, required: true, constraints: "sources with chunks but no file; listed in ingest mode, removed in sync mode" }
      - { name: refused, type: string, required: false, constraints: "reason the run removed nothing (empty or missing folder without confirmation)" }
      - { name: chunks_total, type: integer, required: true, min: 0, constraints: "chunks in the knowledge base after the run" }
    relationships:
      - { to: PolicyFile, cardinality: "1 to 0..n", direction: "reports on the files of one run" }

  - name: ResetResult
    description: The response of POST /api/reset. Shape unchanged (docs/api-contract.md).
    attributes:
      - { name: success, type: boolean, required: true }
      - { name: seed, type: text, required: true }
      - { name: migration, type: text, required: true }
      - { name: knowledge, type: text, required: true, constraints: "now states the knowledge base was left unchanged and its chunk count (Q1)" }
      - { name: servers, type: map, required: true }
      - { name: chats_ended, type: integer, required: true, min: 0 }
      - { name: elapsed_ms, type: integer, required: true, min: 0 }
```

## Summary

| Entity | Stored? | Change in this unit |
|---|---|---|
| PolicyFile | No (read per run) | New view: readable / unreadable / empty |
| KnowledgeChunk | Yes (`kb_chunks`) | Unchanged shape; only `--sync` may delete rows |
| SyncReport | No (printed) | New: counts, skipped files, orphaned sources, refusal |
| ResetResult | No (HTTP response) | Same fields; `knowledge` now says "unchanged" with the chunk count |
