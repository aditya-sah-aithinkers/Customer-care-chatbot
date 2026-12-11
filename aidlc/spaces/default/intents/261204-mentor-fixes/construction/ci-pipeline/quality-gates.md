# Quality Gates

Sources: team.md (Way of Working Q1, Q2, Q10; Deployment Q3, Q9), `construction/u2-quality-gates/code-generation/code-summary.md`, `construction/build-and-test/test-results.md` and `cross-unit-traceability.md`, and `.github/workflows/ci.yml` as it is now.

| Gate | Where it blocks | Enforced by | Last result (2026-12-07) |
|---|---|---|---|
| Lock files present and pinned | local hook (blocking); CI (after push) | `check.sh` lockfiles | pass |
| Structure: frontend/backend boundary, file size, docs paths, CLAUDE context | local + CI | `check.sh` structure | pass (after the test-helper rename) |
| Ruff lint + format | local + CI | `check.sh` | pass |
| ESLint + Prettier | local + CI | `check.sh` | pass |
| TypeScript typecheck (strict, `src/`) | local + CI | `check.sh` typecheck | pass |
| Frontend tests | local + CI | Vitest | 86/86 |
| Backend tests on `shop_test` | local + CI | pytest | all passed |
| Frontend build | local + CI | `npm run build` | pass |
| Coverage on new and changed code at least 80% (NFR1) | local + CI | diff-cover | 92% |
| End-to-end grounded answer | unit checkpoints; CI when the key secret is set | `verify.sh` | pass |
| Dependency audit | report only | pip-audit, npm audit | not blocking |

The local hook is the merge gate (team.md Q10). A red CI run is fixed next, before new work lands.
