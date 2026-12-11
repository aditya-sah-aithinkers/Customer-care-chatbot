# Observability Requirements: u5-operator-security

Sources: `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR1, NFR5, NFR9), `construction/u5-operator-security/functional-design/rules.md` (BR1.1-BR5.2) and `functional-spec.md` (W1-W4), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q6 in `functional-design/functional-design-questions.md`.

No question was needed: NFR5 sets the token rules and Q1-Q6 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR9.13 | Start-up logs `component=operator event=mode value=<on|off>` once; a refused configuration logs `event=config_invalid variable=<name>` (BR1.1, BR1.2) | caplog tests |
| NFR9.14 | A refused operator request logs `component=operator event=auth_failed path=<path> reason=<missing|invalid>`; an allowed one logs `event=action path=<path>`; a status check with a wrong token logs `event=status_check_failed` (BR3.1, BR4.1) | caplog tests; no token text |
