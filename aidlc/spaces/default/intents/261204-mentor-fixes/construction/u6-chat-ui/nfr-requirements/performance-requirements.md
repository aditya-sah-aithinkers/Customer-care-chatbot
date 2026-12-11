# Performance Requirements: u6-chat-ui

Sources: `inception/requirements-analysis/requirements.md` (NFR1, NFR3, FR7.3-FR7.5), `construction/u6-chat-ui/functional-design/rules.md` (BR1.1-BR7.1) and `functional-spec.md`, `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q4.

No question was needed: NFR3 sets the accessibility bar and Q1-Q4 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR3.10 | The Inter font adds at most 3 weights (400, 500, 600, latin subset) and uses `font-display: swap`, so text is never invisible while it loads | Build check: only those font files in `dist/`; fontsource default CSS uses swap |
| NFR3.11 | The production JS bundle grows by at most 25 kB gzip over the u5 baseline (167.97 kB raw / 53.13 kB gzip) | `npm run build` output recorded in `code-summary.md` (recorded, not enforced by a script) |
