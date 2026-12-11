# Business Rules: u3-knowledge-base

Sources: `inception/requirements-analysis/requirements.md` (FR3.2, FR4.1-FR4.3, FR5.3), `inception/units-generation/unit-of-work.md` (U3), answers Q1-Q6 in `functional-design-questions.md`, entities in `entities.md`.

```yaml
rules:
  - id: BR1.1
    statement: Plain ingest never deletes chunks of a source that has no file.
    category: constraint
    applies_to: [KnowledgeChunk, SyncReport]
    trigger: ingest run without the sync option
    logic: IF a source has chunks AND no PolicyFile has that name THEN keep its chunks AND list the source in SyncReport.orphaned
    violation: a policy answer disappears because a file was removed (mentor #23)
    source: [FR4.1, FR4.2, Q6]
  - id: BR1.2
    statement: Only a sync run removes the chunks of sources with no file.
    category: policy
    applies_to: [KnowledgeChunk, SyncReport]
    trigger: ingest run with the sync option
    logic: IF mode is sync AND a source has chunks AND no PolicyFile has that name AND BR1.5 does not refuse THEN delete all its chunks AND count it in SyncReport.removed
    violation: stale passages keep being cited after their policy was deleted
    source: [FR4.2]
  - id: BR1.3
    statement: A file whose chunk hashes or embedder differ from what is stored is re-indexed as a whole; an identical file is left untouched.
    category: calculation
    applies_to: [PolicyFile, KnowledgeChunk]
    trigger: any run, per readable file
    logic: IF the stored (position, content_hash) list equals the new one AND every stored chunk has the current embedder THEN count unchanged ELSE replace all its chunks AND count reindexed
    violation: edited policies answer with old text, or a run re-embeds everything
    source: [FR4.2]
  - id: BR1.4
    statement: A readable file with no stored chunks is added.
    category: policy
    applies_to: [PolicyFile, KnowledgeChunk]
    trigger: any run, per readable file
    logic: IF a readable PolicyFile has no chunks THEN insert its chunks AND count added
    violation: a new policy is never answerable
    source: [FR4.2]
  - id: BR1.5
    statement: A sync that finds no readable policy file removes nothing unless explicitly confirmed.
    category: validation
    applies_to: [SyncReport]
    trigger: sync run where the folder is missing, holds no .md file, or holds only unreadable or empty files
    logic: IF mode is sync AND zero files are readable AND the confirmation flag is absent THEN remove nothing, set SyncReport.refused with the reason AND exit non-zero
    violation: a wrong path, an accidental delete or a folder of broken files empties the knowledge base
    source: [FR4.2]
  - id: BR1.6
    statement: A file that cannot be read is skipped without stopping the run, keeps its stored chunks, is named in the report, and makes the run exit non-zero.
    category: validation
    applies_to: [PolicyFile, SyncReport]
    trigger: any run, per file
    logic: IF a PolicyFile cannot be opened or decoded as UTF-8 THEN keep its chunks, add it with its reason to SyncReport.skipped, continue with the other files AND exit non-zero at the end
    violation: one bad file aborts the whole load, or silently loses its policy
    source: [FR4.3, Q3]
  - id: BR1.7
    statement: A file with no content other than whitespace is handled like an unreadable file.
    category: validation
    applies_to: [PolicyFile, SyncReport]
    trigger: any run, per file
    logic: IF a PolicyFile is empty THEN apply BR1.6 with reason "empty"
    violation: saving an empty file by mistake wipes a policy on the next sync
    source: [FR4.3, Q4]
  - id: BR1.8
    statement: Every run reports how many files were added, re-indexed, unchanged and removed, names each skipped file and orphaned source, and gives the chunk total.
    category: policy
    applies_to: [SyncReport]
    trigger: end of every run
    logic: IF a run ends (completed or refused) THEN print the SyncReport
    violation: operators cannot tell what a sync did
    source: [FR4.3]
  - id: BR1.9
    statement: A run applies all its changes in one transaction; if it fails part way, the knowledge base is as it was before.
    category: constraint
    applies_to: [KnowledgeChunk]
    trigger: any run
    logic: IF an error other than a skipped file occurs THEN roll back every change of the run AND exit non-zero with the error
    violation: a half-synced knowledge base answers from a mix of old and new text
    source: [FR4.2]
  - id: BR1.10
    statement: A full rebuild (re-embed every file) is only a kind of sync and follows every sync rule.
    category: policy
    applies_to: [KnowledgeChunk, SyncReport]
    trigger: ingest run with the rebuild option
    logic: IF the rebuild option is given without the sync option THEN refuse and exit non-zero ELSE treat every readable file as changed (BR1.3) under BR1.2, BR1.5, BR1.6, BR1.7 and BR1.9
    violation: the old rebuild option wipes the knowledge base outside kb-sync and its guard
    source: [FR4.2]
  - id: BR1.11
    statement: Two runs that change the knowledge base never overlap; a second run waits for the first.
    category: constraint
    applies_to: [KnowledgeChunk]
    trigger: ingest or sync started while another is running
    logic: IF a run is in progress THEN the next run waits until it ends before reading the stored chunks
    violation: two runs interleave and leave duplicate or missing chunks
    source: [FR4.2]
  - id: BR1.12
    statement: First start loads the policy files with plain ingest only when the knowledge base is empty, and a skipped file does not stop start-up.
    category: policy
    applies_to: [KnowledgeChunk, SyncReport]
    trigger: database initialisation at start-up
    logic: IF kb_chunks is empty THEN run plain ingest AND print its report; a skipped file is reported but start-up continues ELSE load nothing
    violation: start-up removes chunks, or one bad policy file stops the whole app
    source: [FR4.2]
  - id: BR2.1
    statement: Reset restores shop data only; it runs its scripts from the backend folder and never runs ingest or changes the knowledge base.
    category: policy
    applies_to: [ResetResult, KnowledgeChunk]
    trigger: POST /api/reset
    logic: IF Reset runs THEN run the seed and migration scripts with the backend folder as working folder AND do not run ingest
    violation: Reset empties or changes the knowledge base (mentor #23)
    source: [FR4.1, FR5.3, Q1]
  - id: BR2.2
    statement: The Reset response keeps its shape; its knowledge field says the knowledge base was left unchanged and gives the chunk count.
    category: policy
    applies_to: [ResetResult]
    trigger: successful Reset
    logic: IF Reset succeeds THEN knowledge = "knowledge base unchanged: <n> chunks"; IF the count cannot be read THEN knowledge = "knowledge base unchanged (chunk count unavailable: <error>)" and Reset still succeeds
    violation: the REST contract changes without contract-first update
    source: [FR5.3, Q1]
  - id: BR2.3
    statement: A failing Reset step is reported with the step and its error, never as success.
    category: validation
    applies_to: [ResetResult]
    trigger: a Reset script exits non-zero or cannot start
    logic: IF a step fails THEN respond with HTTP 500 and the existing error body, its message "Reset failed at step <seed|migrations>: <output>" AND do not report success
    violation: the demo looks reset when it is not
    source: [FR5.3]
  - id: BR3.1
    statement: The task runner's kb-sync target runs the sync and passes its exit code through.
    category: policy
    applies_to: [SyncReport]
    trigger: bash scripts/task.sh kb-sync [--allow-empty]
    logic: IF kb-sync runs THEN run ingest in sync mode from the backend folder, forward the confirmation flag when given, AND exit with its exit code
    violation: the documented target does nothing or hides a failed sync
    source: [FR3.2, FR4.2]
```

## Summary

| ID | Rule | Source |
|---|---|---|
| BR1.1 | Plain ingest never deletes; lists orphaned sources | FR4.1, FR4.2, Q6 |
| BR1.2 | Only sync removes chunks of deleted files | FR4.2 |
| BR1.3 | Changed file re-indexed whole; identical file untouched | FR4.2 |
| BR1.4 | New file added | FR4.2 |
| BR1.5 | Sync with no readable file refused unless confirmed | FR4.2 |
| BR1.6 | Unreadable file skipped, kept, named; exit non-zero | FR4.3, Q3 |
| BR1.7 | Empty file handled as unreadable | FR4.3, Q4 |
| BR1.8 | Report counts, skipped, orphaned, total | FR4.3 |
| BR1.9 | One transaction per run | FR4.2 |
| BR1.10 | Rebuild only with sync, under every sync rule | FR4.2 |
| BR1.11 | Runs never overlap; the second waits | FR4.2 |
| BR1.12 | First start: plain ingest only when empty; skipped file does not stop start-up | FR4.2 |
| BR2.1 | Reset restores shop data only, never ingests | FR4.1, FR5.3, Q1 |
| BR2.2 | Reset response shape kept; knowledge says unchanged | FR5.3, Q1 |
| BR2.3 | Failing Reset step reported, never success | FR5.3 |
| BR3.1 | `task.sh kb-sync` runs sync, passes exit code | FR3.2, FR4.2 |
