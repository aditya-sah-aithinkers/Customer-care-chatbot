# Observability Requirements: u4-context-and-resilience

Sources: `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR1, NFR5, NFR6, NFR9), `construction/u4-context-and-resilience/functional-design/rules.md` (BR1.1-BR4.3) and `functional-spec.md` (W1-W5), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q7 in `functional-design/functional-design-questions.md`.

No question was needed: NFR6 sets the bounds (28,000-character payload, 50 messages) and Q1-Q7 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR9.6 | Every exception that was swallowed is logged once with `component=<name> event=<what> error=<Type: message>` (BR4.1); the sites are listed in the Code Generation plan | Tests per site with caplog |
| NFR9.7 | Rebuild logs `component=session_store event=rebuilt session=<first 8> turns=<n>` and refusals log `event=session_not_found reason=<unknown|expired|mixed_emails>` (reason in the log only, not the response) | Tests with caplog |
| NFR9.8 | Eviction logs at debug level `component=context event=evicted units=<n> summary_chars=<n>` so budget pressure can be seen | Test at debug level |
