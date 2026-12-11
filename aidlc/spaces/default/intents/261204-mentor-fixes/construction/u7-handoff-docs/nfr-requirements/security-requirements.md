# Security Requirements: u7-handoff-docs

Sources: `inception/requirements-analysis/requirements.md` (NFR1, NFR5, NFR7), `construction/u7-handoff-docs/functional-design/rules.md` (BR1.1-BR7.1).

No questions were needed. This unit is documentation plus two backend tests, so only the security, reproducibility and test-quality NFRs apply.

| ID | Requirement | Verification |
|---|---|---|
| NFR5.30 | No doc contains a real secret, token or API key. Examples use placeholders such as `<OPERATOR_TOKEN>` and `sk-...` only. | A docs test greps the new docs for key patterns (`sk-[A-Za-z0-9]{20,}`, `OPERATOR_TOKEN=` followed by 32+ characters) and fails on a match |
| NFR5.31 | The operations guide states that operator mode is off by default. It also states that the token comes only from the environment, must be at least 32 characters, and is sent as a Bearer header. It names `docker-compose.operator.yml` and `nginx.local.conf` as local-only. | Docs test asserts the operations guide contains `OPERATOR_MODE`, `32`, `Bearer`, `docker-compose.operator.yml` and `nginx.local.conf` |
| NFR5.32 | The cloud plan keeps secrets in a managed secrets store, never in images or the repository, and puts production behind a manual approval. | Docs test asserts the cloud plan has `Secrets` and `Rollback` sections and the word `approval` |
