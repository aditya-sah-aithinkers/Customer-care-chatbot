# Requirements Analysis Questions

## Question 1: The app's agent instruction files

`support-agent/AGENTS.md` and `support-agent/CLAUDE.md` hold instructions for coding agents. Where should they go?

A. Move both to the top of the project, unchanged apart from paths (Recommended)
B. Move them into `docs/` and keep a short `CLAUDE.md` at the top that points to them
X. Other (please specify)

[Answer]: A

## Question 2: Local files left behind

Files git does not track (`.env`, `.venv`, `node_modules`, caches, the installed design skill) do not move by themselves. What should happen to the old `support-agent/` folder?

A. Move `.env`, the design skill and `node_modules`, rebuild `.venv`, then delete the old folder with its leftover caches (Recommended)
B. Move what is needed but leave the old folder for you to delete
X. Other (please specify)

[Answer]: A

## Question 3: Team notes that name `support-agent/`

Your AI-DLC team notes (`aidlc/spaces/default/memory/team.md`) tell agents to work inside `support-agent/`. Should those paths be updated?

A. Yes, update only the paths, with no change to any rule (Recommended)
B. No, leave the team notes as they are
X. Other (please specify)

[Answer]: A

## Consolidated Summary Confirmation

- Move everything in `support-agent/` to the top of the project, with no change in behaviour.
- `AGENTS.md` and `CLAUDE.md` move to the top; the app's agent rules join the existing `.claude/rules/`.
- Your database data is kept by fixing the Docker project name to `support-agent`.
- Move `.env`, the design skill and `node_modules`, rebuild `.venv`, then delete the old `support-agent/` folder.
- Update only the paths in the team notes; no rule changes.
- Add a short structure map to `README.md`.
- Proof: the full check passes with the same test count and no new skips, and the Docker app answers one chat question.
- Commit locally, nothing pushed.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
