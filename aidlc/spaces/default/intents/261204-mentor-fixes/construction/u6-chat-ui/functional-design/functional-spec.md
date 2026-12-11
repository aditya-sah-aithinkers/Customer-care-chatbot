# Functional Specification: u6-chat-ui

Sources:
- `inception/units-generation/unit-of-work.md` (U6)
- `inception/requirements-analysis/requirements.md` (FR1.4, FR5.4, FR7.1-FR7.5, NFR3)
- answers Q1-Q4 in `functional-design-questions.md`
- `entities.md` and `rules.md`
- `docs/api-contract.md`, for the u4 and u5 responses

There is no `stories.md` and no `components.md`. The existing `pages/SupportChatPage.tsx`, `components/`, `hooks/` and `api/client.ts` are the de-facto domain design.

**Fixed boundaries:**
- Only `support-agent/frontend/` and `docs/design/` change.
- No backend, API or SSE change.
- The Triage -> Policy -> Checker flow and the MCP tools are untouched.

## W0. Before any UI change (BR1.1)

1. Write `docs/design/2026-12-07-chat-ui-critique.md`. It covers the first screen, hierarchy, typography, colour and contrast, operator clutter and accessibility of today's UI. It notes that `/impeccable` was not installed.
2. Write `docs/design/2026-12-07-support-chat-research.md`:
   - it covers Intercom Messenger, Zendesk Web Widget, Crisp, Help Scout Beacon and Shopify Inbox, from general knowledge;
   - it records the decisions taken for layout, first screen, typography, colour and operator tools.

## W1. Page load (BR2.1)

1. Load the demo customers and `GET /api/operator/status`. If a token is in sessionStorage, send it.
2. Show the customer view: the account picker, the welcome message, the suggestion chips, the message list and the composer.
3. Only if `enabled` and `authorized`, also render the operator controls: Database, Reset, MCP status and the inspector drawer.
4. If `enabled` is true but there is no valid token, render one small "Operator sign-in" control in the top bar. If `enabled` is false, render nothing operator-related.

## W2. Operator sign-in (BR2.2, BR2.3)

1. "Operator sign-in" opens a labelled dialog with a password-type token field.
2. On submit, the app calls the status route with the Bearer token:
   - `authorized: true`: store the token in sessionStorage and switch to the operator view;
   - otherwise: show "That token was not accepted." and store nothing.
3. Every operator call made through `api/client.ts` adds the header. A 401 or 404 on such a call clears the token, returns to the customer view and shows "Operator session ended."
4. A "Sign out" control in the operator view clears the token.

## W3. Chatting (BR3.1)

The flow is as today: pick an account, send a message and stream the reply.

If the stream answers 404 with `detail.code == "SESSION_NOT_FOUND"`:
1. start a new session for the same customer;
2. show the notice "Your earlier conversation ended. We started a new one.";
3. put the unsent text back in the composer, without sending it again.

## W4. Knowledge tab (BR6.1)

- Each passage shows its text and its score to 2 decimals.
- A missing or non-finite score shows "n/a".
- The frontend types use `text` and `similarity`, as the backend sends them.

## W5. Look and access (BR4.1, BR5.1, BR7.1)

- **Typeface:** Inter 400/500/600 from `@fontsource/inter`, with the fallback stack.
- **Focus:** a visible focus ring on every control.
- **Labels:** labelled inputs and icon buttons.
- **Contrast:** colour pairs meet 4.5:1 for text, and 3:1 for large text and UI components.
- **Structure:** the page is made of TopBar, MessageList, Composer and InspectorDrawer components. Only `src/api/` and `src/hooks/` call `fetch`.

## State: screen mode

```mermaid
stateDiagram-v2
    [*] --> Customer
    Customer --> Customer: status enabled=false (no operator control)
    Customer --> SignIn: enabled=true, operator opens sign-in
    SignIn --> Operator: token authorized
    SignIn --> Customer: token refused (message, nothing stored)
    Operator --> Customer: sign out, or an operator call answers 401/404
```

Text version:
- The app always starts in the customer view.
- If operator mode is on, an operator can sign in with the token, which switches to the operator view.
- Signing out, or a 401/404 on an operator call, returns to the customer view.

## Entity relationships (derived from `entities.md`)

```mermaid
erDiagram
    OperatorAccess ||--|| ScreenMode : "decides"
    ChatSession ||--o{ Passage : "reply shows"
```

## Rules summary (derived from `rules.md`)

| Workflow | Rules |
|---|---|
| W0 Design record | BR1.1 |
| W1 Load | BR2.1 |
| W2 Operator sign-in | BR2.2, BR2.3 |
| W3 Chat | BR3.1 |
| W4 Knowledge tab | BR6.1 |
| W5 Look and access | BR4.1, BR5.1, BR7.1 |

## Acceptance scenarios (Vitest + React Testing Library)

| Scenario | Expected | Covers |
|---|---|---|
| Status `enabled: false` | No Database, Reset, MCP status, inspector or sign-in in the DOM; Tab never reaches one | FR7.3, BR2.1 |
| Status `enabled: true`, no token | Only "Operator sign-in" is shown; no operator tools | BR2.1 |
| Sign-in with a token the status route accepts | Operator tools render; the token is in sessionStorage; operator calls send the Bearer header | FR7.3, BR2.2 |
| Sign-in with a refused token | "That token was not accepted."; nothing stored | BR2.2 |
| An operator call answers 401 | The token is cleared, the customer view returns, the notice is shown | BR2.3 |
| Stream answers 404 `SESSION_NOT_FOUND` | A new session starts, the notice is shown, the draft is in the composer, nothing is resent | BR3.1 |
| Knowledge tab with scores 0.83, null, NaN | "0.83", "n/a", "n/a" | FR5.4, BR6.1 |
| Body font | The computed font family starts with Inter; the build includes the Inter files | FR7.4 |
| axe on the customer view and the sign-in dialog | No violations | FR7.5, NFR3 |
| Contrast pairs | Every listed pair is at least 4.5:1 (or 3:1 for UI and large text) | NFR3 |
| Keyboard only: pick an account, send, read the reply | Every step reachable with Tab/Enter; a focus style is present | FR7.5 |
| Page structure | TopBar, MessageList, Composer and (in operator mode) InspectorDrawer render as separate components; the architecture test still passes | FR1.4 |
| Docs | The critique and research files exist with today's date before the first UI change | FR7.1, FR7.2 |
