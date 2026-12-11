# Requirements Analysis Questions: folder structure refactor

## Q1. [developer] The earlier restructure is still uncommitted

Many file moves are staged but not committed. Committing them first gives a clean point to go back to if a later step breaks something. How should this be handled?

A. Commit them on `main` first, as their own commit, without pushing
B. Commit them on `main` first and push to GitHub
C. Do not commit anything; I will commit myself
X. Other (please specify)

[Answer]: A. In their words: "see it's just a project and dose'nt require a repo as it is a demo project but if you want you can commit locally "

## Q2. [developer] How far the "nothing broke" check should go

The local check script runs the tests, type check and build. A Docker run with a real chat question also proves the app starts and answers, but it uses your LLM API key.

A. Local check script and a Docker run with one scripted chat question
B. Local check script and a Docker build and start, with no chat question
C. Local check script only
X. Other (please specify)

[Answer]: A

## Q3. [developer] The second planning file

`support-agent/docs/ai-dlc/work-plan.md` sits beside the AI-DLC records, but `AGENTS.md` and your team rules point to it by name. What should happen to it?

A. Keep it where it is and add one line saying what it is for
B. Move it to `support-agent/docs/work-plan.md` and update every reference
C. Delete it and rely on the AI-DLC records
X. Other (please specify)

[Answer]: A

## Consolidated Summary Confirmation

Does this all look correct before I generate the artifact?

- Goal: raise the folder structure to about 9/10 without changing how the app behaves.
- Work: add `.dockerignore`, move retrieval code into `rag/`, make the backend a proper package without `sys.path` patches, move `tests/repo/` next to `scripts/`, tidy `frontend/src`, and keep one clear planning note.
- Commit the staged restructure on `main` first, locally, with no push.
- Proof: the local check script, then a Docker run with one scripted chat question.
- Keep `docs/ai-dlc/work-plan.md` and add one line saying what it is for.
- Unchanged: HTTP API, MCP tool inputs and outputs, the Triage, Policy, Checker flow.

- Looks correct
- Request changes

[Answer]: Looks correct
