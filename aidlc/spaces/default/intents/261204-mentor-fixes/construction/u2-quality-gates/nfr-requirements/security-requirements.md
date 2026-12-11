# Security Requirements: u2-quality-gates

Sources: `inception/requirements-analysis/requirements.md` (FR11.1-FR11.4, NFR1, NFR2, NFR7, Assumptions on the CI skeleton check); `aidlc/spaces/default/codekb/FDE_new/technology-stack.md` (unpinned dependencies, vendored agent skills); construction phase rules (no hardcoded secrets); answers Q1, Q5 and Q6 in `nfr-requirements-questions.md`. There is no `functional-spec.md` or `rules.md` for this unit: Functional Design did not run for this tooling-only (packaging) unit, and the choices it would have held are settled by Q1-Q6.

This unit adds tooling only: no app behaviour, endpoint or data path changes. Its security surface is the supply chain (what gets installed), the gates themselves (whether they can be skipped or weakened without anyone noticing), and the CI job (what it can reach). Operator-endpoint security (NFR5) belongs to u5-operator-security.

## Requirements

| ID | Requirement | Verification |
|---|---|---|
| NFR7.1 | Every Python dependency, direct and transitive, is pinned with a hash in `backend/requirements.txt`, generated from `backend/requirements.in` by `uv pip compile --generate-hashes`; development tools are pinned the same way in `backend/requirements-dev.txt` (from `requirements-dev.in`). Docker, CI and local installs use `pip install --require-hashes`, so a changed or substituted package fails the install (Q1) | Test: the check script fails when `requirements.txt` holds a line without `--hash`; CI installs with `--require-hashes` |
| NFR7.2 | The frontend installs only from the committed `package-lock.json` with `npm ci`, in CI and in the Docker build | Review of the workflow and the frontend Dockerfile shows `npm ci`, never `npm install` |
| NFR7.3 | `httpx`, used by the code but undeclared today, is declared in `requirements.in` (FR11.4) | Test: an import scan of `backend/` finds no third-party module missing from `requirements.in` |
| NFR7.4 | Dependency vulnerability audits run in CI on every push to `main`: `pip-audit -r backend/requirements.txt` and `npm audit --omit=dev`. Findings are shown in the job log and summary but do not fail the job (report-only, Q6) | CI log shows both audit steps ran; the job stays green with a known advisory present |
| NFR7.5 | No secret is stored in the repository or printed by the checks. The CI end-to-end skeleton check reads the LLM key only from a GitHub Actions secret; when the secret is absent the step is skipped with a visible notice, never failed and never run against a hardcoded key (requirements Assumptions) | Review: no literal key in `.github/workflows/`, `.githooks/` or `scripts/`; a CI run without the secret shows the skip notice |
| NFR7.6 | The CI workflow runs with `permissions: contents: read`, uses only GitHub-owned actions (`actions/checkout`, `actions/setup-python`, `actions/setup-node`) at a pinned major version, and does not run on `pull_request_target` | Review of `.github/workflows/ci.yml` |
| NFR7.7 | The backend tests run by the check script and CI only touch a database whose name ends in `_test` (the existing `conftest.py` guard is kept, as in u1) | Existing guard test stays green |
| NFR7.8 | The checks never execute code from the vendored agent skills (`.agents/skills/`, `support-agent/.agents/skills/`): those folders are excluded from lint, format, the file-size check and test discovery (technology-stack.md notes a security-scan finding on one of them) | Test: the file-size and lint configurations list both folders as excluded; test discovery is limited to `backend/tests/` and `frontend/src/` |
| NFR1.1 | The coverage threshold (80% of changed lines) lives in one tracked place, read by both the local check and CI; lowering it is a visible diff in a tracked file, never an environment variable or command-line override | Test: the check script fails when the threshold value it reads is missing |
| NFR1.2 | The hooks are tracked in `.githooks/` and switched on by `task.sh setup` (`git config core.hooksPath .githooks`). Git lets a person skip hooks with `--no-verify`; that gap is closed by CI re-running the same full check after every push to `main`, and a red CI run is fixed before new work lands (team.md, Q5) | Test: with the hooks on, a commit on `main` with a failing test is refused and the failing step is named |
| NFR2.1 | The file-size check's exclusions (generated files, lockfiles, test fixtures, vendored skills) are an explicit list in a tracked file; anything not on the list is checked | Test: a 351-line file outside the list fails; the same file on the list passes |

## Threat Notes

- **Skipped hooks** (`git commit --no-verify`, hooks never switched on in a new clone): accepted locally, caught by CI on push (NFR1.2). The setup step is documented in the README by u7.
- **Typosquatted or substituted packages**: blocked at install by hash pinning (NFR7.1, NFR7.2). A deliberately added bad package still needs a visible change to `requirements.in` or `package.json`.
- **Known-vulnerable pinned versions**: made visible by the report-only audits (NFR7.4); whether a finding must be fixed is a human call, not a gate, per Q6.
- **CI secret exposure**: the only secret is the optional LLM key; it is never echoed, and the workflow has read-only repository access (NFR7.5, NFR7.6).
- **Weakened gates**: thresholds and exclusion lists are tracked files (NFR1.1, NFR2.1), so weakening them is a reviewable diff; the team rule that floors are never lowered to pass a step still applies.
