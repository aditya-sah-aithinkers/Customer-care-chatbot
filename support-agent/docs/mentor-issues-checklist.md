# Mentor issues checklist

Each of the 26 mentor issues mapped to its requirement, the change made and the proof that it
is fixed. Filled from the U1-U6 code summaries of AI-DLC intent `261204-mentor-fixes` (records:
`aidlc/spaces/default/intents/261204-mentor-fixes/`). `backend/tests/repo/test_docs.py` checks that
every issue appears once and that every `file::test` proof exists. Paths are relative to
`support-agent/`.

Status: **fixed** (change made, test in the suite), **documented** (closed by a doc plus a
recorded verification step), **closed** (a decision, no code). The full local check and
`scripts/verify.sh` are re-run once at Build and Test.

| # | Issue | Requirement | Change | Proof | Status |
|---|---|---|---|---|---|
| 1 | FE and BE not separated | FR1.1, FR1.4 | Architecture check: no cross imports, no backend HTML, fetch only in api/hooks (u2) | `backend/tests/repo/test_check_architecture.py::test_current_tree_passes` | fixed |
| 2 | Single large file | FR1.2 | File-size check, 350 lines (u2) | `backend/tests/repo/test_check_file_size.py::test_files_at_the_limits_pass` | fixed |
| 3 | All-Python UI | FR1.1, FR1.3 | React/TS frontend guarded; typecheck now checks `frontend/src/` (u2) | `backend/tests/repo/test_frontend_typecheck.py::test_planted_type_error_fails_the_typecheck` | fixed |
| 4 | No component hierarchy | FR1.4 | TopBar, MessageList, Composer, InspectorDrawer as separate components (u2, u6) | `frontend/src/pages/SupportChatPage.test.tsx`; `backend/tests/repo/test_check_architecture.py::test_current_tree_passes` | fixed |
| 5 | Oversized page files | FR1.2 | 200-line limit for pages and components (u2) | `backend/tests/repo/test_check_file_size.py::test_current_tree_passes` | fixed |
| 6 | One root launch script | FR3.1, FR3.2 | Compose `init` service and `scripts/task.sh` runner (u1, u2) | `backend/tests/app/test_init_db.py::test_expected_tables_come_from_schema_and_migrations`; `backend/tests/repo/test_task_runner.py::test_no_or_unknown_target_lists_targets_and_fails`; `scripts/verify.sh` | fixed |
| 7 | Non-standard folder structure | FR2.1, FR2.2, FR10.2 | Root README folder map, CI at the root, researched layout (u2, u7) | `backend/tests/repo/test_ci_workflow.py::test_workflow_lives_at_the_root_only`; `backend/tests/repo/test_check_docs_paths.py::test_current_tree_passes`; `docs/research/project-structure-and-competitors.md` | fixed |
| 8 | Author couldn't find FE code | FR2.1, FR9.1 | Folder map names `frontend/src/`; stale guides merged and removed (u7) | `backend/tests/repo/test_docs.py::test_stale_guides_are_gone`; `backend/tests/repo/test_check_docs_paths.py::test_current_tree_passes` | fixed |
| 9 | No brainstorming or planning | FR10.3 | AI-DLC record and [how-we-build.md](how-we-build.md) (u7) | Verification step: `aidlc/spaces/default/intents/261204-mentor-fixes/inception/requirements-analysis/requirements.md` exists and is approved | documented |
| 10 | Vision not settled | FR10.1 | [vision.md](vision.md) (u7) | Verification step: doc reviewed at the Code Generation gate | documented |
| 11 | AI code not corrected | FR10.3, FR11.1, FR11.2 | Reviews per stage, Ruff/ESLint/Prettier, local check in git hooks (u2) | `backend/tests/repo/test_git_hooks.py::test_commit_on_main_runs_the_full_check`; `backend/tests/repo/test_diff_coverage.py` | fixed |
| 12 | Unclear where code ends up | FR2.1, FR10.3 | Folder map and "where code goes" table (u7) | `backend/tests/repo/test_check_docs_paths.py::test_current_tree_passes`; [how-we-build.md](how-we-build.md) | fixed |
| 13 | No research on structure or competitors | FR10.2 | Research note (u7) | Verification step: `docs/research/project-structure-and-competitors.md` reviewed at the gate | documented |
| 14 | No context management | FR6.1, FR6.2, FR6.3 | Bounded history, richer summary, session rebuild from `chat_turns` (u4) | `backend/tests/agent/test_context_bounds.py::test_long_tool_result_is_cut_with_marker`; `backend/tests/app/test_session_rebuild.py::test_orchestrator_seeds_summary_and_past_messages`; `backend/tests/app/test_chat_sessions.py::test_conversation_survives_a_restart` | fixed |
| 15 | No AIDLC / control hub | FR6.4, FR10.3 | AI-DLC adopted; 150-line CLAUDE.md limit and `.claudeignore` (u2, u4) | `backend/tests/repo/test_check_claude_context.py::test_current_repo_passes` | fixed |
| 16 | Bad first screen (sidebar) | FR7.3 | Customer view first; operator tools only after operator sign-in (u6) | `frontend/src/pages/SupportChatPage.test.tsx`; `frontend/src/hooks/useOperatorAccess.test.tsx` | fixed |
| 17 | No design research | FR7.1, FR7.2 | Dated critique and research note before UI changes (u6) | Verification step: `docs/design/2026-12-07-chat-ui-critique.md` and `docs/design/2026-12-07-support-chat-research.md` exist | documented |
| 18 | Visible layer neglected | FR7.4, FR7.5 | Inter font, tested colour contrast, focus rings, labelled fields (u6) | `frontend/src/a11y.test.tsx`; `frontend/src/theme/colors.test.ts` | fixed |
| 19 | Thin docs | FR9.1, FR9.4 | Hand-off docs, complete API contract, docs-path check (u2, u7) | `backend/tests/repo/test_docs.py::test_every_route_is_in_the_contract_with_its_access`; `backend/tests/repo/test_check_docs_paths.py::test_current_tree_passes` | fixed |
| 20 | No cloud deploy plan | FR9.2 | [cloud-deployment-plan.md](cloud-deployment-plan.md), no live deploy (u7) | `backend/tests/repo/test_docs.py::test_cloud_plan_has_secrets_rollback_and_approval`; verification step: plan reviewed at the gate | documented |
| 21 | POC level | FR8, FR9.3, FR11 | Operator mode and Bearer token, proxy blocks, quality gates, [production-readiness.md](production-readiness.md) (u2, u5, u7) | `backend/tests/app/test_operator_auth.py::test_a_wrong_token_is_invalid_without_an_exception`; `backend/tests/repo/test_nginx_config.py::test_every_operator_path_is_answered_404_by_nginx`; `backend/tests/app/test_route_inventory.py::test_every_route_is_classified` | fixed |
| 22 | Unstable features | FR5.1-FR5.5 | Backend root fix, visible start-up failures, honest readiness, Knowledge-tab field fix, logged errors (u1, u3, u4, u6) | `backend/tests/mcp/test_mcp_startup.py::test_crashing_server_is_down_with_error_and_others_stay_up`; `backend/tests/app/test_health_ready.py::test_one_server_down_is_503_naming_it`; `backend/tests/app/test_swallowed_errors.py::test_failing_server_is_logged_and_shown_down`; `backend/tests/repo/test_skeleton_check.py::test_grounded_approved_final_reply_passes`; `frontend/src/components/inspector/KnowledgeTab.test.tsx` | fixed |
| 23 | Vector DB after file removal unverified | FR4.1-FR4.3 | Explicit kb-sync; Reset never changes the knowledge base (u3) | `backend/tests/rag/test_kb_end_to_end.py::test_answers_survive_removed_files_and_reset`; `backend/tests/rag/test_kb_end_to_end.py::test_kb_sync_adds_a_new_policy_then_removes_it`; `backend/tests/rag/test_rag.py::test_retrieval_works_after_source_files_removed` | fixed |
| 24 | Free AI tools limit work | closed (Q8) | The person moved to a paid Claude plan | Verification step: decision Q8 in the AI-DLC requirements record | closed |
| 25 | Work stalled when credits ran out | closed (Q8), FR6.4 | Paid plan; lean assistant context saves tokens (u2) | `backend/tests/repo/test_check_claude_context.py::test_current_repo_passes` | closed |
| 26 | Coding tool didn't fit AIDLC | closed, FR10.3 | AI-DLC running in Claude Code | Verification step: the AI-DLC record `aidlc/spaces/default/intents/261204-mentor-fixes/aidlc-state.md` | closed |
