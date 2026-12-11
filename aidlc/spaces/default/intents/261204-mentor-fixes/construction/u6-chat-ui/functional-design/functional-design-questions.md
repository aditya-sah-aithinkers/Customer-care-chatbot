# Functional Design Questions: u6-chat-ui

Sources:
- `inception/units-generation/unit-of-work.md` (U6)
- `inception/requirements-analysis/requirements.md` (FR1.4, FR5.4, FR7.1-FR7.5, NFR3)
- `project.md`, which says "ALWAYS run an `/impeccable` critique of the chat UI before changing it"
- the frontend in `support-agent/frontend/src/` (`pages/SupportChatPage.tsx`, `components/{chat,inspector,layout,modals}`, `hooks/`, `api/client.ts`)
- u4's `SESSION_NOT_FOUND` contract and u5's `GET /api/operator/status` contract in `docs/api-contract.md`

There is no `components.md`; the existing frontend is the domain design.

## Q1. The `/impeccable` skill is not installed in this environment. How should the required critique (FR7.1) be done?
A. I write the critique of the current UI myself, using the same lenses (first screen, hierarchy, typography, colour and contrast, operator clutter, accessibility). It is saved, dated, to `docs/design/` before any UI change, and it records that `/impeccable` was not available (Recommended)
B. You install `/impeccable` and run it first; u6 waits for it
X. Other (please specify)

[Answer]: X. The person: "download impecccable if it's a really imp check else skip". The tool itself is not essential: FR7.1 (mentor #17) needs a dated critique file before UI changes, not that specific tool, so /impeccable is not installed and a short critique is written instead (as in A), noting this

## Q2. How are the 3-5 reference support-chat interfaces for the research note (FR7.2) chosen?
A. Five well-known ones (Intercom Messenger, Zendesk Web Widget, Crisp, Help Scout Beacon, Shopify Inbox), described from general knowledge without web browsing to save tokens. The note says so (Recommended)
B. Researched on the web, with links and screenshots described
X. Other (please specify)

[Answer]: A

## Q3. Which typeface (FR7.4)?
A. Inter, self-hosted through the `@fontsource/inter` package, with the fallback `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` (Recommended)
B. Another face (please specify)
X. Other (please specify)

[Answer]: A

## Q4. When the backend answers 404 `SESSION_NOT_FOUND` (u4), what does the chat screen do?
A. It starts a new session for the same customer, shows a short notice ("Your earlier conversation ended. We started a new one."), and keeps the message the customer typed in the composer so they can send it again (Recommended)
B. It shows the error and a "Start new conversation" button
X. Other (please specify)

[Answer]: A
