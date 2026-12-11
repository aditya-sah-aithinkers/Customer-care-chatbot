# Reliability Requirements: u3-knowledge-base

Sources: `inception/requirements-analysis/requirements.md` (FR4.1-FR4.3, FR5.3, NFR8, NFR9), `construction/u3-knowledge-base/functional-design/rules.md` (BR1.1, BR1.5-BR1.12, BR2.1-BR2.3) and `functional-spec.md` (W1-W3, state diagram).

| ID | Requirement | Verification |
|---|---|---|
| NFR8.7 | Policy answers survive removal of the source files and any number of Resets: only kb-sync removes chunks (BR1.1, BR2.1) | End-to-end test: remove files -> ask -> Reset -> ask, grounded answer both times (FR4.1) |
| NFR8.8 | A run that fails part way (database error, embedder error) leaves the knowledge base exactly as before and exits non-zero with the error (BR1.9) | Test: an embedder that raises on the second file; chunk set unchanged afterwards |
| NFR8.9 | One unreadable or empty file never stops the run and never loses that file's stored chunks (BR1.6, BR1.7) | Test with one bad and one empty file among good ones |
| NFR8.10 | One unreadable policy file never stops start-up; the file is named in the start-up log and the app becomes ready (BR1.12) | Test on `init_db.run` with a bad file in an empty knowledge base |
| NFR8.11 | Reset either restores the shop data and reports success, or names the failing step and does not report success (BR2.3); it never leaves the knowledge base changed | Tests: stubbed failing seed step; chunk count before = after |
| NFR8.12 | Exit codes are reliable for scripts: 0 = all files processed, 1 = refused or a file skipped, 2 = usage error (for example `--rebuild` without `--sync`), 3 = run failed and rolled back (the command catches the error, prints it and exits 3, so an uncaught crash is never mistaken for a refusal) | Tests per case through `task.sh kb-sync` |
