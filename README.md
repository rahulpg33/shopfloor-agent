# shopfloor-agent

[![CI](https://github.com/rahulpg33/shopfloor-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/rahulpg33/shopfloor-agent/actions/workflows/ci.yml)

Self-hosted maintenance agent for a production line: a local LLM (Ollama) answers questions from operators and technicians
by calling tools on a real PostgreSQL database through my own MCP server. Model, database and agent run on one laptop;
only the optional tracing goes to Langfuse Cloud (self-hostable for a real factory).

> **Status: complete** (8 milestones, Nov–Dec 2026). See [docs/learning-log.md](docs/learning-log.md) for the step-by-step log.

## Demo

![Demo: log in as a technician in Swagger, ask the agent about CNC-03, get an answer built from two MCP tools, then see the run as a Langfuse timeline](docs/demo.gif)

*Screenshots from one real run (Swagger UI, local, CPU only), ending with its Langfuse trace. About 60 s of waiting for the model is cut out.*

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
Browser / Swagger
   │  POST /token (username + password) → JWT          POST /ask + JWT
   ▼
FastAPI ── checks JWT → user + role ──► LangGraph agent (qwen3.5:4b via Ollama, local)
                                            │ tool calls (operator: 4 read tools,
                                            │             technician: + create_ticket)
                                            ▼
                                     my MCP server (stdio, one process per request,
                                     knows the user; re-checks the role)
                                            │ parameterized SQL         │ every call
                                            ▼                           ▼
                                     PostgreSQL 18 (Docker):     audit_log table
                                     machines, tickets, parts    (ok / error / denied)

Every run is traced in Langfuse (user, role, model calls with tokens, tool calls with time).
```

## Results (measured, CPU only)

Eval set: 25 cases (lookups, lists, stock, tickets, unknown machines, permissions), each run 3 times with `qwen3.5:4b`,
always starting from the same demo data. Raw results: `evals/results/`.

| Metric | Baseline (run_2026-12-11_1919) | After fixes (run_2026-12-11_2028) |
|---|---|---|
| Rule-based score | 72/75 (96 %), 24/25 in every repeat | **75/75 (100 %)**, 25/25 in every repeat |
| After human review of a known rule blind spot | 71/75 (95 %) | **75/75** |
| "Is CNC-03 OK?" mentions its open ticket | 0/3 | **3/3** |
| "Which machines are not running?" correct | 2/3 | **3/3** |
| Average time per question | 23.4 s | 23.0 s |

**What fixed it:** not the prompt (a rule for the first case was already in the system prompt and was ignored), but the
**tool results**: `get_machine_status` now also returns the machine's open tickets, and both machine tools return a computed
`is_running` instead of leaving the meaning of "warning" to the model. No regressions in any other case.

**Limits:** 25 cases written by me, partly after seeing the failures, so 100 % here does not mean the agent is perfect;
new unseen cases and more repeats would be the next step. An LLM judge (same 4B model) agreed with my reference labels
in only 7/9 cases, so it is used to flag answers for human review, not as the score.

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

Evals (local only, need Ollama; about 10 min per repeat on a CPU):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\reset_db.ps1   # clean demo data (empties users: re-run create_user.py)
uv run python evals/run_evals.py --repeat 3                      # raw results to evals/results/
uv run python evals/score_rules.py                               # rule-based score, per repeat
uv run python evals/judge.py                                     # optional LLM judge + agreement with reference labels
```

## What I'd improve

- **More and unseen eval cases** (written by someone else) and more repeats, to avoid overfitting the 25 cases I wrote.
- **A more reliable judge:** give it the user's role, and test a stronger model; today it agrees with my labels in 7/9 cases.
- **One MCP connection per app** instead of starting the MCP server for every request (~1.3 s each).
- **Self-hosted Langfuse** for a real factory, so traces never leave the company.
- **A separate test database**, so tests and evals don't write into the demo data's audit log.
- **Speed:** a GPU or a faster model; on this CPU the model is ~99 % of the time (tools take milliseconds).

## License

MIT
