# Cloud deployment plan

Status: **plan only, nothing is deployed** (mentor issue 20; team decision: no live deploy in
this work). The local run is in [setup.md](setup.md); [deployment.md](deployment.md) holds the
older notes on the Docker images.

## Platform

**Chosen: AWS ECS on Fargate** with Amazon RDS for PostgreSQL (pgvector extension), an
Application Load Balancer and AWS Secrets Manager. It runs the existing images unchanged, keeps
the MCP servers as child processes of the backend, and needs no cluster administration.

Rejected alternatives:

| Option | Why not now |
|---|---|
| Kubernetes (EKS/GKE) | Far more operating effort than one backend and one frontend need. |
| Serverless functions (Lambda / Cloud Functions) | Long SSE streams and stdio MCP child processes do not fit short-lived functions. |
| Single VM with Docker Compose | Cheapest, but no managed database backups, no rolling deploys, one point of failure. |
| Google Cloud Run + Cloud SQL | A close second; picked AWS for Secrets Manager and RDS familiarity. Either works. |

## Services

| Service | Runs |
|---|---|
| ECS service `backend` | `infra/backend.Dockerfile`; FastAPI plus the 5 MCP servers as stdio children |
| ECS service `frontend` | `infra/frontend.Dockerfile`; nginx with the public `infra/nginx.conf` (operator paths answer 404) |
| RDS PostgreSQL 16 + pgvector | Shop data, `chat_turns`, `kb_chunks` |
| ALB | HTTPS (ACM certificate), routes `/api` and `/health` to backend, the rest to frontend |
| ECR | Image registry |
| CloudWatch Logs | `component=... event=...` lines from both services |

The backend is not reachable directly from the internet (security group allows the ALB only).

## Environment matrix

| Setting | dev (local) | staging | production |
|---|---|---|---|
| Deploy trigger | `docker compose up` | every merge to `main` | manual approval after staging |
| Backend tasks | 1 | 1 | 1 (see single-replica limit) |
| Database | Compose `db` | RDS `db.t4g.micro` | RDS `db.t4g.small`, Multi-AZ, daily backups |
| `OPERATOR_MODE` | on or off | off | off |
| LLM | free tier or Ollama | paid key, low limits | paid key |
| Data | demo seed | demo seed | demo seed (no real customer data) |

## Secrets

- `DATABASE_URL`, the LLM API key and (only if ever needed) `OPERATOR_TOKEN` live in AWS Secrets
  Manager and are injected into the task as environment variables.
- Never in images, the repository, Terraform state outputs or logs. `.env` is local only.
- Rotation: database password via RDS rotation; LLM key by hand every 90 days.

## Database migrations

A one-shot ECS task from the backend image runs `backend/db/apply_migrations.py` before the new backend
version starts (the same order as the Compose `init` service). Migrations are additive; a
destructive change needs its own plan. The demo seed runs only on an empty database.

## MCP server hosting

The five MCP servers stay stdio child processes of the backend, started from
`backend/servers.json`, so they scale with the backend task. `/health/ready` reports each one,
and the ALB health check uses it.

## Knowledge-base sync (kb-sync)

Policy files ship in the backend image (`backend/knowledge/`). After a deploy that changes them,
a one-shot task runs `python rag/ingest.py --sync`. It refuses to empty the knowledge base and
changes nothing on failure. Reset never touches the knowledge base.

## Cost estimate (rough, monthly, us-east-1)

| Item | Staging | Production |
|---|---|---|
| Fargate (2 small tasks) | about 20 USD | about 40 USD |
| RDS | about 15 USD | about 60 USD (Multi-AZ) |
| ALB | about 20 USD | about 20 USD |
| Logs, ECR, Secrets Manager | about 5 USD | about 10 USD |
| LLM usage | low | depends on traffic |

Estimates from general list prices, to be checked with the AWS pricing calculator before use.

## Rollback

- Each deploy is a new ECS task definition revision; roll back by redeploying the previous
  revision (ECS deployment circuit breaker rolls back automatically on failed health checks).
- Migrations are additive, so the previous version still runs on the new schema.
- Database: restore from the RDS automated snapshot taken before the deploy.

## Release process

1. Merge to `main`; CI runs the local check.
2. Build and push images tagged with the commit SHA; deploy to staging.
3. Smoke check: `GET /health/ready` returns 200, then the scripted chat question from
   `scripts/skeleton_check.py`.
4. Production deploy waits for a manual approval (tech lead and product owner), then repeats the
   smoke check; a failed check triggers the rollback above.
