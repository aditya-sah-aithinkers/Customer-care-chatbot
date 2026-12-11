# Discovered Rules

> Only hard constraints the person stated, in the initial description or in the practices-discovery interview (Q4, Q6, Q10). Conventions live in `team-practices.md`. Upstream code knowledge consulted for context: code-structure, technology-stack, dependencies, code-quality-assessment, architecture, business-overview.

## Mandated

- ALWAYS follow AI-DLC for all work in this repository.
- ALWAYS use test-driven development (the superpowers test-driven-development skill) during Code Generation.
- ALWAYS use systematic debugging (the superpowers systematic-debugging skill) for any bug before proposing a fix.
- ALWAYS run an `/impeccable` critique of the chat UI before changing it.
- ALWAYS ask the person before changing the Triage -> Policy -> Checker flow.
- ALWAYS ask the person before changing any MCP tool's inputs or outputs.
- ALWAYS keep a checklist that maps each mentor issue to the change made and the test that proves it is fixed.
- ALWAYS run the local check script (pre-commit/pre-push hook) before every squash-merge into `main`, and stop the merge when it fails.
- ALWAYS keep at least 80% line coverage on new and changed code.
- ALWAYS prove the first unit end to end with `docker compose up` plus a scripted chat question that returns a grounded policy answer before later units start.

## Forbidden

None.
