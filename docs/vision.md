# Vision and problem statement

Settles mentor issue 10 ("vision not settled").

## Who it is for

- **Customers of a small online shop** (Morrow) who want an answer about an order, a refund, a
  delivery or a shop policy without waiting for an email reply.
- **Support staff and the shop owner**, who want routine questions answered correctly and only
  the hard cases handed to a person.
- **Engineers evaluating the approach** (mentors, reviewers), who want to see how a multi-agent
  LLM system can be made trustworthy.

## The problem

Small shops answer the same questions again and again: "where is my order", "can I return
this", "what is your gift-card policy". A plain chatbot either answers from memory and invents
policy, or cannot act on orders. A wrong refund amount or an invented policy costs money and
trust.

## What we build

A support chat that answers from the shop's own data and policies and checks itself before it
answers: Triage stops off-topic messages, Policy looks up orders and policy documents through
MCP tools, and Checker rejects replies whose numbers or claims the tools did not show. When it
cannot answer safely, it opens a ticket for a person instead of guessing.

## Success measures

| Measure | Target | How it is measured |
|---|---|---|
| Grounded policy answers | the scripted policy question is answered from `returns_and_refunds.md` and approved by the Checker | `scripts/skeleton_check.py` in `scripts/verify.sh` |
| Retrieval quality | every evaluation question finds its expected document; out-of-scope questions are rejected | `python -m rag.eval_retrieval --verbose` from `backend/` |
| No unverified claims | a reply with an amount, order or ticket number the tools did not return is rejected | `backend/tests/agent/test_multi_agent.py` |
| Start from a clean machine | one command to a ready stack | `docker compose up` then `/health/ready` returns 200 |
| Code quality | 80% line coverage on new and changed code; lint and type checks clean | `scripts/check.sh` |
| Accessible UI | no axe violations; keyboard-only path works | `frontend/src/test/a11y.test.tsx` |

## Demo acceptance criteria

- The customer can ask about an order and get facts supported by the order tools.
- Policy answers use retrieved policy passages rather than model memory.
- Refund and cancellation actions follow tool-enforced eligibility and report
  success only when the tool confirms it.
- Unsupported or failed cases are handed to a human instead of receiving an
  invented answer.
- The UI makes the agent steps and tool activity understandable to a demo
  audience.
- Automated tests pass, and retrieval changes are checked with the retrieval
  evaluation.

## Out of scope

- Real customer accounts and login (demo customer picker only).
- Real payments: the payment gateway is a mock (`backend/mcp_server/mock_gateway.py`).
- A live cloud deployment (a written plan exists: [cloud-deployment-plan.md](cloud-deployment-plan.md)).
- Languages other than English, voice, email and other channels.
- Real customer data: all data is demo data. Never put real customer information or
  credentials in the repository, prompts or demo.
