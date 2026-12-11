# Code Summary: u6-chat-ui

Mentor issues #16, #17 and #18, plus the u6 parts of #4 and #22. The chat now opens on a customer-only screen. Operator tools appear only after operator sign-in. The UI uses the Inter typeface and tested colour tokens, meets the keyboard and label requirements, recovers from an ended session, and shows Knowledge scores correctly.

The unit was built TDD (Red, Green, Refactor) from the approved plan, using the test-driven-development skill. The following are unchanged: the backend, the API and SSE shapes, the Triage -> Policy -> Checker flow and every MCP tool. Token-saving mode was on, so only the targeted Vitest files, `npm run typecheck` and `npm run build` were run. `check.sh` and `verify.sh` run at the unit checkpoint.

## Baseline (Step 1)

- `npm run typecheck`: clean.
- `npx vitest run`: **2 files, 12 tests passed**.
- Bundle (u5 baseline): JS 167.97 kB / 53.13 kB gzip.

## Changes per step

| Step | What changed | Files (under `support-agent/`) |
|---|---|---|
| 1 | Dated critique, written by hand because `/impeccable` is not installed (Q1). Research note on five support chats, written from general knowledge (Q2). | `docs/design/2026-12-07-chat-ui-critique.md`, `docs/design/2026-12-07-support-chat-research.md` |
| 2 | Added `vitest-axe`. Registered its matcher on vitest's `Assertion` type, because its 0.1 typings use the old `Vi` namespace. Added `axe` with colour contrast off. | `frontend/src/test/setup.ts`, `frontend/src/test/axe.ts`, `package.json`, `package-lock.json` |
| 3 | `colors.ts` holds the colour tokens, the contrast pairs, `contrastRatio`, `fontFamilySans` and `focusRing`. The Tailwind config is now `tailwind.config.ts`, which reads them; `tailwind.config.js` was removed. Red showed three failing pairs: `ink.subtle` (#a8a29e) on white and on the page background, and the field border (#d6d3d1). These became #78716c and #8a8380. Inter 400/500/600 (latin) is imported in `main.tsx`, and the body uses `font-sans`. | `frontend/src/theme/colors.ts`, `tailwind.config.ts`, `src/main.tsx`, `src/index.css` |
| 4 | Client: `ApiError` (status and `detail.code`), `operatorToken` (kept in `sessionStorage` only), `onOperatorAuthLost`, `getOperatorStatus(token?)`. Operator calls (`/api/db`, `/api/db/{t}`, `/api/reset`) send `Authorization: Bearer`. A 401 or 404 clears the token and notifies listeners. Fixed header merging: `init.headers` used to override `Content-Type`. Hook: `useOperatorAccess` (status at load, `signIn`, `signOut`, notice and error). | `frontend/src/api/client.ts`, `src/hooks/useOperatorAccess.ts`, `src/types/api.ts` (`OperatorStatus`) |
| 5 | TopBar renders the operator tools (MCP status, Database, Reset, Inspector, Sign out) only for an authorized operator. With operator mode on and no token, it shows only `OperatorSignIn`; with operator mode off, it shows nothing operator-related. The page renders the InspectorDrawer and modals only for an operator, and fetches `/api/llm` only for an operator. The sign-in dialog is labelled, and its token field is an uncontrolled `type=password` field with `autocomplete=off`. MessageList is a polite `log` named "Conversation". Composer is a form named "Send a message" with a labelled field. **Bug found by the 401 test** (systematic debugging): `DatabaseModal.refresh` had no `catch`, so a failed load became an unhandled rejection. It now shows the error. | `components/layout/TopBar.tsx`, `OperatorSignIn.tsx`, `pages/SupportChatPage.tsx`, `components/chat/MessageList.tsx`, `Composer.tsx`, `components/modals/DatabaseModal.tsx` |
| 6 | On `404 SESSION_NOT_FOUND`, the hook starts one new session and shows "Your earlier conversation ended. We started a new one." as a notice message. It returns the unsent text as `restoredDraft` and resends nothing. A second `SESSION_NOT_FOUND` before any successful send shows the error once and stops, with no loop. Composer applies each restore once, and only into an empty field. | `hooks/useChatStream.ts`, `components/chat/Composer.tsx`, `ChatPane.tsx`, `types/api.ts` (`notice`) |
| 7 | `KnowledgePassage` now uses `text`, `similarity`, `rank` and `matched_by`, matching what the backend sends. The tab shows a score to 2 decimals, or "n/a" when the score is missing or not finite, with a screen-reader label. | `components/inspector/KnowledgeTab.tsx`, `types/api.ts` |
| 8 | `focusRing` was added to the account picker, suggestion chips, composer, sign-in, top-bar tools and inspector tabs and close button. The chips are grouped, decorative icons are `aria-hidden`, and the inspector tabs use `aria-pressed`. | `components/chat/CustomerSwitcher.tsx`, `SuggestionChips.tsx`, `components/layout/InspectorDrawer.tsx` |
| 9 | Work plan rows for #16, #17, #18, #4 (part) and #22 (part). These records. | `docs/ai-dlc/work-plan.md` |

## Tests

New test files: `theme/colors.test.ts`, `hooks/useOperatorAccess.test.tsx`, `hooks/useChatStream.test.ts`, `pages/SupportChatPage.test.tsx`, `components/layout/OperatorSignIn.test.tsx`, `components/inspector/KnowledgeTab.test.tsx` and `a11y.test.tsx`. `api/client.test.ts` was extended. The shared fetch stub is in `test/backend.ts`.

| Run | Result |
|---|---|
| `npx vitest run src` | **9 files, 86 tests passed** (12 baseline + 74 new), no warnings, no unhandled errors |
| `npm run typecheck` | clean |
| `npx eslint src tailwind.config.ts` | clean; Prettier applied |
| `npx vitest run src --coverage` | all files: 82.6% lines. New and changed code: `client.ts` 100%, `useOperatorAccess.ts` 100%, `OperatorSignIn.tsx` 100%, `TopBar.tsx` 100%, `Composer.tsx` 100%, `MessageList.tsx` 100%. Uncovered lines in `useChatStream.ts` (79.7%) are the existing SSE event handlers, not lines changed here. |

Red was seen before every Green: missing modules or functions in Steps 3-7, three failing contrast pairs in Step 3, missing focus rings in Step 8 (select and chips, then inspector controls). Three extra edge-case tests were added after Green, for branches that coverage showed were not exercised: the new session fails to start, an empty token, and a network error during sign-in.

## Bundle (NFR3.11)

| Asset | Before (u5) | After (u6) | Change |
|---|---|---|---|
| JS | 167.97 kB / 53.13 kB gzip | 174.65 kB / 55.35 kB gzip | +6.68 kB / **+2.22 kB gzip** (limit +25 kB gzip) |
| CSS | 15.93 kB / 3.92 kB gzip | 17.25 kB / 4.13 kB gzip | +1.32 kB |
| Fonts | none | `inter-latin-{400,500,600}-normal` `.woff2` (23.7-24.5 kB each) and `.woff` fallbacks | 3 weights, latin only, `font-display: swap` (NFR3.10) |

## Open items

- FR7.4 / BR4.1 are PARTIAL. jsdom cannot compute fonts, so the automated check covers the Tailwind `fontFamily.sans` stack. That the Inter files are in `dist/` was confirmed by reading the build output by hand; no test asserts it.
- NFR3.10 is PARTIAL for the same reason: only the three latin weights appear in the build output, also checked by hand.
- The keyboard test picks the account with `user.selectOptions` after reaching the picker with Tab, because user-event does not emulate arrow keys on a native `<select>`.
- Still to run at the unit checkpoint: the full `check.sh` (diff-cover) and `verify.sh`.
