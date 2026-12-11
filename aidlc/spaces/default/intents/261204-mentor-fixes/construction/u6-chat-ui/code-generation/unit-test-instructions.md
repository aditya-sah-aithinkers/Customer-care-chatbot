# Unit Test Instructions: u6-chat-ui

## Framework and setup
- Vitest and React Testing Library run in jsdom with `src/test/setup.ts`.
- `vitest-axe` is added in Step 2, with the colour-contrast rule turned off because jsdom cannot compute colours. Contrast is checked by `src/theme/colors.test.ts`.
- No backend is needed: `fetch` is stubbed in every test.

## Run this unit's tests (from the workspace root)

```bash
cd support-agent/frontend && npx vitest run src
```

Typecheck and build: `cd support-agent/frontend && npm run typecheck && npm run build`.

## Expected coverage
- 80% line coverage on new and changed frontend code, measured by Vitest coverage and the diff-cover step of `check.sh` at the unit checkpoint.
- Each test file covers the happy path and at least two error or edge cases.

## Mocking
- **`fetch`:** stubbed per test with fixed responses (status, start, stream, 401/404/5xx, network error).
- **Storage and console:** `sessionStorage`, `localStorage` and `console` are checked with spies.
- **SSE:** stubbed with a ReadableStream of fixed events.

## Full check (not unit-scoped)
`COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` and `bash support-agent/scripts/verify.sh`.
