# Observability Requirements: u3-knowledge-base

Sources: `inception/requirements-analysis/requirements.md` (FR4.3, NFR9), `construction/u3-knowledge-base/functional-design/rules.md` (BR1.8, BR1.12, BR2.2, BR2.3) and `functional-spec.md` (report format in W2).

No metrics, tracing or alerting are added: the app is a local demo with no monitoring stack (team.md Deployment). Observability for this unit means the report and log lines below.

| ID | Requirement | Verification |
|---|---|---|
| NFR9.2 | Every ingest or sync prints the report of `functional-spec.md` W2: mode, embedder, added, re-indexed, unchanged, removed, skipped, chunks now, then one line per skipped file, orphaned source and refusal (BR1.8) | Tests on the printed report |
| NFR9.3 | Start-up logs the ingest result in the existing `component=init event=ingested ...` line, now with `added`, `skipped` and the skipped file names; no line is dropped (BR1.12) | Test on `init_db` log output |
| NFR9.4 | Reset logs one line per step (`component=reset event=step_ok step=<name>` / `event=step_failed step=<name> error=...`) and the knowledge line it returns (BR2.2, BR2.3) | Test with caplog on a stubbed Reset |
| NFR9.5 | Nothing in this unit swallows an exception: a skipped file is reported with its reason, and any other error is raised and ends the run with a non-zero exit | Review; tests NFR8.8, NFR8.9 |
