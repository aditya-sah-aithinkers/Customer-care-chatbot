# Code Generation Plan: u6-chat-ui

## Summary

- Builds:
  - the dated UI critique and the support-chat research note in `docs/design/`, written first;
  - a customer-first screen, with operator tools left out of the DOM unless operator mode is on and the token is authorized;
  - operator sign-in with a token kept in `sessionStorage` and sent as a Bearer header;
  - automatic recovery from `SESSION_NOT_FOUND`;
  - the Inter typeface with a fallback stack;
  - keyboard, label and contrast accessibility, with automated tests;
  - Knowledge tab scores, showing "n/a" when a score is missing.
- Touches:
  - new docs: `docs/design/2026-12-07-chat-ui-critique.md`, `docs/design/2026-12-07-support-chat-research.md`;
  - changed frontend code: `frontend/src/api/client.ts`, `frontend/src/hooks/useChatStream.ts`, `frontend/src/pages/SupportChatPage.tsx`, `frontend/src/components/layout/TopBar.tsx`, `frontend/src/components/inspector/KnowledgeTab.tsx`, `frontend/src/types/api.ts`, `frontend/src/main.tsx`, the Tailwind config;
  - new frontend code: `frontend/src/hooks/useOperatorAccess.ts`, `frontend/src/components/layout/OperatorSignIn.tsx`, `frontend/src/theme/colors.ts`;
  - tests next to the code;
  - dependencies: `package.json` and `package-lock.json` gain `@fontsource/inter` and the dev dependency `vitest-axe`;
  - `docs/ai-dlc/work-plan.md`.
- Tests: about 30 new Vitest + React Testing Library tests.

All paths are under `support-agent/` unless they start with `aidlc/`.
- Not changed: the backend, the API and SSE shapes, the Triage -> Policy -> Checker flow, and the MCP tools.
- Built TDD (Red -> Green -> Refactor) with the test-driven-development skill.
- Token-saving mode, at the person's request: run the targeted Vitest files, `npm run typecheck` and `npm run build`. The full `check.sh` and `verify.sh` run at the unit checkpoint only.

Traceability:
- FR1.4 (BR7.1), FR5.4 (BR6.1), FR6.3 (BR3.1), FR7.1 and FR7.2 (BR1.1), FR7.3 (BR2.1-BR2.3), FR7.4 (BR4.1), FR7.5 (BR5.1);
- NFR3.1-NFR3.8, NFR3.10, NFR3.11 and NFR3.20-NFR3.24.

## Steps

### Step 1: Baseline and design record (no UI change yet)
- [x] Run `cd support-agent/frontend && npm run typecheck && npx vitest run` and record the totals in `code-summary.md`.
- [x] Write `docs/design/2026-12-07-chat-ui-critique.md`. It critiques today's UI on the first screen, hierarchy, typography, colour and contrast, operator clutter and accessibility, and notes that `/impeccable` was not installed (Q1).
- [x] Write `docs/design/2026-12-07-support-chat-research.md`. It covers Intercom Messenger, Zendesk Web Widget, Crisp, Help Scout Beacon and Shopify Inbox from general knowledge, and records the decisions taken (Q2).

### Step 2: Test runner ready
- [x] Add the `vitest-axe` dev dependency and its matcher in `src/test/setup.ts`. The colour-contrast rule is turned off because jsdom cannot compute it.
- [x] Confirm that the unit-scoped command in `unit-test-instructions.md` runs.

### Step 3: Colours and font (configuration)
- [x] **Red:** `src/theme/colors.test.ts`:
  - every text/background pair in `colors.ts` has a contrast ratio of at least 4.5:1, and UI or large-text pairs at least 3:1 (NFR3.6);
  - Tailwind `fontFamily.sans` starts with Inter and then the fallback stack (BR4.1).
- [x] **Green:**
  - add `src/theme/colors.ts`, which the Tailwind config reads;
  - fix any failing pair;
  - import `@fontsource/inter` weights 400/500/600 in `main.tsx`.

### Step 4: Operator access (hook and API client)
- [x] **Red:** `src/hooks/useOperatorAccess.test.tsx` and `src/api/client.test.ts`:
  - the status route is called without a header when no token is stored;
  - an accepted token is stored in `sessionStorage` only, so `localStorage`, `document.cookie` and `location.href` stay clean (NFR3.1);
  - a refused token shows "That token was not accepted." and is not stored (BR2.2);
  - a 401 or 404 on an operator call clears the token (BR2.3);
  - `authorized: false` at page load clears it (NFR3.4);
  - a 5xx or network error keeps it (NFR3.7);
  - operator calls send `Authorization: Bearer`, and chat and customer calls do not (NFR3.2);
  - no `console` call contains the token.
- [x] **Green:** add `useOperatorAccess`, and operator-call header handling in `api/client.ts`.

### Step 5: Customer-first page and sign-in (components)
- [x] **Red:** `src/pages/SupportChatPage.test.tsx` and `src/components/layout/OperatorSignIn.test.tsx`:
  - with `enabled: false`, Database, Reset, MCP status, the inspector and sign-in are absent from the DOM, and Tab never reaches them (FR7.3);
  - with `enabled: true` and no token, only "Operator sign-in" shows;
  - after sign-in the operator tools render, and "Sign out" clears the token;
  - TopBar, MessageList, Composer and (when operator) InspectorDrawer are separate components (FR1.4);
  - the token field has `type=password` and `autocomplete=off` (NFR3.5).
- [x] **Green:** update `SupportChatPage` and `TopBar`, and add the `OperatorSignIn` dialog.

### Step 6: Session end (hook)
- [x] **Red:** `src/hooks/useChatStream.test.ts`:
  - a 404 `SESSION_NOT_FOUND` starts one new session, shows the notice, restores the draft only into an empty composer, and resends nothing;
  - a second `SESSION_NOT_FOUND` shows the error once, with no loop (BR3.1).
- [x] **Green:** handle the 404 in `useChatStream.ts`.

### Step 7: Knowledge tab
- [x] **Red:** `src/components/inspector/KnowledgeTab.test.tsx`: scores 0.83, null and NaN show "0.83", "n/a" and "n/a"; the text is shown (FR5.4).
- [x] **Green:** update the `types/api.ts` fields (`text`, `similarity`) and the tab.

### Step 8: Accessibility and keyboard
- [x] **Red:** `src/a11y.test.tsx`:
  - axe (contrast off) finds no violations on the customer view, the sign-in dialog and the operator view;
  - keyboard only: pick an account, send a message and reach the reply with Tab and Enter;
  - every control on that path has focus-visible classes (FR7.5, NFR3.6, NFR3.8).
- [x] **Green:** add the missing labels, roles and focus classes.

### Step 9: Records
- [x] Run the targeted Vitest files, `npm run typecheck` and `npm run build` green. Record the bundle size against the baseline of 167.97 kB / 53.13 kB gzip (NFR3.11).
- [x] Update `docs/ai-dlc/work-plan.md` (#16, #17, #18 and the u6 part of #4 and #22).
- [x] Write `code-summary.md`, `source-manifest.json` (explicit paths only) and `traceability.json`.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "tdd",
  "source": "team",
  "ordering": "For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: tdd\n- **Methodology evidence**: We require the superpowers test-driven-development skill during Code Generation and systematic debugging (reproduce with a failing test first) for any bug. The backend already has a 10-module pytest suite with scripted-LLM, concurrency and RAG tests (code-quality-assessment); for the frontend we add Vitest and React Testing Library and build new UI components test-first (Q5).\n- **Ordering**: For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.\n- Coverage: 80% line coverage is enforced on new and changed code (Q6), measured with `pytest-cov` for the backend and Vitest coverage for the frontend, and checked by the local check script before every squash-merge and again in CI.\n- Frontend test tooling: Vitest + React Testing Library, added before any frontend behaviour change (Q5).\n- Brownfield baseline: before changing code we run the existing backend suite (`pytest -q`, needs Postgres) and the frontend `npm run typecheck` + `npm run build`, and record the result.\n- Every mentor issue has at least one test (or, where a test is not meaningful, such as documentation, a recorded verification step) named in the issue -> change -> test checklist.\n- Each test file covers the happy path and at least two error or edge cases.\n- We keep `tests/test_rag.py::test_retrieval_works_after_source_files_removed` passing and strengthen it so it really removes the source files and checks an agent answer (code-quality-assessment M16/TD6).\n- Retrieval changes also run `rag/eval_retrieval.py --verbose` (`support-agent/AGENTS.md`).\n- Coverage floors and quality targets are never weakened to make a step pass."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "tdd",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - Red: write the failing tests and record the failing command output.",
      "Data model / database behavior - Green: implement only enough behavior to pass.",
      "Data model / database behavior - Refactor: improve the implementation while tests stay green.",
      "Repository / data access - Red: write the failing tests and record the failing command output.",
      "Repository / data access - Green: implement only enough behavior to pass.",
      "Repository / data access - Refactor: improve the implementation while tests stay green.",
      "Business logic - Red: write the failing tests and record the failing command output.",
      "Business logic - Green: implement only enough behavior to pass.",
      "Business logic - Refactor: improve the implementation while tests stay green.",
      "API / endpoint - Red: write the failing tests and record the failing command output.",
      "API / endpoint - Green: implement only enough behavior to pass.",
      "API / endpoint - Refactor: improve the implementation while tests stay green.",
      "Frontend behavior - Red: write the failing tests and record the failing command output.",
      "Frontend behavior - Green: implement only enough behavior to pass.",
      "Frontend behavior - Refactor: improve the implementation while tests stay green.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:c4a0f0dfd658f20e39dbaaad4a2064c9a8a4e96ea6e5dd08e49497581c9ddaca",
  "contract_sha256": "sha256:535ca86e51645c636eb8ce0776a9ba4f2dcd0d903558eeedde238c95156ab58f"
}
```

Layers that do not apply: data model, data access and API, because the backend is unchanged.
- Configuration: Step 3.
- Business logic (hooks): Steps 4 and 6.
- Frontend behaviour: Steps 5, 7 and 8.
