# Research: project structure and competitors

Closes mentor issues 7 and 13. **Source note:** written from general knowledge of these projects
and products (as of 2026), without a fresh web search, to save usage. Details such as prices or
exact folder names may have changed; check them before relying on them.

## Open-source project layouts

| Project | Layout | What we take |
|---|---|---|
| FastAPI full-stack template (`fastapi/full-stack-fastapi-template`) | `backend/` and `frontend/` side by side, `docker-compose.yml` at the root, `scripts/`, CI at the root | The overall shape: one folder per deployable, Compose and scripts beside them |
| Cookiecutter Django / Python service templates | an app package with a tests folder beside it, a docs folder, a requirements or lock file | Tests next to the package; pinned dependencies; docs folder |
| Turborepo / Nx monorepos | `apps/<name>` and `packages/<name>`, shared tooling at the root | Considered; too much tooling for two apps in two languages |

**Decision (first, since reversed):** keep the "apps side by side" layout (backend, frontend,
infra, docs and scripts inside a support-agent folder) with CI and AI-DLC records at the
repository root. It matches the FastAPI template that most Python + React teams know, and it
needs no extra build tool.

**Update 2026-12-11:** the decision to keep the support-agent folder was reversed. The reviews
asked for `backend/`, `frontend/`, `infra/` and `docs/` at the top of the repository, so they now
sit there, beside `scripts/` and `README.md`. The "apps side by side" layout itself is unchanged,
and the folder map is in the root `README.md`.

## Competitors (AI customer support)

| Product | What it does | Lesson for us |
|---|---|---|
| Intercom Fin | LLM agent answering from a help centre, hands over to people, charged per resolution | Answers must be grounded in the shop's own content; clear hand-over to a human |
| Zendesk AI agents | Bots inside the ticketing system, intent detection, macros | Triage first; tickets as the fallback path |
| Ada | No-code automated support, actions through API integrations | Actions (refunds, order lookups) matter as much as answers; integrations are tools |
| Gorgias | E-commerce helpdesk tied to Shopify order data | Order context in every answer; refunds and returns are the common case |
| Tidio (Lyro) | Low-cost chat widget with an AI answerer for small shops | Small shops need low setup effort and a cheap model path |

## What this means for us

- Our differentiator is the **Checker**: replies are verified against tool results before they
  are sent, where most products rely on retrieval alone.
- Keep the customer view minimal (chat first); operator tools stay hidden (mentor issue 16).
- A ticket for a human is the safe fallback, as in every product above.
- Use MCP tools for actions so new integrations do not change the agent code.
