# Business Rules: u6-chat-ui

Sources: `inception/requirements-analysis/requirements.md` (FR1.4, FR5.4, FR7.1-FR7.5, NFR3), `inception/units-generation/unit-of-work.md` (U6), answers Q1-Q4 in `functional-design-questions.md`, entities in `entities.md`.

```yaml
rules:
  - id: BR1.1
    statement: A dated critique of the current chat UI and a dated research note on five reference support chats exist in docs/design/ before any UI file changes.
    category: policy
    applies_to: [DesignRecord]
    trigger: the first UI change of this unit
    logic: IF either file is missing THEN no file under frontend/src changes; the critique is written by hand because /impeccable is not installed (Q1), and the research note is written from general knowledge (Q2); both say so
    violation: the UI is redesigned without evidence (mentor #17)
    source: [FR7.1, FR7.2, Q1, Q2]
  - id: BR2.1
    statement: The first screen shows the customer view only - chat, welcome and suggestion chips - with no operator control rendered or reachable by keyboard unless operator mode is on and the token is authorized.
    category: authorization
    applies_to: [ScreenMode, OperatorAccess]
    trigger: page load and any change of OperatorAccess
    logic: IF enabled AND authorized THEN render Database, Reset, MCP status and the inspector ELSE render none of them (not hidden with CSS - not in the DOM)
    violation: customers see operator tools (mentor #16)
    source: [FR7.3]
  - id: BR2.2
    statement: When operator mode is on, an operator can enter a token; it is checked through the status route and kept in sessionStorage only if authorized.
    category: authorization
    applies_to: [OperatorAccess]
    trigger: the operator submits a token
    logic: call GET /api/operator/status with the Bearer token; IF authorized THEN store it in sessionStorage and switch to the operator view ELSE show "That token was not accepted." and store nothing; the token entry control exists only when enabled is true
    violation: a wrong token is kept, or the entry point leaks when operator mode is off
    source: [FR7.3, FR8.1]
  - id: BR2.3
    statement: Every operator API call sends the stored token; a 401 or 404 from an operator call clears the token and returns to the customer view.
    category: authorization
    applies_to: [OperatorAccess]
    trigger: an operator call answers 401 or 404
    logic: IF the answer is 401 or 404, OR the page-load status call answers authorized false for a stored token, THEN remove the token, set authorized false, show "Operator session ended." once; the token is never rendered, put in a URL, or written to the console
    violation: a revoked token leaves broken operator panels on screen
    source: [FR7.3, FR8.1]
  - id: BR3.1
    statement: When the chat stream answers 404 SESSION_NOT_FOUND, the screen starts a new session for the same customer, shows a notice and keeps the customer's message in the composer.
    category: policy
    applies_to: [ChatSession]
    trigger: POST /api/chat/stream answers 404 with code SESSION_NOT_FOUND
    logic: start a new session; show "Your earlier conversation ended. We started a new one."; put the unsent text back in the composer only if the composer is empty (never overwrite new typing); do not resend it automatically; if the new session also answers SESSION_NOT_FOUND, show the error once and stop (no loop)
    violation: the customer is stuck on an error after a restart or Reset
    source: [FR6.3, Q4]
  - id: BR4.1
    statement: Inter is loaded from the app's own bundle with the fallback stack system-ui, -apple-system, "Segoe UI", Roboto, sans-serif.
    category: constraint
    applies_to: [DesignRecord]
    trigger: build and first render
    logic: import @fontsource/inter weights 400, 500, 600 in the entry file; the Tailwind fontFamily.sans starts with Inter (unit test on the config) and the production build output contains the Inter font files (build check); jsdom cannot compute fonts
    violation: the chosen face silently falls back (mentor #18)
    source: [FR7.4, Q3]
  - id: BR5.1
    statement: The first screen and chat flow are keyboard-operable with visible focus, every input and icon button is labelled, and text contrast is at least 4.5:1 (3:1 for large text and UI components).
    category: constraint
    applies_to: [ScreenMode, ChatSession]
    trigger: every render of the customer view and the operator token entry
    logic: axe (colour-contrast rule disabled, since jsdom cannot compute colours) reports no label or role violations; a contrast test computes ratios for the colour pairs listed in one exported token file (src/theme/colors.ts) that the Tailwind config also reads, so the list cannot drift; focus visibility is checked as the focus-visible ring classes on each control; a keyboard test picks an account, sends a message and reaches the reply using Tab/Enter only, with a visible focus style on each step
    violation: customers who use a keyboard or need contrast cannot use the chat (mentor #18)
    source: [FR7.5, NFR3]
  - id: BR6.1
    statement: The Knowledge tab shows each passage's text and score; a missing or non-numeric score shows "n/a".
    category: calculation
    applies_to: [Passage]
    trigger: the Knowledge tab renders passages
    logic: show text; show similarity to 2 decimals IF it is a finite number ELSE "n/a"
    violation: blank or NaN scores (mentor #22)
    source: [FR5.4]
  - id: BR7.1
    statement: The page is built from separate components, and only src/api/ and src/hooks/ call fetch.
    category: constraint
    applies_to: [ScreenMode]
    trigger: the component and architecture tests
    logic: the chat page renders its top bar, message list, composer and (in operator mode) inspector as separate components; any fetch outside src/api and src/hooks fails the architecture test
    violation: layout and data access tangle again (mentor #4)
    source: [FR1.4]
```

## Summary

| ID | Rule | Source |
|---|---|---|
| BR1.1 | Critique and research note before any UI change | FR7.1, FR7.2 |
| BR2.1 | Customer view by default; operator tools not in the DOM unless authorized | FR7.3 |
| BR2.2 | Token checked through the status route, kept in sessionStorage | FR7.3 |
| BR2.3 | 401/404 on an operator call clears the token | FR7.3 |
| BR3.1 | `SESSION_NOT_FOUND`: new session, notice, draft kept | FR6.3, Q4 |
| BR4.1 | Inter self-hosted with fallback | FR7.4 |
| BR5.1 | Keyboard, focus, labels, contrast | FR7.5, NFR3 |
| BR6.1 | Knowledge tab: text and score, "n/a" when missing | FR5.4 |
| BR7.1 | Page -> components -> hooks/api | FR1.4 |
