# Entities: u1-walking-skeleton

This unit adds no business data. Its entities are the runtime facts the start-up path, the readiness check and the skeleton check reason about. Shop tables (`customers`, `orders`, ...) and `kb_chunks` already exist and are only read or initialised here.

```yaml
entities:
  - name: BackendRoot
    description: The folder that holds servers.json, the MCP server scripts, db/ and rag/. Every subprocess the web app starts runs from it.
    attributes:
      - {name: path, type: path, required: true, constraints: "contains servers.json"}
    relationships:
      - {to: McpServerConfig, cardinality: "1..1", direction: "BackendRoot holds the McpServerConfig file"}
  - name: ProjectRoot
    description: The parent of BackendRoot (support-agent/ locally). Holds .env and the optional built frontend.
    attributes:
      - {name: path, type: path, required: true, constraints: "equals BackendRoot's parent"}
  - name: McpServerConfig
    description: The list of expected MCP servers (servers.json).
    attributes:
      - {name: servers, type: "map name -> start arguments", required: true, constraints: "exactly the five names orders, payments, shipping, tickets, knowledge today"}
  - name: McpServerStatus
    description: The start-up outcome of one expected MCP server.
    attributes:
      - {name: name, type: string, required: true, unique: true}
      - {name: state, type: enum, required: true, allowed: [up, down], default: down}
      - {name: error, type: string, required: false, constraints: "set when state is down; no secrets"}
    relationships:
      - {to: McpServerConfig, cardinality: "N..1", direction: "one status per configured server"}
  - name: ReadinessReport
    description: The answer of /health/ready.
    attributes:
      - {name: ready, type: boolean, required: true}
      - {name: database, type: enum, required: true, allowed: [up, down]}
      - {name: servers, type: "list of McpServerStatus", required: true}
      - {name: missing, type: "list of server names", required: true, constraints: "names whose state is not up"}
  - name: DatabaseInitState
    description: What the init step finds before it acts.
    attributes:
      - {name: shop_schema_present, type: boolean, required: true, constraints: "true when the customers table exists"}
      - {name: knowledge_rows, type: integer, required: true, min: 0, constraints: "row count of kb_chunks; 0 when the table is absent"}
  - name: EmbeddingModelCache
    description: Shared storage for the embedding model, used by the init step (ingest) and the knowledge MCP server (query embedding).
    attributes:
      - {name: location, type: path, required: true, constraints: "on a named volume mounted by both"}
  - name: SkeletonCheckRun
    description: One run of the scripted end-to-end check.
    attributes:
      - {name: customer, type: string, required: true, default: "ravi@example.com"}
      - {name: question, type: string, required: true, default: "How long do I have to return an item?"}
      - {name: outcome, type: enum, required: true, allowed: [pass, fail]}
      - {name: failures, type: "list of strings", required: true, constraints: "empty exactly when outcome is pass"}
```

Summary: the start-up path depends on two folders (`BackendRoot`, `ProjectRoot`) that are computed today one level too high. `McpServerStatus` and `ReadinessReport` make start-up failures visible. `DatabaseInitState` decides what the first-run init does, and `EmbeddingModelCache` keeps the model download to one. `SkeletonCheckRun` is the end-to-end proof.
