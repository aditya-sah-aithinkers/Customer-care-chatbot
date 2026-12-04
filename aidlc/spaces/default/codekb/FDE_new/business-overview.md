# Business Overview

## Business Domain

Customer support for a small demo online shop called "Morrow". The application is an AI support assistant that a signed-in customer chats with about their own orders. It is explicitly a demo and teaching system: seeded customers and orders, a mock payment provider and a mock carrier (support-agent/docs/ai-dlc/intent.md, "Boundaries").

## Purpose

Show a safe, explainable multi-agent support assistant that:

- answers order questions from real order records (through MCP tools, not model memory);
- answers policy questions only from retrieved policy passages (RAG over pgvector);
- performs refunds, store credit, cancellations, lost-package reports and escalations only when tool-enforced rules allow it;
- hands the case to a human (an escalation ticket) when it cannot finish safely;
- makes every step visible to a demo audience (live timeline of triage, tool calls and checker verdicts).

## Actors

| Actor | What they do | Where in code |
|---|---|---|
| Customer (demo account) | Picks one of six demo accounts and chats | frontend `CustomerSwitcher`, `POST /api/chat/start` |
| Support operator / presenter | Opens the Inspector, Database viewer, Reset, tool console | `InspectorDrawer`, `DatabaseModal`, `ResetModal`, `/api/call`, `/api/scenarios/run` |
| Human support team | Receives escalation tickets (rows in `escalations`) | tickets MCP server |
| Developer | Runs the terminal chat and LLM self-check | `backend/agent/chat.py`, `backend/agent/check_llm.py` |

## Key Functionality

1. **Chat pipeline** (one orchestrator, three stages): Triage classifies the message (keyword rules first, model only when unsure) and stops off-topic requests; the Policy agent calls tools and drafts a reply; the Checker validates the draft with code checks and, for policy answers, a model review. A rejected draft gets one revision; a second rejection creates a human ticket.
2. **Order and shipping look-ups**: status, items, payment, shipment, delivery estimate, tracking.
3. **Money movement with guardrails**: refund eligibility, refunds (two-phase reserve then settle against a mock gateway), store credit, cancellation. Rules: 30-day return window, final-sale items, remaining balance, cumulative auto-refund limit of 100.00 per order (support-agent/backend/mcp_server/policy.py).
4. **Escalation and messaging**: tickets (max 3 open per customer), ticket notes, outbox emails (max 5 per hour, never really sent).
5. **Policy RAG**: 7 Markdown policy documents chunked by heading, embedded (bge-small, 384 dims) into `kb_chunks`, searched with hybrid vector + keyword Reciprocal Rank Fusion and a confidence threshold.
6. **Demo tooling**: database viewer with "changed since reset" highlighting, one-click reset, gateway failure modes (reject, timeout before/after), concurrency race demo, scripted scenario runner.

## Business Rules (source of truth)

| Rule | Value | Location |
|---|---|---|
| Return window | 30 days from delivery | mcp_server/policy.py `RETURN_WINDOW_DAYS` |
| Automatic refund limit | cumulative 100.00 per order | mcp_server/policy.py `AUTO_REFUND_LIMIT` |
| Lost package | 3+ days past ETA or carrier exception | mcp_server/policy.py `LOST_AFTER_DAYS_LATE` |
| Open tickets per customer | 3 | mcp_server/tickets_server.py |
| Emails per customer per hour | 5 | mcp_server/tickets_server.py |
| Identity | taken from the chat session, never from the model | agent/mcp_tools.py `prepare_args` |

## Business Context for the Active Intent (mentor-fixes)

The intent asks to fix every issue a mentor raised. The current code already reflects a restructure that responds to several of them (see code-quality-assessment.md, "Mentor Feedback Evidence"). The business behaviour above is unchanged by that restructure; the remaining gaps are reliability, deployability, security of the demo admin surface, and verification depth.
