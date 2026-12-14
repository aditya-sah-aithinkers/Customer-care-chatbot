# Business Overview

## Purpose

Morrow is a customer support chatbot for a small demo online shop. A signed-in demo customer asks about orders, returns, refunds, cancellations, delivery and shop policy. The assistant answers from shop policy documents and real order records, and can act through tools.

## Key functionality

- Chat with live progress: triage, policy agent, checker.
- Order lookup, cancellation, refunds, store credit, shipment tracking, lost parcel reports.
- Escalation to a human with a ticket, and queued customer emails (nothing is really sent).
- Policy answers from a searchable knowledge base.
- Operator mode (off by default): reset demo data, database viewer, tool console, mock payment gateway switch, demos.

## Business rules

The rules live in `support-agent/backend/mcp_server/policy.py`: 30-day return window, final-sale items, no refund above what is left, 100.00 cumulative automatic refund limit per order, lost after 3 days past ETA. Tools enforce them; the model does not.

## Users and data

- Customers: 6 fixed demo accounts plus random seeded customers. All data is synthetic.
- Operator: holds a Bearer token.
- Existing demo data lives in the local Docker volume `support-agent_pgdata`.

## Current work

Intent `261211-flatten-layout` moves the contents of `support-agent/` to the repository root. Behaviour, the HTTP contract, MCP tool inputs and outputs, and the database data must stay the same.
