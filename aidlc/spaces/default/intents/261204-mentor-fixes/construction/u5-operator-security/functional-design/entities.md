# Entities: u5-operator-security

Sources: `inception/units-generation/unit-of-work.md` (U5), `inception/requirements-analysis/requirements.md` (FR8.1, FR8.2, NFR5, NFR9), answers Q1-Q6 in `functional-design-questions.md`, and the existing routes in `backend/app/api/` and `infra/nginx.conf`. There is no `components.md`; the existing code structure stands in for the domain design. Nothing is stored in the database: every entity is configuration or a request-time value.

```yaml
entities:
  - name: OperatorSettings
    description: Operator mode and token, read once from the environment at start-up.
    attributes:
      - { name: mode, type: enum, required: true, allowed: ["on", "off"], defaults: "off", constraints: "env OPERATOR_MODE; any value other than on/off refuses start-up" }
      - { name: token, type: secret string, required: false, min: 32,
          constraints: "env OPERATOR_TOKEN only; required and at least 32 characters when mode is on; never logged or returned" }

  - name: OperatorEndpoint
    description: A route that only an operator may call.
    attributes:
      - { name: method_and_path, type: string, required: true, unique: true }
      - { name: group, type: enum, required: true, allowed: [admin, tool_console, gateway, demos, database_viewer, inspector] }
    relationships:
      - { to: OperatorSettings, cardinality: "n to 1", direction: "guarded by" }

  - name: PublicEndpoint
    description: A route anyone may call.
    attributes:
      - { name: method_and_path, type: string, required: true, unique: true }

  - name: OperatorCredential
    description: The token presented on one request.
    attributes:
      - { name: header, type: string, required: false, constraints: "Authorization: Bearer <token>" }
      - { name: outcome, type: enum, required: true, allowed: [missing, invalid, valid] }

  - name: OperatorStatus
    description: The public answer to "is operator mode on, and is my token right?".
    attributes:
      - { name: enabled, type: boolean, required: true }
      - { name: authorized, type: boolean, required: false, constraints: "present only when a credential was sent; false when mode is off" }

  - name: ProxyConfig
    description: An nginx configuration in front of the frontend and backend.
    attributes:
      - { name: file, type: string, required: true, allowed: ["infra/nginx.conf", "infra/nginx.local.conf"] }
      - { name: forwards_operator_endpoints, type: boolean, required: true,
          constraints: "false for nginx.conf (public); true for nginx.local.conf (local operator use only)" }
```

## Endpoint classification (Q1)

| Group | Operator endpoints |
|---|---|
| admin | `POST /api/reset` |
| tool_console | `POST /api/call` |
| gateway | `GET /api/gateway`, `POST /api/gateway`, `POST /api/gateway-demo` |
| demos | `POST /api/race`, `POST /api/scenarios/run` |
| database_viewer | `GET /api/db`, `GET /api/db/{name}` |
| inspector | `GET /api/tools`, `GET /api/audit`, `GET /api/refunds`, `GET /api/escalations`, `GET /api/outbox`, `GET /api/lost-reports` |

Public: `GET /api/llm`, `GET /api/customers`, `POST /api/chat/start`, `POST /api/chat/stream`, `GET /api/operator/status` (new), `GET /health/live`, `GET /health/ready`.

## Summary

| Entity | Kind | Change in this unit |
|---|---|---|
| OperatorSettings | Environment | New: mode (default off) and token |
| OperatorEndpoint | Route set | 14 routes guarded |
| PublicEndpoint | Route set | Unchanged, plus `/api/operator/status` |
| OperatorCredential | Request header | New: `Authorization: Bearer` |
| OperatorStatus | HTTP response | New public route |
| ProxyConfig | nginx files | `nginx.conf` blocks operator routes; new `nginx.local.conf` |
