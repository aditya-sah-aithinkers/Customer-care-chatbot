# Team Allocation

A **mob** is the group that builds a Bolt together; a **Bolt** is one build pass over one unit of work, ending in merged, running code. Team Formation did not run in this plan (classic base), so every Bolt is built by the AI developer agent working with you, one Bolt at a time (Q3: serial).

| Bolt | Unit | Builds it | Supporting roles (design and review stages) | You (the person) |
|---|---|---|---|---|
| B1 | u1-walking-skeleton | aidlc-developer-agent | architect (functional design, NFRs), quality (build and test) | Approve the plan; approve the skeleton demo |
| B2 | u2-quality-gates | aidlc-developer-agent | architect, quality | Approve the plan and the gate set |
| B3 | u5-operator-security | aidlc-developer-agent | architect, devsecops (NFRs), quality | Approve the plan |
| B4 | u6-chat-ui | aidlc-developer-agent | design (critique, research), architect, quality | Approve the plan; review the critique and redesign |
| B5 | u3-knowledge-base | aidlc-developer-agent | architect, quality | Approve the plan |
| B6 | u4-context-and-resilience | aidlc-developer-agent | architect, quality | Approve the plan |
| B7 | u7-handoff-docs | aidlc-developer-agent | product (vision, research), architect, quality | Approve the plan; read the docs as the mentor would |

Rules that apply to every Bolt (project.md Mandated): TDD with the test-driven-development skill; systematic debugging for any bug; ask you before changing the Triage → Policy → Checker flow or any MCP tool's inputs or outputs; keep the mentor-issue checklist current.
