# Tech Stack Decisions: u6-chat-ui

Sources: `inception/requirements-analysis/requirements.md` (NFR1, NFR3, FR7.3-FR7.5), `construction/u6-chat-ui/functional-design/rules.md` (BR1.1-BR7.1) and `functional-spec.md`, `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q4.

No question was needed: NFR3 sets the accessibility bar and Q1-Q4 settled the rest.

| ID | Area | Choice | Rationale |
|---|---|---|---|
| NFR3.20 | Font | `@fontsource/inter` (pinned in `package-lock.json`) | Self-hosted, no third-party request (Q3) |
| NFR3.21 | Accessibility tests | `vitest-axe` (axe-core) as a dev dependency | Labels and roles in jsdom; contrast done by our own test |
| NFR3.22 | Colours | One token file `src/theme/colors.ts` read by `tailwind.config` and the contrast test | Single source, no drift |
| NFR3.23 | Operator state | `hooks/useOperatorAccess.ts` (status, sign-in, sign-out, 401 handling) and token handling in `api/client.ts` | Keeps fetch in `api/` and `hooks/` (FR1.4) |
| NFR3.24 | Session end | `useChatStream` handles `SESSION_NOT_FOUND` by calling the existing start-session API once | No backend change; verified by the BR3.1 Vitest scenario |

## Rejected

- Google Fonts link: a third-party request and a privacy cost.
- Playwright/axe in a real browser: more tooling and tokens; jsdom plus the contrast unit test covers NFR3 for this scope.
