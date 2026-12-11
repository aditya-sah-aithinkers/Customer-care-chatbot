# Security Requirements: u6-chat-ui

Sources: `inception/requirements-analysis/requirements.md` (NFR1, NFR3, FR7.3-FR7.5), `construction/u6-chat-ui/functional-design/rules.md` (BR1.1-BR7.1) and `functional-spec.md`, `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q4.

No question was needed: NFR3 sets the accessibility bar and Q1-Q4 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR3.1 | The operator token lives only in `sessionStorage` (cleared when the tab closes), never in `localStorage`, cookies, URLs, the DOM text or the console (BR2.2, BR2.3) | Vitest: after sign-in, `localStorage` is empty, the token string is not in `document.body.innerHTML`, `console` spies receive no token, `document.cookie` and `location.href` do not contain it |
| NFR3.2 | The token is sent only as `Authorization: Bearer` and only on operator calls; chat and customer calls never carry it | Vitest on `api/client.ts` with a fetch spy |
| NFR3.3 | Operator controls are absent from the DOM unless the status route says `enabled` and `authorized` (BR2.1) | Vitest: `queryBy...` returns null for each control in the customer view |
| NFR3.4 | A refused or revoked token is removed at once: on a refused sign-in, a 401/404 on an operator call, or `authorized: false` at page load (BR2.2, BR2.3) | Vitest for each case |
| NFR3.7 | On a 5xx or network error from an operator call or the status route, the token is kept (only 401/404 or `authorized: false` remove it) and an error message is shown | Vitest |
| NFR3.8 | The operator view and the token sign-in dialog are keyboard-operable with focus-visible classes and pass axe | Vitest + vitest-axe |
| NFR3.5 | The token field is `type=password` with `autocomplete=off` | Vitest |
| NFR3.6 | WCAG 2.1 AA on the customer view and sign-in dialog: axe with no violations (contrast rule off in jsdom); the colour pairs in `src/theme/colors.ts` reach 4.5:1 for text and 3:1 for large text and UI parts; every control reachable by keyboard with focus-visible classes (BR5.1) | Vitest + vitest-axe; contrast unit test; keyboard test with user-event |
| NFR1.1 | New and changed frontend code reaches 80% line coverage (Vitest coverage, diff-cover) | `check.sh` coverage step when run |
