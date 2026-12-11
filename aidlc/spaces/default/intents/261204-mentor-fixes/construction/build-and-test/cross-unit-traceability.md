# Cross-Unit Traceability

Sources: the seven unit records under `construction/u1-*` to `construction/u7-*` (`code-summary.md`, `unit-test-instructions.md`, `traceability.json`), `inception/requirements-analysis/requirements.md`, team.md (Testing Posture), and the runs recorded in `test-results.md`.

**Verdict: PASS.** All 51 requirement IDs are covered. No IDs are uncovered or handed off without a builder (cross-unit traceability check run on 2026-12-07).

Two items were closed at this stage with evidence:
- **FR7.4 / NFR3.10 (Inter):** the config test passes, and the build contains only the `inter-latin` 400/500/600 files. The check ran in the build and in jsdom, not in a real browser.
- **NFR1 (80% on new and changed code):** the full check passed with 92% diff coverage. Backend total line coverage is 86.0% and frontend total is 84.2%; both totals include the new files that diff-cover cannot see while they are untracked.

| ID | Covered | Built in |
|---|---|---|
| FR1.1 | yes | u2-quality-gates: support-agent/backend/tests/test_check_architecture.py |
| FR1.2 | yes | u2-quality-gates: support-agent/backend/tests/test_check_file_size.py |
| FR1.3 | yes | u2-quality-gates: support-agent/backend/tests/test_frontend_typecheck.py |
| FR1.4 | yes | u2-quality-gates: support-agent/scripts/checks/architecture.py; u6-chat-ui: support-agent/frontend/src/pages/SupportChatPage.test.tsx |
| FR2.1 | yes | u7-handoff-docs: README.md |
| FR2.2 | yes | u2-quality-gates: support-agent/backend/tests/test_ci_workflow.py |
| FR3.1 | yes | u1-walking-skeleton: support-agent/backend/db/init_db.py |
| FR3.2 | yes | u2-quality-gates: support-agent/backend/tests/test_task_runner.py; u3-knowledge-base: support-agent/backend/tests/test_task_runner.py |
| FR4.1 | yes | u3-knowledge-base: support-agent/backend/tests/test_kb_end_to_end.py |
| FR4.2 | yes | u3-knowledge-base: support-agent/backend/tests/test_ingest_sync.py |
| FR4.3 | yes | u3-knowledge-base: support-agent/backend/tests/test_ingest_sync.py |
| FR5.1 | yes | u1-walking-skeleton: support-agent/backend/app/config.py |
| FR5.2 | yes | u1-walking-skeleton: support-agent/backend/app/api/health.py |
| FR5.3 | yes | u3-knowledge-base: support-agent/backend/tests/test_reset.py |
| FR5.4 | yes | u6-chat-ui: support-agent/frontend/src/components/inspector/KnowledgeTab.test.tsx |
| FR5.5 | yes | u4-context-and-resilience: support-agent/backend/tests/test_chat_sessions.py |
| FR6.1 | yes | u4-context-and-resilience: support-agent/backend/agent/context_manager.py |
| FR6.2 | yes | u4-context-and-resilience: support-agent/backend/agent/summary_facts.py |
| FR6.3 | yes | u4-context-and-resilience: support-agent/backend/app/services/session_store.py; u6-chat-ui: support-agent/frontend/src/hooks/useChatStream.test.ts |
| FR6.4 | yes | u2-quality-gates: support-agent/backend/tests/test_check_claude_context.py |
| FR7.1 | yes | u6-chat-ui: support-agent/docs/design/2026-12-07-chat-ui-critique.md |
| FR7.2 | yes | u6-chat-ui: support-agent/docs/design/2026-12-07-support-chat-research.md |
| FR7.3 | yes | u6-chat-ui: support-agent/frontend/src/pages/SupportChatPage.test.tsx |
| FR7.4 | yes | u6-chat-ui: support-agent/frontend/src/theme/colors.test.ts |
| FR7.5 | yes | u6-chat-ui: support-agent/frontend/src/a11y.test.tsx |
| FR8.1 | yes | u5-operator-security: support-agent/backend/app/operator.py |
| FR8.2 | yes | u5-operator-security: support-agent/infra/nginx.conf |
| FR8.3 | yes | u7-handoff-docs: support-agent/docs/production-readiness.md |
| FR9.1 | yes | u7-handoff-docs: support-agent/docs/setup.md |
| FR9.2 | yes | u7-handoff-docs: support-agent/docs/cloud-deployment-plan.md |
| FR9.3 | yes | u7-handoff-docs: support-agent/docs/production-readiness.md |
| FR9.4 | yes | u2-quality-gates: support-agent/backend/tests/test_check_docs_paths.py; u7-handoff-docs: support-agent/scripts/checks/docs_paths.py |
| FR10.1 | yes | u7-handoff-docs: support-agent/docs/vision.md |
| FR10.2 | yes | u7-handoff-docs: support-agent/docs/research/project-structure-and-competitors.md |
| FR10.3 | yes | u7-handoff-docs: support-agent/docs/how-we-build.md |
| FR10.4 | yes | u7-handoff-docs: support-agent/docs/mentor-issues-checklist.md |
| FR11.1 | yes | u2-quality-gates: support-agent/backend/tests/test_git_hooks.py |
| FR11.2 | yes | u2-quality-gates: support-agent/scripts/check.sh |
| FR11.3 | yes | u2-quality-gates: support-agent/backend/tests/test_diff_coverage.py |
| FR11.4 | yes | u2-quality-gates: support-agent/backend/tests/test_lockfiles.py |
| FR11.5 | yes | u2-quality-gates: support-agent/frontend/src/test/setup.test.tsx |
| FR11.6 | yes | u1-walking-skeleton: support-agent/scripts/skeleton_check.py |
| NFR1 | yes | u2-quality-gates: NFR1.1; u2-quality-gates: NFR1.2; u3-knowledge-base: NFR1.1; u4-context-and-resilience: NFR1.1; u4-context-and-resilience: NFR1.2; u5-operator |
| NFR2 | yes | u2-quality-gates: NFR2.1 |
| NFR3 | yes | u6-chat-ui: NFR3.10; u6-chat-ui: NFR3.11; u6-chat-ui: NFR3.1; u6-chat-ui: NFR3.2; u6-chat-ui: NFR3.3; u6-chat-ui: NFR3.4; u6-chat-ui: NFR3.7; u6-chat-ui: NFR3.8 |
| NFR4 | yes | u1-walking-skeleton: NFR4.1; u1-walking-skeleton: NFR4.2; u1-walking-skeleton: NFR4.3; u1-walking-skeleton: NFR4.4; u3-knowledge-base: NFR4.1 |
| NFR5 | yes | u3-knowledge-base: NFR5.1; u3-knowledge-base: NFR5.2; u3-knowledge-base: NFR5.3; u3-knowledge-base: NFR5.4; u3-knowledge-base: NFR5.5; u4-context-and-resilience |
| NFR6 | yes | u4-context-and-resilience: NFR6.11; u4-context-and-resilience: NFR6.1; u4-context-and-resilience: NFR6.2; u4-context-and-resilience: NFR6.3; u4-context-and-resi |
| NFR7 | yes | u2-quality-gates: NFR7.1; u2-quality-gates: NFR7.2; u2-quality-gates: NFR7.3; u2-quality-gates: NFR7.4; u2-quality-gates: NFR7.5; u2-quality-gates: NFR7.6; u2-q |
| NFR8 | yes | u1-walking-skeleton: NFR8.1; u1-walking-skeleton: NFR8.2; u1-walking-skeleton: NFR8.3; u1-walking-skeleton: NFR8.4; u1-walking-skeleton: NFR8.5; u1-walking-skel |
| NFR9 | yes | u1-walking-skeleton: NFR9.1; u1-walking-skeleton: NFR9.2; u1-walking-skeleton: NFR9.3; u1-walking-skeleton: NFR9.4; u3-knowledge-base: NFR9.1; u4-context-and-re |
