# Performance Requirements: u3-knowledge-base

Sources: `inception/requirements-analysis/requirements.md` (NFR8 start-up time, NFR4 readiness), `construction/u3-knowledge-base/functional-design/functional-spec.md` (W1 ingest, W2 kb-sync, W3 Reset) and `rules.md` (BR1.3, BR2.1, BR1.12), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md` (fastembed default embedder, pgvector). The knowledge folder holds 7 Markdown files (about 9 KB) today.

No question was needed: the knowledge base is small, and the targets below follow from the existing NFR8 budget and from unchanged files not being re-embedded (BR1.3).

| ID | Requirement | Verification |
|---|---|---|
| NFR8.1 | First start keeps its NFR8 budget: start-up still ingests only when `kb_chunks` is empty (BR1.12), so the backend is ready within 3 minutes of `docker compose up` with built images on the reference laptop | The skeleton check (`scripts/verify.sh`) records the start-up time, as in u1 |
| NFR8.2 | A plain ingest or kb-sync with no changed file re-embeds nothing: it compares stored hashes and embedder only (BR1.3) and finishes within 10 seconds for the current 7 files | Test: a second run reports `re-indexed 0`, `added 0` and calls the embedder zero times |
| NFR8.3 | A kb-sync that changes one file re-embeds only that file's chunks | Test: after editing one file, the report shows `re-indexed 1` and the embedder is called only for that file's chunks |
| NFR4.1 | Reset no longer runs ingest (BR2.1), so its duration drops by the ingest time; the chunk-count read it adds is one `count(*)` query | Test: Reset does not call the ingest script (stubbed command runner records the calls) |
