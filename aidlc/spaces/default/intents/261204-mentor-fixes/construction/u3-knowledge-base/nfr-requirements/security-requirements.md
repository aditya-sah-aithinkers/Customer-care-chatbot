# Security Requirements: u3-knowledge-base

Sources: `inception/requirements-analysis/requirements.md` (FR4.1-FR4.3, FR5.3, NFR1, NFR5, NFR9), `construction/u3-knowledge-base/functional-design/rules.md` (BR1.5, BR1.6, BR1.9, BR1.10, BR2.1-BR2.3) and `functional-spec.md` (W1-W3), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, construction phase rules (no hardcoded secrets, validate input at boundaries).

This unit adds no endpoint and no new input from the browser: `kb-sync` is a command run by a developer or operator on the host or in the backend container. Protecting the operator endpoints, including Reset, is u5-operator-security's job (NFR5).

| ID | Requirement | Verification |
|---|---|---|
| NFR5.1 | `kb-sync` is not reachable over HTTP: no endpoint, button or MCP tool starts it (Q2) | Test: the app's route table has no sync route; the knowledge MCP tool list is unchanged |
| NFR5.2 | The knowledge base cannot be emptied by accident: a sync with no readable file removes nothing without `--allow-empty` (BR1.5), and `--rebuild` is refused without `--sync` (BR1.10) | Tests for both refusals |
| NFR5.3 | Ingest reads only `*.md` files directly inside the configured knowledge folder; it never follows a path from file content and never executes file content | Test: a `.md` file in a subfolder and a non-`.md` file are ignored |
| NFR5.4 | Policy text is passed to SQL only as bound parameters, never formatted into the statement | Review of the new ingest code; existing pattern kept |
| NFR5.5 | Reset error messages name the failing step and the script output, trimmed to the last 1500 characters as today, and contain no environment values (the database URL is never printed) | Test: a failing step's message names the step; with `DATABASE_URL` set to a fake URL holding a password and a stub step that prints nothing, the error message does not contain that password |
| NFR9.1 | A refused sync, a skipped file and a removed source each produce a line in the report naming the file or source and the reason (BR1.6, BR1.8) | Tests on the report |
| NFR1.1 | New and changed code in this unit reaches 80% changed-line coverage, checked by `check.sh --full` (u2) | `check.sh --full` diff-coverage step |

## Threat Notes

- **Accidental or malicious emptying of the knowledge base** (deleted folder, wrong path, broken files): blocked by BR1.5 and BR1.10; removal needs an explicit flag on a host command.
- **Half-applied sync** leaving answers from mixed text: one transaction per run (BR1.9) and no overlap (BR1.11).
- **Poisoned policy file** (someone edits a policy to say something false): out of scope; policy files are trusted content in the repository and changes show in git. The Checker still grounds answers in the stored passages.
- **Reset as a denial of service**: Reset is an operator endpoint guarded by u5.
