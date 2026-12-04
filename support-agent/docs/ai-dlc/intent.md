# Project intent

## Goal

Build a convincing, safe customer-support assistant for a demo online shop. It
should help a signed-in customer with order status, delivery, returns, refunds,
cancellations, and shop-policy questions. It should use the shop's data and
published policies, and hand cases to a person when it cannot safely complete
them.

## Who it is for

- **Customer:** wants a useful answer or next step without repeating their
  account details.
- **Support operator:** needs visibility into what the assistant checked and
  which cases need follow-up.
- **Project team:** needs a demonstrable example of multi-agent, MCP, RAG, and
  evaluation building blocks.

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

## Boundaries

- This is a demo shop using seeded accounts and data, not a production support
  system.
- Do not put real customer information or credentials in the repository,
  prompts, or demo.
- Project-development planning belongs in `docs/ai-dlc/` and `AGENTS.md`;
  customer-facing behavior belongs in the support-agent code and its prompts.

## Process note

This project uses a lightweight, human-reviewed AI-DLC-style workflow. These
documents do not mean the project has adopted or integrated the AWS AIDLC
open-source repository.
