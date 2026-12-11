# External Dependency Map

A **Bolt** is one build pass over one unit of work, ending in merged, running code. The work is built by the AI developer agent with you; nothing depends on another team. The items below are outside the codebase and can hold a Bolt up.

| Dependency | Owner | Needed by | Lead time | If it slips |
|---|---|---|---|---|
| Docker Desktop running (Compose v5 installed on this machine) | You | B1-B7 (skeleton check on every merge) | None (installed) | Backend unit tests still run against a local Postgres; the skeleton check and merge wait until Docker is back |
| LLM provider key in `support-agent/.env` (Gemini and Groq keys present) | You | B1 skeleton check; every merge after B2 | None (present) | Switch provider in `.env`; scripted-LLM tests keep logic covered; the end-to-end proof waits |
| GitHub repository for `main` and Actions CI | You | B2 (CI workflow), after that every push | Minutes (create repo, push) | CI is a safety net only (team.md); the local check remains the gate, so no Bolt is blocked |
| LLM key as a GitHub Actions secret | You | CI skeleton job (B2 on) | Minutes | CI skips the skeleton job with a visible notice; it still runs locally before each merge |
| `/impeccable` skill available in Claude Code | You | B4 critique (FR7.1) | None if installed | B4's UI changes wait until the critique exists (project.md Mandated) |
| Public reference support-chat UIs and competitor product pages | Public web | B4 design research note; B7 research note | None | Use documented screenshots/notes already gathered; note the gap |
