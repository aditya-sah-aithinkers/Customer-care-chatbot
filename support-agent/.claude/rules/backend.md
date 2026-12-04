---
paths:
  - "backend/**"
---

# Backend Rules

- Keep `backend/app/main.py` as pure wiring (lifespan, CORS, routers). Never add business logic or SQL there.
- Keep `backend/agent/` independent of `backend/app/` so `agent/` stays reusable from CLI (`agent/chat.py`) and HTTP (`app/api/chat.py`).
- Every new API endpoint must update `docs/api-contract.md` and have a matching Pydantic schema in `backend/app/schemas.py`.
- Never execute client-supplied SQL; `db_viewer.py` only serves whitelisted views from `DB_TABLES`.
- Always route multi-turn conversation history through `ContextManager.fit_messages()`.
