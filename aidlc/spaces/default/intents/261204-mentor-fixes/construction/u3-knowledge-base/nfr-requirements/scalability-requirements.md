# Scalability Requirements: u3-knowledge-base

Sources: `inception/requirements-analysis/requirements.md` (FR4.2, NFR8), `construction/u3-knowledge-base/functional-design/rules.md` (BR1.3, BR1.9, BR1.11) and `functional-spec.md` (W1, W2), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md` (single Postgres instance, local Docker Compose only).

The app is a single-instance local demo; there is no cloud deployment in this work (team.md Deployment). Scale here means "the knowledge base can grow without the sync becoming slow or unsafe".

| ID | Requirement | Verification |
|---|---|---|
| NFR8.4 | Sync cost grows with the number of changed files, not with the size of the knowledge base: unchanged files cost one hash comparison each (BR1.3) | Same test as NFR8.2 |
| NFR8.5 | The design holds up to at least 200 policy files and 5,000 chunks in one transaction on the reference laptop; beyond that, splitting the transaction is a later decision | Assumption, stated as such: not load-tested in this unit; revisit if the folder grows past 200 files |
| NFR8.6 | At most one ingest or sync changes the knowledge base at a time; a second run waits rather than failing (BR1.11). Readers (the knowledge MCP server) are never blocked by a sync: they see the old or the new chunks, never a mix | Test: two runs started together both finish, and the chunk set equals that of one run |
