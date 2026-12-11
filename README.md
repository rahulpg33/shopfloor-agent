# shopfloor-agent

[![CI](https://github.com/rahulpg33/shopfloor-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/rahulpg33/shopfloor-agent/actions/workflows/ci.yml)

Self-hosted maintenance agent for a production line: a local LLM (Ollama) answers questions from operators and technicians
by calling tools on a real PostgreSQL database through my own MCP server. Everything runs on one laptop, so no factory data
leaves the machine.

> **Status: work in progress (milestone 7 of 8 done).** Improvements based on the evals, a before/after comparison and a demo
> are not built yet. See [docs/learning-log.md](docs/learning-log.md) for the step-by-step log.

## What works today

- **Database:** PostgreSQL 18 in Docker Compose with a fictional factory "Werk Nord" (machines, tickets, spare parts).
- **MCP server** (official Python SDK v2) with 5 tools: `list_machines`, `get_machine_status`, `list_open_tickets`,
  `check_spare_part`, `create_ticket` (input validation, parameterized SQL).
- **Agent:** LangGraph loop with `qwen3.5:4b` via Ollama (CPU only), using a small self-written MCP-to-LLM adapter.
- **Web API:** FastAPI with `POST /token`, `GET /me`, `GET /machines`, `POST /ask`, `GET /audit` and Swagger docs.
- **Security:** JWT login with argon2-hashed passwords; roles *operator* (read only) and *technician* (may create tickets),
  enforced twice (the operator's agent never sees `create_ticket`, and the MCP server refuses it); `created_by` comes from the
  login, never from the model; every tool call is written to an audit log (ok / error / denied).
- **Quality:** 29 pytest tests (tools against a real database, API with a fake agent, login with real tokens incl. expired and
  tampered tokens), ruff, GitHub Actions CI.
- **Tracing:** every agent run is traced with Langfuse (user, role, each model call with tokens, each tool call with time).
  Example finding: a cold model start made the same question take 38.6 s instead of 16.7 s (single runs).
  The demo uses Langfuse Cloud (EU); in a real factory you would self-host Langfuse so no data leaves the company.

## Architecture

```
FastAPI (/ask) ──► LangGraph agent (qwen3.5:4b via Ollama)
                        │ tool calls
                        ▼
                  my MCP server (stdio) ──► PostgreSQL 18 (Docker)
```

## Results (measured, CPU only)

Eval set: 25 cases (lookups, lists, stock, tickets, unknown machines, permissions), run 3 times each with `qwen3.5:4b`.

| Metric | Baseline (11 Dec 2026) |
|---|---|
| Rule-based score | 72/75 (96 %), 24/25 in every repeat |
| After human review of a known rule blind spot | 71/75 (95 %) |
| Average time per question | 23.4 s |

Known weaknesses: the agent never checks open tickets for a machine in *warning* (0/3), and sometimes counts
*warning* as "not running" (correct in 2/3). An LLM judge (same 4B model) agreed with my reference labels in 7/9 cases,
so it is used only to flag answers for human review. Raw results: `evals/results/`.

## Run it locally

Requirements: Docker Desktop, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com) with `ollama pull qwen3.5:4b`.

```powershell
copy .env.example .env          # then set your own POSTGRES_PASSWORD and JWT_SECRET
docker compose up -d            # database with demo data
uv sync
uv run python scripts/create_user.py marco technician "Marco Huber"   # asks for a password
uv run uvicorn shopfloor_agent.api:app --port 8000   # Swagger: http://127.0.0.1:8000/docs (Authorize = log in)
uv run pytest                   # tests (database must be running)
```

## License

MIT
