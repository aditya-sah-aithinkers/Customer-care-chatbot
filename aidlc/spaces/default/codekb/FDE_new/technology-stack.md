# Technology Stack

## Languages and runtimes

- Python 3.11 or later (image `python:3.11-slim`)
- TypeScript 5.7 on Node 22
- SQL (PostgreSQL 16 with pgvector), Bash

## Backend

| Library | Version | Use |
|---|---|---|
| fastapi | 0.165.2 | HTTP API |
| uvicorn | 0.55.0 | server |
| pydantic | 2.14.4 | schemas |
| mcp | 1.30.0 | MCP servers and client |
| psycopg, psycopg-pool | 3.3.9, 3.3.3 | database |
| fastembed | 0.9.1 | embeddings |
| openai | 3.65.0 | LLM client (Gemini, Groq, Ollama, custom) |
| httpx | 0.29.0 | HTTP client |
| python-dotenv | 1.2.4 | `.env` |
| faker | 40.69.0 | seed data |

## Frontend

React 18.3, Vite 6, Tailwind CSS 3.4, lucide-react 0.468, Inter font from `@fontsource/inter`.

## Test and quality tools

pytest 9.2.0, pytest-cov 7.1.0, diff-cover 12.0.0, Ruff 0.17.6, pip-audit 2.10.1; Vitest 5.1 with V8 coverage, React Testing Library 16, vitest-axe, jsdom 29, ESLint 10, Prettier 3.10.

## Infrastructure

Docker Compose, nginx 1.27-alpine, `pgvector/pgvector:pg16`, GitHub Actions.
