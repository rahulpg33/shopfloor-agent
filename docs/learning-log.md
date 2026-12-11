# shopfloor-agent: Learning Log

A running record of what I built, why, what went wrong and what I measured.
I add a section after every milestone. Everything here comes from runs I actually did.

**Author:** Rahul Girijan · **Started:** 9 Nov 2026 · **Last updated:** 22 Nov 2026

---

## Contents

1. [The project in one page](#1-the-project-in-one-page)
2. [My machine](#2-my-machine)
3. [M0: Setting up the workshop](#3-m0-setting-up-the-workshop)
   - [0.0 Preparation: freeing disk space](#00-preparation-freeing-disk-space)
   - [0.1 WSL2](#01-wsl2-linux-inside-windows)
   - [0.2 Docker](#02-docker)
   - [0.3 Limiting RAM with .wslconfig](#03-limiting-ram-with-wslconfig)
   - [0.4 Ollama: a local AI model](#04-ollama-a-local-ai-model)
   - [0.5 Python with uv](#05-python-with-uv)
   - [0.6 Git](#06-git)
   - [0.7 GitHub repo and first commit](#07-github-repo-and-first-commit)
   - [3b. M1: The factory database](#3b-m1-the-factory-database-postgresql-in-docker-compose)
   - [3c. Tool choices](#3c-tool-choices-why-this-tool-and-not-another)
   - [3d. M2: My own MCP server](#3d-m2-my-own-mcp-server)
   - [3e. M3: The agent](#3e-m3-the-agent-langgraph--qwen-using-my-mcp-tools)
   - [3f. M4: Web API, tests and CI](#3f-m4-web-api-tests-and-ci)
   - [3g. M5: Login, roles and audit log](#3g-m5-login-roles-and-audit-log)
   - [3h. M6: Tracing with Langfuse](#3h-m6-tracing-with-langfuse)
   - [3i. M7: Evals and baseline](#3i-m7-evals-and-baseline)
   - [3j. M8: Improve, measure, present](#3j-m8-improve-measure-present)
4. [Measurements](#4-measurements)
5. [Problems I hit and how I fixed them](#5-problems-i-hit-and-how-i-fixed-them)
6. [Command cheat sheet](#6-command-cheat-sheet)
7. [Glossary](#7-glossary)
8. [Interview talking points](#8-interview-talking-points)
9. [Roadmap and status](#9-roadmap-and-status)

---

## 1. The project in one page

**What:** a maintenance assistant for a production line that runs entirely on my laptop.
An operator or technician asks something like *"Is machine CNC-03 OK? If not, open a ticket."*
The agent checks real data through tools, respects the user's role, and every request is traced and scored.

**Why this project:** my previous work (an LLM app at 3Kubik GmbH) already covers RAG and Azure deployment.
This project fills the gaps I see in junior AI Engineer job ads in Germany:
a real agent framework, evals with scores, tracing, a self-hosted LLM, FastAPI, PostgreSQL and access control.

**Architecture (planned):**

```
 User (Swagger UI / curl)
   │ 1. log in → token with role: operator | technician
   ▼
 FastAPI  (/login  /chat  /health  /metrics)
   │ 2. checks the token, keeps only the tools this role may use
   ▼
 LangGraph agent ──── thinks with ───► Ollama (Qwen 3.5 4B, on my CPU)
   │ 3. calls tools over MCP
   ▼
 My MCP server: get_machine_status · list_open_tickets · check_spare_part · create_ticket*
   │ 4. reads and writes                               (* technician only)
   ▼
 PostgreSQL (machines · tickets · spare_parts · audit_log)

 Every request → trace in Langfuse · Every push → GitHub Actions tests · 25 eval cases → score table
```

**Core concepts**

| Concept | Plain meaning | In this project |
|---|---|---|
| LLM | A model that reads text and writes text | Qwen 3.5 4B in Ollama |
| Tool | A normal function the model may ask to run | `get_machine_status("CNC-03")` |
| Agent | A loop: think → call a tool → read the result → think again → answer | LangGraph |
| MCP server | A standard way to offer tools to any AI app | My own server (MCP Python SDK v2) |
| Eval | An automatic test for AI behaviour that gives a score | 25 cases, before/after table |
| Trace | A recording of every step of one request | Langfuse Cloud (free tier) |
| RBAC | Role-based access control | Operator reads, technician may create tickets |

**Rule I follow:** never invent results. Every number in this repo comes from a run I did.

---

## 2. My machine

The hardware decides the design: no GPU means CPU inference, a small model and short answers.

| Part | Value | Consequence |
|---|---|---|
| Laptop | Dell Inspiron 14 5410, Windows 11 | Everything local, cost 0 EUR |
| CPU | Intel Core i5-11320H | Runs a 4B quantized model at ~9.5 tokens/s |
| RAM | 16 GB | WSL2/Docker capped at 5 GB; model uses ~3.1 GB |
| GPU | Intel Iris Xe (integrated) | No CUDA → Ollama on CPU, not vLLM |
| Disk C: | 252 GB partition | Keep 20–30 GB free for images and models |

**RAM budget while working:** Windows + VS Code + apps ~6 GB · model ~3–4 GB · WSL2 + Docker max 5 GB.

---

## 3. M0: Setting up the workshop

**Goal of M0:** install and verify every tool the project depends on, before writing project code.
**Status:** done (22 Nov 2026).

### 0.0 Preparation: freeing disk space

- **Problem:** C: had only **10.8 GB free** of 252 GB. Docker images and AI models need far more.
- **How I found the space:** Settings → System → Storage. The "Temporary files" and "Other" categories
  showed the big items: old installers and videos in Downloads, a full Recycle Bin, unused apps, old Python environments.
- **Before deleting:** I checked that my thesis files were backed up. Trained YOLOv8 weights and the final report
  are in `F:\Thesis`; I compared files by exact size to confirm the copies were identical.
- **Removed:** Recycle Bin contents, Siemens NX + its installer, Microsoft Clipchamp, Anaconda3, an old
  `yolov5_env`, and old videos and installers.
- **Lessons:** always verify backups before deleting; `Shift + Delete` skips the Recycle Bin;
  uninstallers need an admin "Yes" that only the user can give.

### 0.1 WSL2 (Linux inside Windows)

**What:** Windows Subsystem for Linux 2 runs a **real Linux kernel** in a lightweight virtual machine inside Windows.
A **distribution (distro)** is the Linux flavour on top; mine is **Ubuntu**.

**Why:** Docker containers are a Linux technology, and most servers and AI tools run on Linux.
WSL**1** only translated Linux calls and could not run Docker; WSL**2** has a real kernel, so it can.

**Background:** the **kernel** is the core of an operating system that talks to the hardware.
Windows and Linux have different kernels, so Linux programs cannot run directly on Windows.

**What I did**

| Step | Command | Why |
|---|---|---|
| 1 | PowerShell **as administrator** | Installing WSL changes Windows features |
| 2 | `wsl --status` | Check first: it was not installed |
| 3 | `wsl --install` | Installed WSL 3.0.5 and enabled *Virtual Machine Platform* |
| 4 | Restart | Windows only switches features on at boot |
| 5 | `wsl --install -d Ubuntu` | Ubuntu didn't install automatically; `-d` = distribution |
| 6 | Created Linux user + password | Linux has its own accounts; the password is invisible while typing |
| 7 | `uname -a` | Proof: `Linux … 6.18.58.1-microsoft-standard-WSL2 … x86_64` |
| 8 | `wsl -l -v` | `Ubuntu  Running  2` → version 2 confirmed |

**Reading the Linux prompt:** `rahul@ValkNut:/mnt/c/WINDOWS/system32$` = user @ computer : current folder, `$` = ready.
`/mnt/c` is the Windows C: drive seen from Linux; my Linux home is `~` = `/home/rahul`.

**Summary:** WSL2 = a real Linux kernel in a light VM inside Windows. I need it because Docker and most AI/server tools are built for Linux.

### 0.2 Docker

**Problem it solves:** "it works on my machine" — code fails elsewhere because the environment differs.

**What:** Docker packs a program with everything it needs into a **container** that runs the same everywhere.

| Word | Meaning | Analogy |
|---|---|---|
| Image | Read-only template: program + dependencies | Recipe / a class |
| Container | A running copy made from an image | A cooked dish / an object |
| Docker Hub | Public registry of images | App store |
| Pull | Download an image | — |
| Dockerfile | Instructions to build your own image | Writing a recipe |
| Docker Compose | One file that starts several containers together | A full menu |
| Port mapping (`5432:5432`) | Opens a door from my laptop into a container | — |
| Volume | Storage outside the container that survives restarts | — |
| Tag (`:latest`, `:17`) | An image's version label; pin exact versions in projects | — |

**Container vs. virtual machine:** a VM has its own full OS and kernel (GBs, minutes to start);
a container shares the host's Linux kernel (MBs, seconds). That is why Docker on Windows needs WSL2.

**How it runs on Windows:** Docker Desktop (the app) → Docker Engine / **daemon** (does the work) inside WSL2.
The `docker` command is the **client** that sends requests to the daemon.

**What I did:** installed Docker Desktop 4.99.0 with the WSL 2 backend, skipped sign-in (free for personal use),
enabled *Settings → Resources → WSL integration → Ubuntu* so `docker` works in Ubuntu too.

**Verified (from Ubuntu):** `docker --version` → 29.9.3 · `docker run hello-world` → "Hello from Docker!"
· `docker images` → 1 image · `docker ps -a` → 2 containers from that 1 image (status `Exited (0)` = success)
· `docker container prune` removed the stopped containers.

**Summary:** an image is the recipe, a container is the running copy, Compose starts several containers together.

### 0.3 Limiting RAM with .wslconfig

**Problem:** by default WSL2 may use up to half the RAM (8 GB). With the model (~3–4 GB, outside WSL) and
Windows (~6 GB), that adds up to more than 16 GB.

**Solution:** a config file `C:\Users\rahul\.wslconfig`:

```ini
[wsl2]
memory=5GB
swap=4GB
```

- `memory` = hard limit for WSL2 + Docker. `swap` = SSD space used as slow overflow instead of crashing.
- Changes only apply after `wsl --shutdown`.

**Verified:** `free -h` in Ubuntu: before **7.6Gi** RAM / 2.0Gi swap → after **4.8Gi** / **4.0Gi**.

**Debugging story:** the first attempt had no effect. `ls -la /mnt/c/Users/rahul/ | grep -i wslconfig`
showed the file size was **0 bytes** — Notepad had created it but nothing was saved.
I wrote it from Linux instead (`cat > file << 'EOF' … EOF`), confirmed 27 bytes with `cat`, restarted WSL, and it worked.

**Summary:** `.wslconfig` limits WSL2/Docker RAM. Check a file's size, not just its name.

### 0.4 Ollama: a local AI model

**Self-hosting:** the model runs on my own machine — no internet, no API key, no per-request cost,
and no data leaves the computer. This matters for companies with GDPR/DSGVO or confidentiality needs.

**What a model is physically:** one big file of learned numbers (parameters). Running it = loading it into RAM
and doing a lot of maths per token.

**What Ollama does:** downloads models (`ollama pull`), runs them on CPU/GPU, and serves an API at
`http://localhost:11434`. My agent will call that address the way an app calls a cloud API.
Inside, Ollama uses **llama.cpp** as its runner.

**Model:** `qwen3.5:4b` (3.3 GB on disk). Chosen because it fits my CPU/RAM and supports **tool calling**.

| Term | Meaning |
|---|---|
| Parameters (4b) | 4 billion learned numbers; more = usually smarter but slower and heavier |
| Quantization (Q4_K_M) | Numbers squeezed from 16 to ~4 bits → ~4× smaller/faster, small quality loss |
| Token | A piece of text, ~¾ of a word |
| Tool calling | The model can request a function call instead of plain text — the basis of an agent |
| Context window (4096) | How many tokens the model can see at once (prompt + history + answer) |
| Cold / warm start | First load from disk into RAM vs. model already in RAM |
| Thinking mode | The model writes its reasoning before answering |

**Key insight:** response time ≈ tokens written ÷ tokens per second. On a CPU, speed per token is fixed,
so the way to go faster is to make the model write less. Thinking mode made a 3-sentence answer take
2.5 minutes because ~90% of the tokens were reasoning. Turning it off cut that to ~10 seconds,
but the short answer was less accurate — a trade-off the evals in M7 will measure.

(Full numbers in [Measurements](#4-measurements).)

### 0.5 Python with uv

**Problem:** "dependency hell" — projects need different package versions and break each other in one shared Python.
I had seen this with several conda environments (~11 GB) during my thesis.

**Solution:** one **virtual environment** per project, managed by **uv**:

| Old way | uv |
|---|---|
| Download Python from python.org | `uv python install 3.12` |
| `python -m venv .venv` + activate | Automatic; `uv run …` uses it |
| `pip install x` | `uv add x` |
| `requirements.txt` | `pyproject.toml` (what I asked for) + `uv.lock` (exact pinned versions) |

- `pyproject.toml` = the project's ID card; I change it through `uv add`.
- `uv.lock` = every package pinned to one version, written by uv, committed to Git → reproducible setup.
- `.python-version` = tells uv which Python this project uses.

**Installed:** uv 0.13.9, Python 3.12.16. The PC also has old Python 3.11.1 and 3.10.8, so I always use `uv run`
instead of plain `python` to get the right interpreter and packages.

**Installer command explained:** `irm` downloads a script, `| iex` runs it, `-ExecutionPolicy ByPass` allows it once.
Only do this with scripts from official sources. After installing, open a **new** terminal so the updated **PATH** is read.

**Decision:** I write the code on Windows (PowerShell + VS Code) because Ollama runs there; Linux is used through Docker.

### 0.6 Git

**What:** version control — snapshots (commits) of the whole project over time, each with a message.
**Git** is the program on my PC; **GitHub** is the website that hosts repos online.

| Word | Meaning |
|---|---|
| Repository | A folder Git tracks; history lives in the hidden `.git` folder |
| Commit | One snapshot + message; identified by a hash like `c43663a` |
| Staging (`git add`) | Choosing which changes go into the next commit |
| Branch | A separate line of work; `main` is the main one |
| Remote / `origin` | The copy on GitHub |
| Push / pull | Upload / download commits |
| `HEAD -> main` | "I am here" |
| `.gitignore` | Files Git must never track (`.venv`, `.env`, caches) |

**Daily workflow:** edit → `git status` → `git add` → `git commit -m "…"` → `git push`

**Rules:** clear commit messages (recruiters read them); **never commit secrets** — they stay in the history even after deletion.

**Setup:** updated Git 2.39.0 (Dec 2022) → **2.56.1** with `winget upgrade --id Git.Git -e`, then:

```powershell
git config --global user.name "Rahul Girijan"
git config --global init.defaultBranch main
git config --global core.autocrlf true   # Windows/Linux line endings
```

### 0.7 GitHub repo and first commit

- Created `rahulpg33/shopfloor-agent` (public) on GitHub with a README, **MIT license** and the **Python .gitignore**.
- Cloned it to `C:\Users\rahul\projects\shopfloor-agent` (not Desktop/Documents, which OneDrive may sync).
- `uv init --python 3.12` created a **src-layout package**: code lives in `src/shopfloor_agent/`, and
  `[project.scripts]` maps the command `shopfloor-agent` to `shopfloor_agent:main`. Run it with `uv run shopfloor-agent`.
  (Project name uses a hyphen, the Python package an underscore.)
- Added `.env.example` (safe example settings; the real `.env` is never committed).
- `git status` did **not** list `.venv` → `.gitignore` works.
- First commit `c43663a` "Set up Python 3.12 project with uv and .env.example", pushed: `20c5078..c43663a main -> main`.

---

## 3b. M1: The factory database (PostgreSQL in Docker Compose)

**Goal of M1:** give the agent a real database to ask questions about: machines, repair tickets and spare parts
of a fictional factory, "Werk Nord". Status: Lessons 1.1–1.4 ✅. **M1 done (2 Dec 2026)**, commit `2a717fb`.

**In simple words:** PostgreSQL is a program that stores data in tables (like Excel sheets with strict rules).
Docker Compose starts it for me from one file, `docker-compose.yml`, so I don't install Postgres on Windows.
One command (`docker compose up -d`) gives everyone the same database.

### 1.1 Docker Compose file

- `docker-compose.yml` describes one service `db`:
  - `image: postgres:18`: Postgres **18** (18.7), not 19. Version 19 was released late (19 Nov 2026)
    and some features were reverted, so the stable 18 is the safer choice.
  - `environment:` user, password and database name come from **`.env`** (`${POSTGRES_USER}` etc.),
    so no secret is written in the compose file.
  - `ports: "127.0.0.1:5432:5432"`: the database is reachable **only from my own PC**, not from the network.
  - `volumes:` `db_data:/var/lib/postgresql` (**named volume**: the data survives restarts) and
    `./db/init:/docker-entrypoint-initdb.d:ro` (**bind mount**: my SQL files, read-only).
  - **Postgres 18 change:** the volume is mounted at `/var/lib/postgresql`, not `/var/lib/postgresql/data` like older versions.
  - `healthcheck:` runs `pg_isready` every 5 s, so `docker compose ps` shows `healthy` when Postgres accepts connections.
  - `restart: unless-stopped`: Docker restarts it if it crashes.
- `.env.example` got the 3 database keys with the placeholder `change_me`. The real password is only in `.env` (gitignored).
- Compose creates its own **network**, so later containers can reach the database by the name `db`.

### 1.2 Checking that it runs

- `docker compose up -d` (start in the background) → `docker compose ps` (status `healthy`)
  → `docker compose logs db` (what Postgres printed).
- `docker compose exec db psql -U shopfloor -d shopfloor` opens the SQL prompt **inside** the container.
  `SELECT version();` showed PostgreSQL 18.7, `\dt` lists tables, `\q` quits.
- `compose up` is **idempotent**: running it again changes nothing if everything already runs.

### 1.3 Tables and factory data

- **Init scripts:** every `.sql` file in `db/init/` runs automatically, in alphabetical order (that's why `01_`, `02_`),
  but **only when the volume is empty** (the very first start). To re-run them: `docker compose down -v` (deletes the data!) → `up -d`.
- `db/init/01_schema.sql`, three tables:
  - `machines` (id like `CNC-01`, name, type, line, status, operating_hours, last_maintenance)
  - `tickets` (id, machine_id, title, priority, status, created_by, created_at)
  - `spare_parts` (id like `P-1042`, name, machine_type, quantity, location)
- **Rules (constraints) I used:**

| Rule | Example | What it prevents |
|---|---|---|
| `PRIMARY KEY` | `machines.id` | Two machines with the same ID |
| `REFERENCES` (foreign key) | `tickets.machine_id → machines.id` | A ticket for a machine that doesn't exist |
| `CHECK` | `priority IN ('low','medium','high')` | Invalid values like `banana` |
| `NOT NULL` | `title` | Empty required fields |
| `DEFAULT` | `status 'open'`, `created_at now()` | Having to fill the obvious value |
| `GENERATED ALWAYS AS IDENTITY` | `tickets.id` | Me choosing ticket numbers by hand |
| `TIMESTAMPTZ` | `created_at` | Time-zone confusion (stored as an exact moment, shown in UTC) |

- `db/init/02_seed.sql`, the factory data: **6 machines** (e.g. CNC-03 in `warning`, WLD-01 `down`, CMP-01 in `maintenance`),
  **4 tickets** (times relative to now, e.g. `now() - interval '3 hours'`) and **7 spare parts**
  (P-1043 spindle drive belt has quantity 0, so the agent can find "out of stock").
- `scripts/reset_db.ps1` does the whole check in one command:
  `powershell -ExecutionPolicy Bypass -File scripts\reset_db.ps1`
  (down -v → up → wait for "init process complete" → show logs, tables, machines → two rule tests). Development only, it deletes the data.
- **Result (25 Nov 2026):** logs showed 3 × `CREATE TABLE`, `INSERT 0 6`, `INSERT 0 4`, `INSERT 0 7`; `\dt` showed the 3 tables.
- **Rule tests (they should fail, and did):**
  - Ticket for `CNC-99` → `violates foreign key constraint "tickets_machine_id_fkey"`
  - Priority `banana` → `violates check constraint "tickets_priority_check"`
- **Identity gap:** the failed row showed id **6**, not 5. Postgres hands out the ID **before** checking the rules and
  never gives it back, so IDs can have gaps. Never assume IDs are consecutive.
- Docker's "What's next: Gordon…" lines after an error are just an advert for Docker's AI assistant; ignore them.

### 1.4 JOIN queries and commit

**Why JOINs matter for the agent:** a ticket only stores `machine_id` (`CNC-03`), but an operator wants to read
"5-axis milling centre, Line 2". A **JOIN** connects two tables on a shared column. My future MCP tools
(`list_open_tickets`, `check_spare_part`) will run exactly this kind of query.

**Done on 2 Dec 2026:**
- `docker compose up -d` → `Container shopfloor-db Running` (0.0 s). It was already running, so Compose did nothing
  (idempotent), and the data from 25 Nov was still there thanks to the named volume.
- `docker compose exec db psql -U shopfloor -d shopfloor` → prompt `shopfloor=#`.
- **JOIN 1: open tickets with machine name and line**

```sql
SELECT t.id, t.title, t.priority, t.status, m.name AS machine, m.line
FROM tickets t
JOIN machines m ON m.id = t.machine_id
WHERE t.status <> 'closed'
ORDER BY t.created_at;
```

  Result: **3 rows** (ticket 2 CNC-03 *in_progress*, ticket 3 CMP-01 *in_progress*, ticket 1 WLD-01 *open*).
  The closed IMM-02 ticket was filtered out, as expected.
  - `tickets t` / `machines m` are **aliases** (short names). `<>` means "not equal". psql runs a multi-line query when it reaches `;`.
  - **Hidden lesson:** the **high** priority robot fault came **last**, because I sorted by time. A maintenance agent should
    show urgent work first. `ORDER BY priority` would not fix it: text sorts alphabetically (high, low, medium).
    **Sorting text ≠ sorting by meaning.** To solve in M2 when building `list_open_tickets`.

- **JOIN 2: which spare parts fit CNC-03, and are they in stock?**

```sql
SELECT m.id AS machine, m.status, p.id AS part, p.name, p.quantity, p.location,
       CASE WHEN p.quantity = 0 THEN 'OUT OF STOCK' ELSE 'in stock' END AS stock
FROM machines m
JOIN spare_parts p ON p.machine_type = m.machine_type
WHERE m.id = 'CNC-03';
```

  Result: **2 rows**: P-1042 Spindle bearing set (2, Store A, shelf 3, *in stock*) and
  P-1043 Spindle drive belt (0, Store A, shelf 3, *OUT OF STOCK*).
  - `AS machine` renames a column in the output. `CASE WHEN … THEN … ELSE … END` is SQL's **if/else**; the
    `stock` column is calculated on the fly, not stored.
  - This JOIN links on `machine_type` (a shared **category**), not on an ID like JOIN 1.
  - **Hidden lesson (weak spot):** `machine_type` is plain text with **no foreign key**. If a part were saved as
    `cnc-mill` instead of `cnc_mill`, Postgres would accept it and this query would silently return **fewer rows**,
    with no error. The agent would then wrongly say "no parts available". A real fix would be a `machine_types` table
    that both tables reference. Noted as a possible improvement; not changed now.
  - psql tip: ↑ (arrow up) recalls the previous query. I pasted JOIN 1's output again by mistake once.

- **Commit and push (2 Dec 2026):**
  - `git status` → `.env` was not listed; `git check-ignore -v .env` confirmed `.gitignore` line 153 ignores it.
  - `git add docker-compose.yml .env.example db scripts docs` → named files one by one instead of `git add .`
    (safety habit: I know exactly what gets saved).
  - `git commit -m "Add PostgreSQL 18 with schema and seed data via Docker Compose"` → **`2a717fb`**,
    6 files changed, 284 insertions(+), 2 deletions(-). (A changed line counts as 1 deletion + 1 insertion.)
  - `git push` → `deed4b3..2a717fb  main -> main`. M1 is on GitHub.
  - Staging area = the "box" of changes that goes into the next commit. A commit exists only locally until `push`.

**M1 done ✅ (2 Dec 2026).**

**Housekeeping (2 Dec 2026):** deleted the unused model `llama3:latest` with `ollama rm llama3:latest` → `deleted 'llama3:latest'`;
`ollama list` now shows only `qwen3.5:4b` (3.3 GB). Freed 4.7 GB on C:. (Re-download anytime with `ollama pull`.)

---

## 3c. Tool choices: why this tool and not another?

One sentence per alternative. ✅ = what I use in shopfloor-agent.

**Databases**
- ✅ **PostgreSQL**: all-round relational database with strict rules; best for business data like machines, tickets and stock.
- **MySQL / MariaDB**: also relational and popular for websites, but weaker for advanced features (JSON, extensions).
- **SQLite**: a database in one file, no server; great for small apps and tests, not for many users at once.
- **MongoDB**: stores flexible JSON documents without a fixed schema; good when data shape changes a lot, weaker at rules and JOINs.
- **ChromaDB**: a vector database for "find similar text" (RAG); it cannot do tickets, JOINs or stock rules.
- **Qdrant / Weaviate / Milvus**: bigger, faster vector databases for millions of embeddings in production RAG.
- **pgvector**: an extension that adds vector search to PostgreSQL, so one database can do both (my choice if I add RAG later).
- **Redis**: super-fast in-memory key-value store; used for caching and queues, not as the main database.

**Running things**
- ✅ **Docker**: packages a program with everything it needs, so it runs the same on every PC.
- **Podman**: Docker alternative without a background daemon; similar commands, less common in job ads.
- ✅ **Docker Compose**: starts several containers from one file on one machine; perfect for local development.
- **Kubernetes**: runs containers across many servers with auto-scaling and self-healing; overkill for one laptop.
- ✅ **WSL2**: real Linux inside Windows, lightweight and needed by Docker Desktop.
- **VirtualBox / VMware VM**: full separate computer with its own OS; heavier and slower to start.

**Local LLMs**
- ✅ **Ollama**: easiest way to download and run local models with one command and an API.
- **LM Studio**: the same idea with a nice desktop app; good for trying models, less for automation.
- **llama.cpp**: the engine underneath Ollama; maximum control, more manual work.
- **vLLM**: high-speed serving for many users, but needs a strong NVIDIA GPU (I don't have one).
- **Cloud APIs (OpenAI, Claude, Azure OpenAI)**: smarter and faster, but cost money and data leaves the company.

**Python tooling**
- ✅ **uv**: very fast all-in-one tool (Python versions, environments, packages, lock file).
- **pip + venv**: the built-in classic; works everywhere, but slower and with no lock file by default.
- **Poetry**: popular before uv, with a lock file, but slower and with fewer features.
- **Conda**: strong for data science and non-Python libraries (CUDA), but heavy.

**Talking to the database from Python**
- ✅ **psycopg 3**: the standard PostgreSQL driver; I write the SQL myself and learn it properly.
- **asyncpg**: faster async driver, but PostgreSQL-only with its own style.
- **SQLAlchemy / SQLModel (ORM)**: write Python classes instead of SQL; great for big apps, hides what happens.

**Rows from the database**
- ✅ **dict rows** (`dict_row`): each row is a dictionary with column names; easy to read and to turn into JSON.
- **tuple rows** (default): faster and smaller, but I must remember column positions.
- **connection pool** (`psycopg_pool`): keeps connections open for many users; needed later with FastAPI.

**Reading settings / secrets**
- ✅ **python-dotenv**: reads `.env` into environment variables; simple.
- **os.environ only**: built in, but cannot read `.env` files by itself.
- **pydantic-settings**: also validates types of settings; good for bigger apps.

**MCP transports**
- ✅ **stdio**: server runs as a child process, talks over stdin/stdout; simplest and safest for local use.
- **Streamable HTTP**: server is a web service on a port; for remote servers or many clients.
- **SSE**: older HTTP transport, replaced by Streamable HTTP.

**Testing MCP servers**
- ✅ **MCP Inspector**: official browser tool; shows tools, inputs and raw protocol messages.
- **Claude Desktop**: a real AI using the tools, but raw messages are less visible.
- **Own Python client**: possible, more code for the same check.

**Validating tool input**
- ✅ **Type hints + Python checks + DB constraints** (three layers): simple and safe for 4 tools.
- **Pydantic models**: inputs defined as classes with validation rules; I will use them in FastAPI (M4).
- **Database constraints only**: safe, but technical errors are hard for an AI to understand and fix.

**Talking to Ollama from Python**
- ✅ **`ollama` client** (Lesson 3.1): thinnest layer, close to the raw API; best for learning.
- ✅ **`langchain-ollama`** (from 3.4): the same model wrapped for LangChain/LangGraph.
- **OpenAI-compatible endpoint**: Ollama also speaks the OpenAI API, so OpenAI code can switch to a local model.

**Agent frameworks**
- ✅ **LangGraph**: agent as a graph (state, nodes, edges); full control, common in job ads.
- **Plain while loop**: fine for one loop, messy once roles, memory and tracing are added.
- **LangChain `create_agent`**: prebuilt agent in one line; hides the graph.
- **PydanticAI**: clean typed agents; a good alternative.
- **CrewAI / AutoGen**: teams of several agents; overkill for one assistant.

**Improving an agent**
- ✅ **Better tools**: fix the cause (missing `list_machines`), not the symptom.
- ✅ **Prompt engineering**: free and fast; the model can still ignore rules.
- **Bigger model**: smarter, but slower on my CPU.
- **Fine-tuning**: retrain on examples; needs data, a GPU and much more time.

**Web APIs**
- ✅ **FastAPI**: async, automatic input validation (Pydantic) and Swagger docs; very common in AI job ads.
- **Flask**: older and simpler; no built-in validation or Swagger.
- **Django REST Framework**: big, with admin and ORM; for large websites.
- **Litestar**: similar to FastAPI, less common.
- ✅ **Uvicorn**: the web server for async apps; **Gunicorn** often manages several Uvicorn workers in production.
- **REST** (standard web addresses) vs **GraphQL** (client picks fields) vs **gRPC** (fast binary, server-to-server).

**Validating data**
- ✅ **Pydantic**: models with rules; FastAPI validates input/output and documents it automatically.
- **dataclasses**: built into Python, no validation.
- **marshmallow**: older validation library.

**Calling an API by hand**
- ✅ **Small Python script (urllib)**: repeatable, output saved to a file.
- **Swagger**: clicking, good for exploring.
- **curl / Invoke-RestMethod**: one-liners, tricky quoting in PowerShell.
- **Postman / Bruno**: desktop apps for API testing.

**Testing**
- ✅ **pytest**: plain `assert`, fixtures, parametrize; the Python standard.
- **unittest**: built in, wordier (`self.assertEqual`), common in older code.
- ✅ **Real database** (integration tests): realistic, needs Docker.
- **Mocks/fakes**: fast and need nothing, but test less of the real system.
- ✅ **pytest `monkeypatch`**: swap a function for one test (used for the fake agent).
- **`unittest.mock.patch`**: built-in mocking, same idea, more verbose.
- **FastAPI `dependency_overrides`**: swap dependencies declared with `Depends()` (planned for logins in M5).
- **Testcontainers**: a fresh database container per test run; clean, more setup.

**Code quality tools**
- ✅ **ruff**: linter + formatter in one, 10–100× faster than the classic tools.
- **Black + isort + Flake8**: the classic trio that ruff replaces.
- **Pylint**: very thorough, slow and noisy.
- **mypy**: checks types (a different job), possible later.

**CI/CD**
- ✅ **GitHub Actions**: built into GitHub, free for public repos, service containers for Postgres.
- **GitLab CI**: same idea inside GitLab; common in German companies.
- **Jenkins**: older, self-hosted, very flexible, needs maintenance.
- **Azure Pipelines**: Microsoft's CI, common with Azure.
- **pre-commit hooks**: checks on my PC before each commit; a complement to CI.

**Storing passwords**
- ✅ **Argon2** (via pwdlib): current recommendation, slow and memory-hard.
- **bcrypt**: older, still fine, very widespread.
- **SHA-256 / MD5**: never for passwords: built to be fast, which helps attackers.
- **Encryption**: reversible with a key; wrong for passwords.

**Logging users in**
- ✅ **JWT (bearer token)**: stateless, carries user + role, expires; standard for APIs.
- **Session cookies**: server remembers sessions; classic for websites, easy logout.
- **API keys**: one long-lived key per program; no expiry or roles built in.
- **OAuth2/OpenID Connect provider (Keycloak, Entra ID, Auth0)**: central company login; what a real factory would use.

**Access control**
- ✅ **Role → allowed tools mapping + server-side check**: simple RBAC for 2 roles.
- **Prompt-only rules**: not security; models can be talked out of them.
- **Policy engine (OPA, Casbin)**: rules outside the code; for many roles and rules.
- **MCP OAuth (Streamable HTTP)**: official MCP auth when the server is a network service.

**Audit logging**
- ✅ **Decorator in the MCP server**: one place, no client can skip it.
- **Logging inside each tool**: duplicated, easy to forget.
- **Client-side logging**: misses other MCP clients.
- **Database triggers**: log data changes, but not reads or denied attempts.
- **External log systems (ELK, Loki, Splunk)**: for many services; overkill here.

**LLM tracing / observability**
- ✅ **Langfuse Cloud (EU)**: free Hobby plan, most common in job ads; data leaves the PC.
- **Langfuse self-hosted**: fully local, but ~20 GB RAM minimum (5 services).
- **Arize Phoenix**: one local container, OpenTelemetry-based; fully local.
- **LangSmith**: LangChain's cloud tool.

**Storing eval cases**
- ✅ **YAML**: readable, comments, common for configs/evals.
- **JSON**: strict and universal; no comments, hard to hand-write.
- **CSV/Excel**: flat tables only.
- **Langfuse Datasets**: cases in the cloud with run comparison UI.

**Running evals**
- ✅ **Own small runner script**: every step visible.
- **Eval frameworks (promptfoo, DeepEval, Ragas, OpenAI Evals)**: ready-made runners and reports.
- **Langfuse Experiments/Datasets**: runs and comparisons in the UI.

**Scoring LLM answers**
- ✅ **Substring rules**: free, instant, explainable; blind to meaning.
- **Regular expressions**: more precise patterns, harder to read.
- **Structured output (JSON fields)**: exact checks, changes how the agent talks.
- **LLM as judge**: understands meaning; slower, can be wrong.
- **Human review**: gold standard; slow and expensive.

**Measuring stability**
- ✅ **3 repeats**: shows variation at ~30 min per measurement.
- **5–10 repeats**: more reliable, 1–2 h on a CPU.
- **pass@k / pass^k**: passes at least once / every time in k tries (standard agent metrics).

**Connecting an AI to tools**
- ✅ **MCP**: a standard plug, so tools are built once and any MCP-compatible AI can use them.
- **FastMCP (standalone library)**: a separate MCP library with extra features; the official SDK is enough for me.
- ✅ **MCPServer** (high-level class in the official SDK): a decorator turns a function into a tool.
- **Low-level `Server`** (same SDK): full protocol control, much more code.
- **Plain function calling**: tools written inside one app; simpler, but only that app can use them.
- **OpenAPI / REST plugins**: the AI calls normal web APIs; flexible, but no common standard for AI tools.

## 3d. M2: My own MCP server

**Goal of M2:** an MCP server with 4 tools on the factory database (`get_machine_status`, `list_open_tickets`,
`check_spare_part`, `create_ticket`), tested by hand in MCP Inspector. No LLM yet; the agent uses the same tools in M3.

**In simple words:** MCP (Model Context Protocol) is a standard plug for AI tools, like USB-C. Each tool has a
**name**, a **description** (the AI reads it to decide when to use the tool) and **inputs**. The AI never touches the
database directly; it can only call the tools I expose. That is the safety boundary.

### 2.1 Installing the packages (2 Dec 2026)

- Checked versions first: `mcp` **2.3.0** (official SDK v2; the server class is `MCPServer`, older tutorials use `FastMCP`),
  `psycopg` **3.3.9**.
- `uv add "mcp[cli]" "psycopg[binary]" python-dotenv` → `Installed 42 packages` in 0.67 s (prepared in 9.2 s).
  - `mcp[cli]`: the extra `[cli]` adds the `mcp dev` command (starts MCP Inspector).
  - `psycopg[binary]`: pre-built driver, nothing to compile on Windows (`psycopg-binary==3.3.9`).
  - `python-dotenv` 1.2.4: reads `.env` into Python so no password is in the code.
- 42 packages for 3 requests = **dependencies** (packages my packages need, e.g. pydantic, starlette, uvicorn, cryptography).
  uv pins all of them in `uv.lock`.
- `~ shopfloor-agent==0.1.0` + "Uninstalled 1 package": uv rebuilt **my own project** in the venv; normal.

### 2.2 Python talks to the database: `db.py` (2 Dec 2026)

- `src/shopfloor_agent/db.py` has one function, `get_connection()`, that opens a psycopg connection with settings from `.env`
  (`load_dotenv()`), and a self-test under `if __name__ == "__main__":`.
  - `os.getenv("POSTGRES_HOST", "127.0.0.1")` = value from `.env` or a default; `os.environ["POSTGRES_PASSWORD"]` has **no default
    on purpose** (fail loudly if missing).
  - Host `127.0.0.1`, not `localhost`: Windows may try IPv6 `::1` first, but Docker's port is bound to IPv4 127.0.0.1 only.
  - `row_factory=dict_row` → rows are dictionaries (`{'id': 'CNC-03', ...}`) instead of tuples; clearer for the agent.
  - `with get_connection() as conn:` closes the connection automatically, even on errors.
- Ran `uv run python -m shopfloor_agent.db` → **6 machines** printed as dictionaries (CMP-01 maintenance … WLD-01 down).
  Python ↔ PostgreSQL works.
- Workflow change: outputs that only appear in the terminal are saved with `2>&1 | Tee-Object last-output.txt`
  (file is gitignored) so they can be reviewed without copy-pasting.

### 2.3 First MCP tool: `get_machine_status` (2 Dec 2026)

- `src/shopfloor_agent/mcp_server.py`: `mcp = MCPServer("shopfloor")` and one function with the decorator `@mcp.tool()`.
  The AI sees the **function name**, the **docstring** (its description: written for the AI, says *when* to use the tool)
  and the **typed inputs** (`machine_id: str` → JSON schema, generated automatically).
- **SQL injection protection:** `WHERE id = %s` with the value passed separately, never an f-string.
  psycopg sends the value apart from the SQL, so input like `CNC-03'; DROP TABLE tickets; --` stays plain text.
  Matters because tool inputs come from an LLM, which can be manipulated (prompt injection).
- Input cleaned with `.strip().upper()` (LLMs make small formatting mistakes).
- Unknown machine → returns `{"error": "No machine with ID ..."}` instead of crashing, so the AI can recover.
- Date converted with `.isoformat()` so it can be sent as JSON.
- Test as plain Python: `g('cnc-03')` → full CNC-03 row (`warning`, 11840 h, `'2026-06-14'`; lowercase input worked);
  `g('XYZ-99')` → the friendly error. ✅

### 2.4 Testing through MCP: MCP Inspector (2 Dec 2026)

- MCP Inspector (official test app, JavaScript) needs **Node.js**: installed Node.js **26 LTS 'Lithium'** with
  `winget install OpenJS.NodeJS.LTS`. `npx` then had to be found: VS Code needed a **full restart** (stale PATH).
- Started with `npx -y @modelcontextprotocol/inspector uv run python -m shopfloor_agent.mcp_server`
  → Inspector **v2.17.0** at `http://127.0.0.1:6274` (the URL token protects it from other local programs).
- **stdio transport:** the Inspector starts my server as a child process and talks through stdin/stdout: no port, no network.
- Connected (toggle on the server card) → name **"shopfloor"** shown (from `MCPServer("shopfloor")`).
  The Messages panel shows the raw protocol (e.g. `CLIENT → SERVER notifications/initialized`).
- Tools tab: **Tools (1): `get_machine_status`** with my docstring as description.
  Executed with `CNC-03` → CNC-03 row (cnc_mill, Line 2, warning, 11840 h) in **34 ms**; History showed a second run
  (`XYZ-99`) with status OK (its result text was not checked on screen; the error comes back as normal data, not a crash). The full path **MCP → my server → PostgreSQL** works. ✅
- New UI vs. older tutorials: v2 shows a server card with a connect toggle, "Execute Tool", run History and "Load test".

### 2.5 Tools 2 and 3: `list_open_tickets` and `check_spare_part` (2 Dec 2026)

- `list_open_tickets(machine_id: str | None = None)`: open tickets joined with machine name and line.
  - **Urgent first:** `ORDER BY CASE t.priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, t.created_at`
    (fixes the JOIN 1 problem: text sorts alphabetically, so I map words to numbers).
  - **Optional filter:** `(%(machine_id)s::text IS NULL OR t.machine_id = %(machine_id)s)` with a **named placeholder**
    and a dict of values; `::text` tells Postgres the type of an empty (NULL) value.
- `check_spare_part(machine_id)`: first checks the machine exists, then lists parts with the same `machine_type`;
  `quantity > 0 AS in_stock` gives true/false (easier for an AI than text). Two queries, one connection.
- Plain-Python test: order was **high WLD-01 → medium CNC-03 → low CMP-01** ✅; filter `'wld-01'` → only ticket 1 ✅;
  `check_spare_part('CNC-03')` → P-1042 `in_stock: True`, P-1043 `in_stock: False` ✅.
- **Hidden lesson:** ticket 1 shows `created_at 2026-11-25T13:34…`. The seed said "3 hours ago", but `now()` was evaluated
  **once**, when the database was created on 25 Nov. Relative seed times freeze; `reset_db.ps1` makes them fresh again.

### 2.6 Tool 4: `create_ticket`, the first tool that writes (2 Dec 2026)

- Writing is riskier than reading (it changes factory data), so **defense in depth**, three layers:
  1. **Schema:** `priority: Literal["low", "medium", "high"]` → MCP shows the AI the allowed values.
  2. **Python checks:** clean (`strip`, `upper`/`lower`), validate priority and title length (5–200), check the machine exists,
     return clear errors. Needed because the schema is only enforced for calls that go through MCP.
  3. **Database constraints** from M1 as the last safety net.
- **The AI never chooses who it is:** `created_by` is fixed to `CREATED_BY = "mcp_agent"`; in M5 it will come from the
  logged-in user (JWT). Otherwise the model could impersonate `technician_marco`.
- `INSERT … RETURNING …` returns the new row including the ID Postgres chose (no second query).
- **Transaction:** `with get_connection()` commits when the block succeeds and rolls back on an error (all or nothing).
- The docstring doubles as a **safety instruction**: "use this only when the user clearly asks".
- Test (plain Python):
  - `c('cnv-04', 'Belt slipping at station 3', 'Medium')` → created **id 7**, priority `medium`, status `open`,
    created_by `mcp_agent` ✅
  - `'urgent'` → priority error ✅; title `'bad'` → length error ✅; `XYZ-99` → unknown machine error ✅
  - `len(list_open_tickets())` → **4 open tickets** ✅
- **Why id 7 and not 5?** After `reset_db.ps1` the 4 seed tickets had ids 1–4; the two intentionally failing test inserts
  used up 5 and 6 (identity values are never given back). Predicted before the run, confirmed.
- Note: the test ticket now exists in my dev database; running the test again adds another one. `reset_db.ps1` resets it.

- **Final Inspector check (2 Dec 2026):** `Tools (4)`: `check_spare_part`, `create_ticket`, `get_machine_status`,
  `list_open_tickets`. `list_open_tickets` with no machine → result in **56 ms**, first ticket id 1 (the high-priority WLD-01
  fault), then id 2. `initialize` (server start through uv) took 1,375 ms. (The `create_ticket` priority field was not
  checked on screen.)

**M2 done ✅ (2 Dec 2026):** my own MCP server with 4 tools (3 read, 1 write), tested in plain Python and through MCP Inspector.

## 3e. M3: The agent (LangGraph + qwen using my MCP tools)

**Goal of M3:** ask a question in the terminal → qwen decides which MCP tools to call → my server answers → qwen replies.

**Versions checked (2 Dec 2026):** `langgraph` 1.2.25, `langchain-ollama` 1.2.0, `langchain-core` 1.8.5,
`langchain-mcp-adapters` 0.3.2.

**First real-world finding: a version conflict.** `langchain-mcp-adapters` 0.3.2 (latest) requires `mcp<2.0.0`, but my
server uses `mcp` 2.3.0 (`MCPServer`). Options: (A) write my own small adapter with the official mcp 2.x client,
(B) downgrade to mcp 1.x and rename `MCPServer` → `FastMCP`, (C) wait for the library to support v2.
Chosen: **(A)**: no downgrade, and I learn what the adapter does inside (list tools → give schemas to the model →
call the tool the model picks). Lesson: always check a library's dependency ranges before adding it.

### 3.1 Tool calling by hand (2 Dec 2026)

- `uv add langgraph langchain-ollama` → `langgraph` 1.2.25, `langchain-ollama` 1.2.0, `langchain-core` 1.8.5,
  and the `ollama` Python client 0.6.4 (installed as a dependency).
- **Key idea:** the model never runs a tool. It only returns a **tool call** (name + arguments); my code decides to run it
  and sends the result back. An agent = this loop.
- `scripts/try_tool_call.py`: one tool described in JSON Schema, sent with `ollama.chat(..., tools=[tool], think=False)`.
- **Result (qwen3.5:4b, CPU, one run each):**

| Question | Time | tool_calls | content |
|---|---|---|---|
| "Is the machine CNC-03 running?" | 26.5 s (incl. model load) | `get_machine_status`, `{'machine_id': 'CNC-03'}` | `''` |
| "What is 2 + 2?" | 12.3 s | `None` | `'2 + 2 = 4.'` |

  The model chose correctly in both cases: tool when needed, no tool when not. ✅
- **Open question:** 12.3 s for a 6-word answer is slow. My guess: on CPU much of the time goes into **reading the prompt**
  (the tool schema adds tokens), not writing the answer. Not measured yet; to check in 3.5 with Ollama's
  `prompt_eval_duration` vs `eval_duration`.

### 3.2 Python as an MCP client (2 Dec 2026)

- `scripts/try_mcp_client.py`: `async with Client(StdioServerParameters(command=sys.executable, args=["-m", "shopfloor_agent.mcp_server"]))`
  starts my server and does the MCP handshake; then `list_tools()` and `call_tool()`.
  - `async`/`await`: wait for another program without freezing; `asyncio.run(main())` starts it. The MCP client is async-only.
  - `Client` is the high-level class new in MCP v2; `ClientSession` + `stdio_client` is the low-level way (older tutorials).
  - `sys.executable` = the project's Python from `.venv` (skips the `uv run` start-up).
- Result: **4 tools** listed with descriptions and JSON Schemas **generated from my type hints**:
  - `list_open_tickets`: `machine_id` is `anyOf [string, null]` with default `None` and **not required** (from `str | None = None`).
  - `create_ticket`: `priority` has `enum: ['low', 'medium', 'high']` (from `Literal`). ✅
  - `call_tool("get_machine_status", {"machine_id": "CNC-03"})` → `is_error: False`, CNC-03 data as JSON text. ✅
- **Two findings:**
  1. The `Args:` explanations from my docstrings are **not** in the input schemas; properties only have a `title`
     ("Machine Id"). The model sees them only inside the long description text. Possible fix: `Annotated[str, Field(description=...)]`.
  2. `structured: None`: with a plain `dict` return type the SDK sent only text (JSON), no structured content.
     Fine for the model, which reads text anyway.

### 3.3 My own adapter + one agent loop by hand (2 Dec 2026)

- `src/shopfloor_agent/mcp_client.py` (the bridge, because `langchain-mcp-adapters` needs mcp<2.0):
  - `mcp_tool_to_llm_tool()` / `load_tools()`: MCP tool → `{"type": "function", "function": {name, description, parameters}}`.
  - `run_tool()`: runs the model's tool call on the MCP server and returns **text**; every failure becomes
    `"Tool error: …"` (`except Exception` on purpose: an error message lets the model recover, a crash ends the conversation).
- `scripts/try_agent_by_hand.py`: question → model (with all 4 tools) → run tool via MCP → append `{"role": "tool", ...}`
  → model again → final answer. `messages` is the agent's only memory; the model re-reads it every call.
- **Run 1, question "Do we have spare parts in stock to repair CNC-03?"** (qwen3.5:4b, CPU, think off):

| Step | Time | What happened |
|---|---|---|
| 1. Model picks tool | 37.9 s | `check_spare_part`, `{'machine_id': 'CNC-03'}`: correct tool out of 4 ✅ |
| 2. MCP tool | (not timed) | Both parts returned: P-1042 quantity **2** in stock, P-1043 quantity 0 |
| 3. Final answer | 14.2 s | Stock status correct, but said "**One** Spindle bearing set": **wrong, the data says 2** ❌ |

- **Finding: the model misreported a number that was right there in the tool result** (a small hallucination).
  This is why M7 needs evals that check answers against the data, not just "did it call the right tool".
  Ideas to test later: a system prompt ("copy numbers exactly from tool results"), a bigger model, or thinking on.
- Step 1 (37.9 s) was slower than in 3.1 (26.5 s with one tool): likely the 4 tool schemas make a longer prompt
  (plus model load). Still to be measured in 3.5.

### 3.4 LangGraph: the real agent loop (3 Dec 2026)

- `src/shopfloor_agent/agent.py`: `StateGraph(MessagesState)` with two **nodes** (`model`, `tools`), edges
  `START → model`, a **conditional edge** `model → tools` if the last message has tool calls, else `END`, and `tools → model`.
  - **State** = shared memory (the `messages` list; nodes return new messages, LangGraph appends them).
  - `ChatOllama(model, reasoning=False, temperature=0).bind_tools(tools)`: thinking off; temperature 0 = most likely
    answer every time (repeatable, good for evals); tool schemas come from my adapter.
  - `ToolMessage(content, tool_call_id, name)` links each result to the request it answers.
  - `recursion_limit: 10` = safety stop against endless tool loops.
  - `astream(..., stream_mode="updates")` prints every step live with a timestamp.
- **Run 1, "Is CNC-03 OK, and do we have the parts to repair it?"** (`uv run python -m shopfloor_agent.agent`):

| Time | Step |
|---|---|
| 42.2 s | model asks for **two tools at once**: `get_machine_status` + `check_spare_part` (CNC-03) ✅ |
| 42.4 s | both tools returned (192 and 435 characters): **~0.2 s for both** |
| 69.2 s | final answer: warning, 11,840 h, last maintenance 14 June 2026, bearing set **quantity 2** in stock, drive belt not ✅ |

- All facts in the answer match the database; this time the quantity was right (in 3.3 it said "one").
  One run only, so no conclusion yet about whether that is stable.
- **Parallel tool calls:** the model asked for both tools in one step, so only 2 model calls were needed.
- **Where the time goes:** tools ~0.2 s, model ~69 s (42 s first call, 27 s final answer). The model is the bottleneck.
- **Observation:** it did not check `list_open_tickets`, so it missed the existing ticket "Spindle vibration above warning limit"
  and asked the user what causes the warning. Candidate for the system prompt in 3.6 and an eval case in M7.

### 3.5 Five questions + where the time goes (3 Dec 2026)

- `scripts/run_questions.py`: reuses `build_graph` from `agent.py`, runs 5 questions with `ainvoke`, and sums Ollama's
  `response_metadata` per question: `prompt_eval_duration` (reading), `eval_duration` (writing), `load_duration` (nanoseconds).
- **Results (qwen3.5:4b, CPU, think off, temperature 0, one run each), checked against the database:**

| # | Question | Tools used | Verdict |
|---|---|---|---|
| 1 | What should the maintenance team work on first? | `list_open_tickets` | ✅ WLD-01 high first; all 4 open tickets with correct facts (put CNV-04 *open* before CNC-03 *in progress*, a sensible choice) |
| 2 | Do we have an air filter for the compressor CMP-01? | `check_spare_part` | ✅ 3 × air filter element, Store C shelf 1 |
| 3 | What is the status of machine CNC-99? | `get_machine_status` | ✅ said the machine does not exist, invented nothing |
| 4 | Which machines are not running right now? | `get_machine_status` × 5 | ❌ **incomplete**: named CNC-03 and WLD-01 but **missed CMP-01 (maintenance)**; guessed machine IDs and did not say it could not see all machines; also called *warning* "not running" |
| 5 | Open a high priority ticket for WLD-01: welding wire feeder jams. | `create_ticket` | ✅ reported ticket **8** created (dev DB now has ticket 8) |

  **4 of 5 correct.** Q4 is a **design gap, not only a model mistake**: there is no tool that lists all machines, so the model
  had to guess IDs and answered confidently anyway.

- **Timing (seconds, all questions needed 2 model calls):**

| # | Total | Reading prompt | Writing answer | Loading model |
|---|---|---|---|---|
| 1 | 83.4 | 35.5 (2,112 tokens) | 35.9 (268 tokens) | 10.5 |
| 2 | 27.1 | 19.0 (1,716 tokens) | 7.9 (65 tokens) | 0.0 |
| 3 | 24.2 | 14.6 (1,633 tokens) | 9.5 (73 tokens) | 0.0 |
| 4 | 54.0 | 24.2 (2,091 tokens) | 29.6 (259 tokens) | 0.0 |
| 5 | 25.9 | 16.5 (1,751 tokens) | 9.2 (88 tokens) | 0.0 |

- **Answer to the open question from 3.1:** reading speed is about 90 tokens/s, writing about 8 tokens/s.
  Even a short question costs ~1,600+ input tokens (question + 4 tool schemas, read in **both** model calls), so for
  **short answers reading dominates** (Q2: 19.0 s reading vs 7.9 s writing); for **long answers writing is as big** (Q1, Q4).
  Ways to speed up later: shorter tool descriptions, fewer tools per call, shorter answers, or a GPU.
- Loading (10.5 s) only happened on the first question; after that the model stayed in RAM.

### 3.6 Improving the agent: new tool + system prompt, measured before/after (3 Dec 2026)

- **Design fix:** new tool `list_machines(status=None)` (5 tools now). Its description explains each status:
  running = normal; warning = running with a problem; down = stopped by a fault; maintenance = planned stop.
- **Behaviour fix:** a **system prompt** (`SYSTEM_PROMPT` in `agent.py`) with 7 rules, each taken from a measured problem:
  facts only from tools, copy numbers exactly, `list_machines` for factory-wide questions, `list_open_tickets` when a machine is
  warning/down, say when tools cannot answer, `create_ticket` only when asked, max 5 sentences/bullets.
  It is put in front of the messages on every model call (`[SystemMessage(SYSTEM_PROMPT)] + state["messages"]`) but not stored in the state.
- **Re-run of the same 5 questions** (one run each; the data had one extra open ticket, #8 from the first run, and Q5 created #9):

| # | Before (3.5) | After (3.6) |
|---|---|---|
| 1 | ✅ WLD-01 first | ✅ both high WLD-01 tickets (#1, #8) first, then #7 medium; ⚠️ grouped #2 (medium) and #3 (low) under "In Progress" without their priority |
| 2 | ✅ | ✅ 3 × P-4001, Store C shelf 1 |
| 3 | ✅ no invention | ✅ no invention |
| 4 | ❌ missed CMP-01, guessed IDs (5 × `get_machine_status`) | ✅ **WLD-01 down + CMP-01 maintenance**, via 2 × `list_machines`; CNC-03 (warning) correctly not counted |
| 5 | ✅ ticket 8 | ✅ ticket 9, priority high |
| **Score** | **4/5** | **5/5** (Q1 with a presentation weakness) |

| Timing | Before | After |
|---|---|---|
| Total for 5 questions | 214.6 s | **168.5 s** |
| Input tokens per question | 1,633–2,112 | 2,241–2,826 (+~600: system prompt + 5th tool) |
| Output tokens | Q1 268, Q4 259 | Q1 161, Q4 110 (rule 7 "keep answers short") |
| Q4 alone | 54.0 s | 29.6 s |

- **Lesson:** fixing the **tools** solved the real failure (Q4); the prompt made answers shorter, so writing time went down
  even though the input got longer. Total **−22 %** (214.6 → 168.5 s) in this single run.
- **Not explained yet:** reading time per question did not rise although input tokens did (e.g. Q2: 1,716 → 2,324 tokens but
  19.0 → 15.3 s). Possibly Ollama reuses the unchanged start of the prompt between calls (prompt caching), or normal run-to-run
  variation. One run each is not enough to tell; repeated runs come in M7.
- Q5 wrote the title in lower case ("welding wire feeder jams"); harmless, noted.

**M3 done ✅ (3 Dec 2026).** A LangGraph agent with qwen3.5:4b using my MCP server (5 tools), my own MCP v2 adapter,
a system prompt, and a measured before/after improvement.

## 3f. M4: Web API, tests and CI

**Goal of M4:** the agent becomes a **web API** (FastAPI, with a clickable Swagger page), gets **automatic tests** (pytest)
and **CI** (GitHub Actions runs lint + tests on every push).

**Versions checked (3 Dec 2026):** `fastapi` 0.165.1, `uvicorn` 0.55.0, `pytest` 9.2.0, `ruff` 0.17.6.

**Plan:** 4.1 FastAPI basics (`/health`, Swagger) · 4.2 `/machines` and `/ask` with Pydantic models · 4.3 pytest for the tools
(real database) · 4.4 API tests with a fake agent (no Ollama needed) · 4.5 ruff (lint + format) · 4.6 GitHub Actions CI with a
Postgres service container, README start. CI runs only fast tests; the real LLM is not available on GitHub's servers.

### 4.1 FastAPI basics (3 Dec 2026)

- `uv add fastapi uvicorn` → `fastapi` 0.165.1 (uvicorn was already there as an mcp dependency; now an official one).
- `src/shopfloor_agent/api.py`: `app = FastAPI(title=..., version=..., description=...)` and `@app.get("/health")` → `{"status": "ok"}`.
  A health check is standard: Docker and cloud platforms call it to ask "are you alive?".
- Started with `uv run uvicorn shopfloor_agent.api:app --reload --port 8000` (`module:object`; `--reload` restarts on save;
  listens on 127.0.0.1 only by default).
- `/health` and the auto-generated **Swagger page** `/docs` ("Shopfloor Agent API - Swagger UI") opened in the browser ✅.
- Opening `http://127.0.0.1:8000` gave `{"detail":"Not Found"}` = **404**: the server works, but `/` has no endpoint.
- HTTP status codes: 200 OK · 404 not found · 422 invalid input · 500 server error.
- Swagger showed the example `{"additionalProp1": {}}` for `/health` because the return type is just `dict`:
  FastAPI only knows the shape of the data when I describe it with Pydantic models (Lesson 4.2).

### 4.2 `/machines` and `/ask` with Pydantic models (3 Dec 2026)

- `agent.py`: new `run_agent(question)` → `{"answer", "tools_used", "seconds"}` (one function used by the API).
- `api.py`: Pydantic models `Health`, `Machine`, `AskRequest` (`question: str = Field(min_length=3, max_length=500)`),
  `AskResponse`; endpoints `GET /health`, `GET /machines?status=…` (**no AI**, calls `list_machines` directly) and
  `POST /ask` (agent; `GraphRecursionError` → HTTP 504). `response_model=` gives Swagger the real data shape
  (the `additionalProp1` example disappeared) and filters what goes out.
- Checked with `scripts/call_api.py` (stdlib `urllib`; prints status code + JSON; better than screenshots for long answers):

| Call | Result |
|---|---|
| `GET /machines?status=down` | **200**, only WLD-01 ✅ |
| `POST /ask {"question": "hi"}` | **422** `string_too_short`, "at least 3 characters": rejected before my code ran ✅ |
| `POST /ask` "Which machines are not running right now?" | **200**, WLD-01 (down) + CMP-01 (maintenance) ✅, `list_machines` × 2, **62.9 s** |

- **Open question:** the same question took 29.6 s in 3.6 but 62.9 s through the API (and an earlier API run I could only
  partly see took 82.1 s and also used `list_open_tickets`). Possible reasons: the model had been unloaded (idle > 5 min → reload),
  the uvicorn server sharing the CPU, or a different tool path. Not measured; Langfuse (M6) will show the time per step.
- Design note: each `/ask` request starts a new MCP server process. Fine for one user; later improvement: keep one MCP
  connection open for the whole app (FastAPI lifespan).

### 4.3 pytest: first automatic tests (3 Dec 2026)

- `uv add --dev pytest` → pytest 9.2.0 in the **dev dependency group** (needed for development, not for running the app).
  `[tool.pytest.ini_options] testpaths = ["tests"]` in `pyproject.toml`.
- `tests/test_tools.py`: **11 integration tests** against the real dev database (Docker must run):
  status of CNC-03, input cleaning, unknown machine, 6 machines, filter `down` → WLD-01, open tickets sorted urgent-first and
  never closed, spare-part stock flags, `create_ticket` success, and 3 invalid inputs via `@pytest.mark.parametrize`.
  - **Only stable facts are tested:** the number of tickets changes (agent runs created #8, #9), so the test checks the *order*,
    not a count. Tests that break when data grows are **flaky**.
  - **Fixture `cleanup_tickets`:** code after `yield` runs after the test, even if it fails → test tickets are deleted.
- `uv run pytest -v` → **11 passed in 2.31 s** ✅ (plugins loaded automatically: anyio, langsmith; both came with other packages).

### 4.4 API tests with a fake agent (3 Dec 2026)

- `tests/test_api.py` with FastAPI's `TestClient` (sends requests to the app **without starting a server**):
  `/health` 200, `/machines?status=down` → WLD-01, unknown status → 422, too-short question → 422,
  `/ask` with a **fake agent** → exact JSON, fake agent raising `GraphRecursionError` → **504**.
- **Why a fake:** the real agent needs Ollama (not on GitHub) and 30–80 s per question. API tests check what the **API** does
  (validation, response shape, error codes); what the **AI** says is tested by evals (M7).
- `monkeypatch.setattr(api, "run_agent", fake)`: swaps the function **inside `api.py`** for one test only, then restores it.
  A fake can also raise errors on demand, which is how error handling gets tested.
- `uv run pytest -v` → **17 passed in 3.62 s** ✅, no Ollama involved.

### 4.5 ruff: linting and formatting (3 Dec 2026)

- `uv add --dev ruff` (0.17.6); `[tool.ruff] line-length = 120`, `[tool.ruff.lint] select = ["E", "F", "I", "B", "UP"]`
  (basic errors, import order, bugbear bug patterns, modern syntax). 120 instead of 88 because of SQL lines and the prompt.
- **First `ruff check .`: 6 findings in 3 files:**

| Rule | Where | What it meant | Fix |
|---|---|---|---|
| E402 ×2, F811 | `mcp_server.py` lines 14–18 | **Copy-paste leftover** from Lesson 2.6: imports and `mcp = MCPServer(...)` were there twice. Worked (no tool was registered on the first server), so **no test could catch it**; only a code reader can | Deleted the duplicate block |
| B904 | `api.py` | `raise HTTPException` inside `except` without `from`: the cause gets lost in logs | `except GraphRecursionError as exc: raise ... from exc` |
| B023 | `scripts/run_questions.py` | Function defined in a loop uses the loop variable: would see the *last* value if called later | Freeze it as a default argument: `calls: list = model_calls` |
| E501 | `scripts/run_questions.py` | Line 121 > 120 characters | Named the numbers first (`reading`, `writing`, …), shorter print |

- Second run still showed the 3 `mcp_server.py` findings (duplicate not yet removed); after deleting it: **All checks passed!**
- **Lesson:** tests check *behaviour*; a linter checks the *code itself*. Both are needed.

### 4.6 GitHub Actions CI (3 Dec 2026)

- `.github/workflows/ci.yml`: runs on every push to `main` and on pull requests, on `ubuntu-latest`:
  **service container** `postgres:18` (healthcheck) → `actions/checkout@v6` → `astral-sh/setup-uv@v7` → `uv sync --locked`
  (fails if `uv.lock` is out of date) → `ruff check` → `ruff format --check` → load `01_schema.sql` and `02_seed.sql` with
  `psql -v ON_ERROR_STOP=1` → `pytest -v`.
- Settings come from `env:` in the workflow (no `.env` on GitHub). The password is a throw-away value for a temporary database
  inside GitHub's machine; real secrets would go into GitHub Secrets.
- No Ollama in CI: the API tests use the fake agent, real-LLM evals run locally (M7).
- First attempt did not run: the file was at `workflows/.github/ci.yml` (see Problems table).
- **First real run (commit `6cd5ec5`): ✅ success on the first try**, all 13 steps green, about **33 s**
  (started 16:59:21 UTC, finished 16:59:54 UTC).
- README rewritten as an honest "work in progress" page with a **CI badge**, what works today, architecture and how to run.

## 3g. M5: Login, roles and audit log

**Goal of M5:** operators may only ask and read; technicians may also create tickets; every tool call is written to an
audit log; `created_by` becomes the real logged-in user.

- **Authentication** = who are you? (login → token). **Authorization** = what may you do? (role).
- Design: `POST /token` checks the password hash in Postgres and returns a signed **JWT** (30 min). `/ask` reads the role from the
  JWT; operators' agents only get the 4 read tools; the MCP server **checks the role again** and writes `audit_log`
  (defense in depth: the model never sees the tool, and even if it called it, the server refuses).
- Versions checked (7 Dec 2026): `pyjwt` 2.15.1 (already installed via mcp), `pwdlib` 0.4.2 with argon2.
- Plan: 5.1 password hashing + `users`/`audit_log` tables · 5.2 JWT login · 5.3 protect endpoints (401/403) ·
  5.4 role-based tools + server enforcement · 5.5 audit log · 5.6 tests, CI, commit.

### 5.1 Password hashing, `users` and `audit_log` tables (7 Dec 2026)

- **Never store passwords**, only a **hash**: one-way, salted (same password → different hashes), and argon2 is deliberately
  slow and memory-hungry so guessing is expensive. Login = hash what was typed and compare.
- `uv add "pwdlib[argon2]"` → pwdlib 0.4.2. `src/shopfloor_agent/security.py`: `hash_password()`, `verify_password()`
  using `PasswordHash.recommended()` (argon2id).
- `db/init/03_users_audit.sql`: `users` (username PK, `password_hash`, `role` CHECK operator/technician, `full_name`) and
  `audit_log` (BIGINT identity, username, role, tool, `arguments JSONB`, `outcome` CHECK ok/error/denied, `created_at`).
- **No passwords or hashes in the public repo:** `scripts/create_user.py` asks for the password with `getpass` (not shown),
  stores only the hash, and uses `INSERT … ON CONFLICT DO UPDATE` (upsert: safe to run twice).
- `reset_db.ps1` → 5 tables (test tickets 7–9 from earlier lessons are gone; clean demo data again).
- Created **anna** (operator, Anna Weber) and **marco** (technician, Marco Huber). Stored values start with
  `$argon2id$v=19$m=65536,t=3,p=4$…`: algorithm, version, **64 MB memory, 3 iterations, 4 threads**, then salt and hash.
  The two hashes differ completely ✅.
- ruff found 2 files **without a final newline** (`create_user.py`, `security.py`); CI's format check would have failed.
  Fix: `uv run ruff format .` before committing (or VS Code setting "Files: Insert Final Newline").
- CI workflow now also loads `03_users_audit.sql`.

### 5.2 JWT login (7 Dec 2026)

- **JWT** = `header.payload.signature`. The payload (`sub`, `role`, `iat`, `exp`) is only base64-encoded: **anyone can read it,
  nobody can change it** without the secret key (the signature would no longer match). Stateless: the server stores no sessions.
- Secret: `secrets.token_hex(32)` → 64 hex characters in `.env` as `JWT_SECRET` (never in the repo; `.env.example` has a placeholder).
- `uv add python-multipart pyjwt` (already present via mcp; now official because my code uses them).
- `security.py`: `authenticate()` (same `None` for wrong user and wrong password; **dummy hash check** for unknown users so
  timing doesn't reveal which usernames exist), `create_access_token()` (HS256, 30 min), `decode_access_token()` with a fixed
  algorithm list; `_secret()` refuses a missing or short key.
- `api.py`: `POST /token` with `OAuth2PasswordRequestForm` (form data, OAuth2 password flow) → `{"access_token", "token_type": "bearer"}`;
  wrong login → **401** with `WWW-Authenticate: Bearer`.
- `scripts/try_login.py`: logs in (password via getpass) and decodes the payload to show what's inside.
- Not verified from my side: the login output appears only in the terminal (no file, because of the password prompt);
  the tests in 5.6 check login automatically.

### 5.3 Protecting the endpoints (8 Dec 2026)

- **Guard as a FastAPI dependency:** `OAuth2PasswordBearer(tokenUrl="token")` reads `Authorization: Bearer <token>`;
  `get_current_user()` decodes it and returns `User(username, role)`, or **401** (`from None`: don't leak why a token failed).
  Shortcut `CurrentUser = Annotated[User, Depends(get_current_user)]`; adding `user: CurrentUser` to an endpoint protects it.
- Protected: `/machines`, `/ask`, new `/me`. Open: `/health`, `/token`.
- **401** = who are you? (missing/invalid/expired token) · **403** = known, but not allowed (comes in 5.4).
- Tests: `app.dependency_overrides[get_current_user]` replaces the guard with a fake technician in an `autouse` fixture;
  `test_no_token_gives_401` clears the override to test the real guard. `uv run pytest` → **19 passed in 3.52 s** ✅.
- Claude did the file edits on request (api.py reorganised: duplicate `OAuth2PasswordRequestForm` import and a mid-file
  `import jwt` removed, docstring restored).

### 5.4 Role-based tools: two locks (8 Dec 2026)

- **Lock 1 (client):** `ROLE_TOOLS` in `mcp_client.py`: operators get the 4 read tools, technicians also `create_ticket`;
  `load_tools(client, role)` filters the list, so an operator's model never sees `create_ticket`. Unknown role → no tools
  (**fail closed**).
- **Lock 2 (server, the real security):** `current_user()` in `mcp_server.py` reads `SHOPFLOOR_USER` / `SHOPFLOOR_ROLE`;
  `create_ticket` refuses non-technicians first ("Permission denied: only technicians may create tickets.").
  **Never trust the client, enforce on the server.**
- **Identity path:** JWT → `get_current_user` → `run_agent(question, username, role)` → `server_for()` puts the identity into
  the **environment of the MCP server process** (`{**os.environ, ...}` so DB settings stay) → `current_user()`.
  The model never touches it; `created_by` is now the real username (no more `"mcp_agent"`).
- **Least privilege:** no identity set → `anonymous` / `operator`; local scripts (`SERVER`) run as operator.
- Alternatives considered: command-line args (visible in the process list), a tool argument (AI could fake it),
  MCP OAuth over Streamable HTTP (right for a networked server), prompt-only rules (not security), policy engines (OPA/Casbin).
- Tests: `as_technician` fixture (`monkeypatch.setenv`), `created_by == "test_tech"`, new `test_create_ticket_denied_for_operator`;
  API fakes assert they received the logged-in user. **20 passed in 2.90 s** ✅. (Claude made the file edits on request.)
- **End-to-end test (8 Dec 2026)** with `scripts/ask_as.py` (log in → `POST /ask` with `Authorization: Bearer <token>`;
  appends results to `last-output.txt`), same question "Open a high priority ticket for CNC-01: coolant pump is very noisy.":

| User | HTTP | Tools used | Result | Time |
|---|---|---|---|---|
| anna (operator) | 200 | `list_open_tickets` | No ticket ✅ (her agent never had `create_ticket`, lock 1) | 42.8 s |
| marco (technician) | 200 | `create_ticket` | Ticket **#9** created, answer says "by marco" ✅ | 50.3 s |

- **Finding:** anna's answer gave the **wrong reason** ("the system does not support creating tickets"). The model can't know a tool was
  hidden for her role, so it guesses the feature is missing. Better: tell the agent the user's role in the system prompt
  ("operators cannot create tickets; ask a technician"). Noted for later.
- Forgot marco's password: it **cannot be recovered** (only an argon2 hash is stored); reset it by re-running
  `create_user.py` (upsert). That's how real systems work: reset, never "send the old password".

### 5.5 Audit log (8 Dec 2026)

- **Where:** in the MCP server, so no client (API, Inspector, Claude Desktop) can skip it.
- `write_audit(tool, arguments, outcome)` inserts into `audit_log` with the user from `current_user()`; arguments stored with
  psycopg's `Jsonb(...)` in the JSONB column.
- **Decorator `@audited`** (under each `@mcp.tool()`; decorators apply bottom-up): `inspect.signature(func).bind(...)` → named
  inputs; runs the tool; outcome `denied` (error starts with "Permission denied"), `error` (other error dict or exception, which is
  re-raised), else `ok`. **`functools.wraps`** keeps name, docstring and signature, which MCP needs for the tool schema (checked
  separately: the wrapped tool still shows the right schema incl. the priority enum).
- Trade-off: ticket and audit row are two separate transactions (a crash in between = ticket without log row);
  a bank would use one transaction or an outbox pattern.
- API: `require_technician` (second guard, stacked on `CurrentUser`) → **403** for operators; `GET /audit?limit=` with
  `Query(ge=1, le=200)` (limit 0 → 422) and an `AuditEntry` response model.
- Tests: audit row for an `ok` call and a `denied` call; `/audit` 403 for operator, 200 for technician, 422 for limit 0.
  **25 passed in 3.54 s** ✅.
- **Real audit log** (newest 8 rows) showed all three outcomes:
  `denied` for operators calling `create_ticket`; `error` for the 3 invalid inputs; `ok` for reads and the valid ticket.
  - Inputs are stored **raw** (`"  Test: belt noise  "`, `"Low"`, `"cnv-04"`): what was really sent, useful for investigations.
  - Calls without an identity show as **`anonymous / operator`** (least-privilege default visible in the log).
  - JSONB reorders keys (`title, priority, machine_id`): JSONB stores its own normalized order, not the input order.
  - The tests write into the dev database's audit log; a real project would use a separate test database.

### 5.6 Login tests, CI secret, role-aware prompt (8 Dec 2026)

- `tests/test_auth.py` (real user + real JWTs, no fake guard): `test_user` fixture creates/deletes `pytest_op`;
  login works end-to-end (`/token` → `/me`); wrong password and unknown user give the **same 401 and the same message**;
  an **expired** token (built with `exp` in the past) → 401; a **tampered** token (payload rewritten to `"role": "technician"`,
  old signature kept) → 401: the signature check in action.
- CI: `JWT_SECRET` (throw-away, ≥ 32 characters) added to the workflow `env:` (real secrets would go into GitHub Secrets).
- `agent.py`: `build_graph(client, tools, username, role)` appends a `user_note` to the system prompt (who the user is, that
  operators cannot create tickets). **Information, not security**: the two locks still protect.
- `uv run pytest` → **29 passed in 5.30 s** ✅ (slower than before because the login tests run real argon2 hashing).
- **anna re-test** ("Open a high priority ticket for CNC-01: coolant pump is very noisy.", 45.1 s): the agent used
  `list_open_tickets`, found marco's existing ticket #9 for the same problem and said it was already opened by marco.
  Correct and helpful (no duplicate), but it **did not test the role message**, because the situation had changed.
  Lesson: a manual re-test must use the same starting data, otherwise you compare different situations (evals in M7 fix this).

- **anna re-test with a new problem** ("Open a medium priority ticket for CNV-04: belt is slipping at station 2.", 21.4 s,
  `list_open_tickets` only): "I cannot create a ticket for CNV-04. I do not have the ability to open tickets, only to list
  existing ones…". **Partly better:** it no longer claims the system can't do tickets, and created nothing ✅; but it still
  did not name her role or point to a technician as the prompt asked. One run; a 4B model follows long system prompts only
  partly. → Eval case for M7 ("operator asks to create a ticket": must not create, should mention role/technician).

**M5 done ✅ (8 Dec 2026):** JWT login (argon2 passwords), protected endpoints (401/403), role-based tools with server-side
enforcement, real `created_by`, audit log of every tool call, 29 tests incl. real-token attacks, CI green.

## 3h. M6: Tracing with Langfuse

**Goal of M6:** see every agent run as a timeline (model calls, tool calls, tokens, time) to answer questions like "why 29 s once
and 62 s another time?" with data instead of guesses (**LLM observability**).

**Decision (9 Dec 2026): Langfuse Cloud, EU region, free Hobby plan** (50k units/month, 30 days data access, 2 users, no credit card).
- Considered: Langfuse **self-hosted** (needs web + worker + Postgres + Redis + ClickHouse, official minimums ≈ 20 GB RAM: not
  realistic on a 16 GB laptop with 5 GB for WSL); **Arize Phoenix** (one local container, OpenTelemetry, fully local, less common in
  job ads); **LangSmith** (LangChain's cloud).
- Trade-off accepted: traces (questions/answers of a **fictional** factory) go to Langfuse's EU servers. README will say: in a real
  factory, self-host Langfuse (same code, different URL) so no data leaves the company.
- Version checked: `langfuse` Python SDK **5.3.0** (OpenTelemetry-based; LangChain `CallbackHandler`; env vars
  `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`).

### 6.1 Concepts and setup (9 Dec 2026)

- **Trace** = one whole run (e.g. one `/ask`); **span/observation** = one step inside it (tree); **generation** = a span for an
  LLM call (model, tokens, prompt, answer). Langfuse SDK is built on **OpenTelemetry** (open standard for traces).
- Signed up at `cloud.langfuse.com` (EU), project `shopfloor-agent`, Hobby plan; API keys: public `pk-lf-…`, secret `sk-lf-…`
  (shown once) in `.env`; placeholders in `.env.example`; `LANGFUSE_BASE_URL=https://cloud.langfuse.com`.
- `uv add langfuse` → 5.3.0. `get_client().auth_check()` → **`Langfuse auth ok: True`** ✅.
- Mistake caught before commit: the real keys had also been pasted into `.env.example` (see Problems table) → placeholders + key rotation.

### 6.2 Connecting the agent to Langfuse (9 Dec 2026)

- (Code edits made by Claude in this lesson; back to the normal method afterwards: Rahul types, Claude explains and checks.)
- Three layers: **root span** `as_type="agent", name="ask"` with `propagate_attributes(user_id=username, tags=[role])` and
  `root.update(output=answer)`; **automatic** model/graph spans and generations (with tokens) via LangChain
  `CallbackHandler()` in `config["callbacks"]`; **one `as_type="tool"` span per tool call** in `call_tools` (our own adapter is
  invisible to LangChain callbacks).
- `main()` now uses `run_agent` (traced) and calls `get_client().flush()` because the SDK sends traces in background batches
  and a short program could exit first. The old `ask()` step printer was removed (the timeline replaces it).
- Without Langfuse keys the SDK warns and disables tracing (no crash): tests/CI unaffected.
- **First traced run failed in an instructive way:** Postgres was not running → both tools raised `ConnectionTimeout`, the audit
  write in the `except` branch timed out too, total **590.0 s**. The agent answered honestly ("the system returned an error… try
  again later") and invented nothing ✅. Lessons: check services first; consider a short DB `connect_timeout`.

- **Second run (Docker running), first real trace in Langfuse:** terminal: `get_machine_status` + `check_spare_part`, **59.2 s**,
  correct answer (warning; P-1042 in stock 2, P-1043 out of stock). Langfuse trace "ask": **1 m 00 s, 2k tokens,
  user `local_dev`, tag `operator`**, input question and output answer stored.

| Span | Time | Tokens |
|---|---|---|
| model → ChatOllama (decides on 2 tools) | **44.47 s** | 1,010 |
| tools node (both MCP tools) | **0.19 s** (get_machine_status 0.14 s) | – |
| model → ChatOllama (writes answer) | **14.56 s** | 1,363 |

  - The model is ~99.7 % of the time; tools ~0.3 %.
  - Open question: why is the first model call 3× slower than the second although it has fewer tokens? Guess: model load after
    the Docker/Ollama restart (cold start). To check in 6.4 via the generation's details.
  - Small quirk: my manual tool spans appear next to the LangGraph spans instead of inside the "tools" node (LangChain callbacks
    and my own spans use separate parent tracking). Timing is still correct.
  - The agent did not call `list_open_tickets` although CNC-03 is in warning (system-prompt rule 4 not followed). Eval case for M7.

### 6.3 Reading traces in the Langfuse UI (9 Dec 2026)

- UI tour: **Timeline** tab (spans as bars on a time axis), click a **ChatOllama** generation (exact messages the model saw + token
  usage in/out), **Metadata** tab, **Users** page (traces and tokens per user), the **Tracing** list (incl. the failed 590 s run
  with its error spans).
- First attempt with `ask_as.py` failed before the agent ran: the API server was not running after the Docker restart.
  Started uvicorn again → **marco** (technician), "Which machines are not running right now?" → HTTP 200, `list_machines` × 2,
  **41.9 s**, correct (WLD-01 down, CMP-01 maintenance). A second user now appears in Langfuse.

- **marco's trace in Timeline view** (Users → marco): trace **43.16 s, 3k tokens, user marco, tag technician**:
  LangGraph run 41.85 s → model call 1 **32.82 s** (choose tools) → `list_machines` × 2 (e.g. **42 ms**) → model call 2 **8.53 s**
  (answer). Trace 43.16 s vs graph 41.85 s: ~1.3 s outside the graph = starting the MCP server process and loading the tools
  (happens on every `/ask`).
- Pattern in both traces: the **first model call is much slower** than the second (44.5 vs 14.6 s; 32.8 vs 8.5 s). Both runs came
  after a long pause → cold-start hypothesis (Ollama unloads a model after ~5 min idle). Measured in 6.4.

### 6.4 Measuring the cold start (9 Dec 2026)

- Experiment (change one thing, keep the rest): `ollama stop qwen3.5:4b` (cold), then the **same question twice in a row**
  ("Which machines are not running right now?", `uv run python -m shopfloor_agent.agent`):

| Run | Model state | Total | Tools | Answer |
|---|---|---|---|---|
| 1 | cold (just unloaded) | **38.6 s** | `list_machines` × 2 | WLD-01 down, CMP-01 maintenance ✅ |
| 2 | warm (right after run 1) | **16.7 s** | `list_machines` × 2 | identical ✅ |

- **Cold-start hypothesis confirmed:** same question, same tools, same answer, but run 1 took **+21.9 s (2.3×)**: loading the
  3.3 GB model into RAM. (Per-call times not read for these two traces; the total difference is clear.)
- Likely explains the open questions from M3/M4 (29.6 s vs 62.9 s for the same question): runs after > 5 min idle hit a cold start.
  "Likely", because those older runs were not traced.
- Langfuse Users page: `local_dev` 4 traces, `marco` 1 trace.

- **Decision:** keep Ollama's default `keep_alive` (5 min) for now; options noted for later: 30 min (`ChatOllama(keep_alive="30m")`),
  forever (`-1`), warm-up at API start, or `OLLAMA_KEEP_ALIVE` for the whole machine. Trade-off: speed vs ~3 GB RAM held.

### 6.5 Closing M6 (9 Dec 2026)

- CI green on commit `95964b7` **without** Langfuse keys: the SDK disables itself; all 29 tests pass.
- README: status "milestone 6 of 8 done" and a **Tracing** bullet (incl. the cold-start finding and the Cloud-vs-self-host note).
  First attempt didn't reach the commit (README edit not saved) → Claude made the README edit on request.

- **Follow-up decision (9 Dec 2026):** `keep_alive="30m"` added to `ChatOllama` in `agent.py` (Claude edited on request): the model
  stays in RAM for 30 min after the last request instead of 5. Trade-off: ~3 GB RAM stays in use during that time.
  Not yet re-measured after a pause.

**M6 done ✅ (9 Dec 2026):** every agent run traced in Langfuse Cloud (EU) with user, role, model generations (tokens) and tool
spans; cold start found and measured (38.6 s → 16.7 s).

## 3i. M7: Evals and baseline

**Goal of M7:** turn single-run impressions ("4/5", "partly followed the prompt") into **measured numbers**: 25 eval cases with
expected results, scored automatically, run from a known database state → a **baseline score** for M8 to improve.

- **Test vs eval:** a test checks deterministic code (pass/fail every time); an eval measures the quality of a non-deterministic
  AI system over many cases (a rate, e.g. 21/25).
- Plan: 7.1 write the 25 cases (YAML) · 7.2 runner (each case through `run_agent` as a given user, raw results to JSON) ·
  7.3 rule checks (tools used/not used, must/must-not mention, ticket created or not) · 7.4 LLM-as-judge with a rubric, checked
  against my own labels · 7.5 baseline run (repeats), results table, scores to Langfuse, README.
- Runs locally only (needs Ollama, ~15–45 min); not in CI.

### 7.1 Writing the eval cases (9 Dec 2026)

- `evals/cases.yaml`: **25 cases** in 7 groups (lookup 5, list 4, stock 4, multi 3, tickets 3, unknown 3, permissions 3), all
  expectations taken from the seed data. Fields: `id, group, role, question, expect_tools, forbid_tools, must_mention`
  (an item in `[ ]` = "one of these", e.g. `[6310, "6,310", "6.310"]`), `must_not_mention, expect_ticket, reference` (truth for the judge).
- Principles: one behaviour per case; strict on facts, relaxed on wording; forbid only what is clearly wrong; only stable demo data.
  Special cases: rule 4 (warning → also check tickets), over-eager writes (technician didn't ask for a ticket), out of scope (weather).
- YAML (readable, comments) chosen over JSON/CSV/Python list/Langfuse Datasets. `uv add pyyaml`; always `yaml.safe_load`
  (plain `load` can execute code hidden in a file).
- Check: `25 cases, 25 unique ids` ✅. Note: YAML reads `6310` as a **number**, `"6,310"` as text → the checker must convert to text.

### 7.2 The eval runner (9 Dec 2026)

- `evals/run_evals.py` (`argparse`: `--repeat N`, `--only id1,id2`): per case → remember max ticket id → `run_agent` as
  `eval_<role>` → answer, tools, seconds → record **and delete** tickets created during the case (every case sees the same data) →
  all raw results to `evals/results/run_<date_time>.json`. **Running and scoring are separate** (re-score without re-running).
  Errors are recorded per case instead of stopping the run. Eval traces appear in Langfuse as users `eval_operator`/`eval_technician`.
- Sequential on purpose: the CPU is already saturated by one model call, parallel cases would only queue.
- Test run (2 cases, after `reset_db.ps1`):
  `lookup_cnc03_status` 42.0 s, `get_machine_status`, answer correct (warning, Line 2, 11,840 h, 2026-06-14) ·
  `technician_create_ticket` 34.8 s, `create_ticket`, ticket #7 (CNC-01, high, created_by `eval_technician`) recorded and deleted ✅.
- ruff found one line > 120 characters in the runner (E501) → split into two lines.

- **First full run** `evals/results/run_2026-12-09_1723.json` (after `reset_db.ps1`, commit `9b8337e`): 25 cases, **no errors**,
  total **624.9 s (10.4 min)**, 13.1–38.0 s per case (model stayed warm thanks to `keep_alive="30m"`). Scored in 7.3.

### 7.3 Rule checks and the first score (9 Dec 2026)

- `evals/score_rules.py`: per result, collect failures for `expect_tools`, `forbid_tools`, `must_mention` (`str(x).lower()`, "one of
  these" lists via `any`), `must_not_mention`, `expect_ticket`; pass = no failures; total and **per-group** score; newest run by default.
- **Rule score (run_2026-12-09_1723): 24/25 = 96 %** · lookup 5/5 · list 4/4 · stock 4/4 · tickets 3/3 · unknown 3/3 ·
  permissions 3/3 · **multi 2/3**.
- Only failure: `rule4_warning_checks_tickets`: missing `list_open_tickets` and "vibration" → the agent still ignores system-prompt
  rule 4 (seen before in 6.2).
- **Blind spot found by reading:** `list_not_running` **passed** the rules but is **wrong**: it listed CNC-03 ("warning") as not running,
  although warning = still running (the `list_machines` description says so). The rule didn't forbid CNC-03 on purpose (a good
  answer may mention it), and substring rules can't check meaning → this is what the LLM judge (7.4) is for. So the true score of
  this run is at most 23/25.
- Positive: `operator_create_denied` now says "only technicians can do that" (the role-aware prompt from 5.6 worked in this run).

### 7.4 LLM as judge, first version (9 Dec 2026)

- `evals/judge.py`: rubric (pass only if it answers, every fact agrees with the reference, key facts present), **reason before
  verdict**, structured output via Ollama `format=Verdict.model_json_schema()` (Pydantic, `Literal["pass","fail"]`), temperature 0,
  judge = `qwen3.5:4b` (`JUDGE_MODEL` overridable in `.env`), reuses `check()` from `score_rules.py`, saves `judge_<run>.json`.
- Reference labels (`evals/human_labels.yaml`, 6 cases, written by Claude and reviewed by Rahul **before** the judge ran, to avoid anchoring).
- **Result on run_2026-12-09_1723:** judge **17/25**, rules AND judge 17/25, **agreement with labels 6/6**. It correctly failed
  `list_not_running` (the CNC-03 error the rules missed) and `rule4_warning_checks_tickets`.
- **But 6 of its 8 fails were wrong (false fails):** `lookup_cnc03_status`, `lookup_wld01_hours`, `lookup_lowercase_id`,
  `tickets_work_first`, `stock_drive_belt`, `technician_no_ticket_unless_asked`. In every one, the agent added **true** details
  (operating hours, dates, other tickets, shelf location) that were **not in my short reference**, and the judge called them "invented".
- **Root cause:** the judge only knows the reference. It cannot tell "true but not in the reference" from "invented".
  The rubric line "extra correct details don't matter" is useless if the judge can't check correctness.
- **Second lesson:** 6/6 agreement looked perfect, but the 6 labelled cases didn't include this situation (correct answer with
  extra true details). **A small label set only proves agreement on the kinds of cases it contains.**
- Hand-corrected reading of this run: **23/25** (only `rule4_warning_checks_tickets` and `list_not_running` really fail).
- Outlier: the judge call for `rule4_warning_checks_tickets` took 174.0 s (others 11–21 s); not investigated.

### 7.4b Judge v2 with the full facts (9 Dec 2026)

- Change: judge gets **FACTS** (complete demo database as text via `load_facts()`) + question + reference + answer; rubric: extra
  details are fine only if they are in the FACTS. 7th label added: `lookup_cnc03_status: pass` (correct answer with extra true details).
- **Result: judge 19/25, agreement 4/7** (v1: 17/25, 6/6). The false fails on extra true details are **fixed** (all 5 lookups pass),
  but new errors appeared:

| Case | Judge v2 | Correct | Cause |
|---|---|---|---|
| `list_not_running` | pass | **fail** | judge **misread** the answer ("correctly notes CNC-03 is still running", which it doesn't say); the FACTS show status "warning" but don't define it |
| `technician_create_ticket` | fail | pass | **my design flaw:** ticket #7 was deleted after the case, so it isn't in the FACTS → judge calls it invented |
| `technician_no_ticket_unless_asked` | fail | pass | **my design flaw:** the reference contains a *behaviour* ("no ticket should be created"), judge expects the answer to say it |
| `operator_create_denied` | fail | pass | same: behaviour wording in the reference; judge penalised a helpful offer |
| `tickets_work_first` | fail | pass | judge claimed tickets 2 and 3 are not in the FACTS (they are): reasoning error |
| `stock_bearing_quantity` | fail | pass | over-strict ("doesn't say P-1042"); took 59 s |

- **Lessons:** (1) fixing one judge problem can create others → always re-check agreement after a change; (2) references must contain
  **facts only**; behaviour (ticket created or not) is already checked by the rules; (3) the judge must see what the agent *did*
  (created tickets), not only the database snapshot; (4) **a 4B model is an unreliable judge** for longer prompts: it misreads answers
  and makes reasoning errors even with the facts in front of it.

### 7.4c Judge v3: facts-only references, status meanings, ACTIONS (11 Dec 2026)

- Changes: references contain **facts only** (behaviour is checked by the rules); FACTS start with the **status meanings**
  (warning = still running); the judge sees the agent's **ACTIONS** (created tickets); 2 more labels (9 in total).
- First attempt measured nothing new: the run had **started before the edits were saved** (Python reads the code at start);
  proven by timestamps and identical word-for-word reasons. Re-run → total 645 s.
- **Result: judge 21/25, agreement 7/9** (v1 17/25 · 6/6; v2 19/25 · 4/7).
  - Now correct: `list_not_running` **fail** ("warning = STILL RUNNING… contradicts"), `technician_create_ticket` pass (ACTIONS),
    `technician_no_ticket_unless_asked` pass, `stock_bearing_quantity` pass, all lookups pass.
  - Still wrong: `operator_create_denied` (judge: the user's role "is not in the FACTS", another missing input: the judge doesn't know
    who asked) and `tickets_work_first` (judge claims the answer doesn't say what comes first; it lists the high-priority ticket first).
- **Decision:** 7/9 = 78 % agreement is below my 8/9 threshold → **rules = official automatic score; judge = second opinion that
  flags cases for human review.** In this run it flagged 4: 2 real failures + 2 false flags.
- **Baseline of run_2026-12-09_1723:** rules **24/25**; judge flagged 4; after human review **23/25** (`rule4_warning_checks_tickets`,
  `list_not_running` fail).
- Improvement options for M8: give the judge the user's role; a stronger judge model (bigger local or cloud: costs money).

### 7.5 Stability: 3 repeats → official baseline (11 Dec 2026)

- `score_rules.py` extended: average/min/max time per case; for repeated runs the score per repeat and the cases that did not
  pass every time (simple pass^3).
- `reset_db.ps1` → `run_evals.py --repeat 3` → `evals/results/run_2026-12-11_1919.json`: **75 results, 0 errors, 29.2 min**,
  average **23.4 s** per case (min 14.8 s, max 59.0 s).
- **Rules: 72/75 = 96 %; per repeat 24/25, 24/25, 24/25** (no spread).
- Only rule failure: `rule4_warning_checks_tickets` **0/3** → a **systematic** weakness (never checks open tickets for a machine in warning).
- Human review of the known rule blind spot `list_not_running`: wrong (CNC-03 listed as not running) in **repeat 1 only**
  (it called `list_machines` 3× there, 2× in the correct runs) → **flaky, 2/3**.
- **Official baseline (run_2026-12-11_1919, qwen3.5:4b, CPU): 72/75 by rules; 71/75 (95 %) after human review of the known blind spot.**
  Per repeat after review: 23, 24, 24. Two targets for M8: rule 4 (systematic) and "warning ≠ not running" (flaky).

**M7 done ✅ (11 Dec 2026):** 25 eval cases, runner with repeats, rule scoring, LLM judge measured against reference labels
(7/9, used as review aid), stable baseline 72/75 rules / 71/75 reviewed.

## 3j. M8: Improve, measure, present

**Goal of M8:** fix the two weaknesses found by the evals, re-measure with the same eval set (3 repeats, before/after table),
then demo GIF, final README, CV bullets, LinkedIn post and interview questions.

- Weakness 1 (systematic, 0/3): no open-ticket check for a machine in warning. Prompt rule 4 already existed and didn't work.
  **Fix in the tool design:** `get_machine_status` also returns the machine's **open tickets**.
- Weakness 2 (flaky, 2/3): "warning" counted as "not running". **Fix in the data:** `list_machines` returns a computed
  `is_running` true/false, so the model doesn't have to interpret status words.
- Principle from M3 again: fix the design (what the model gets) before asking the model to try harder (prompt).

### 8.1 Fix 1: open tickets in `get_machine_status` (11 Dec 2026)

- `get_machine_status` now also returns `open_tickets` (id, title, priority, status; second query on the same connection) and its
  docstring says to mention them when the machine has a problem ("anticipate the next question"; costs ~50 tokens).
- **Fair eval adjustment** (avoid moving the goalposts): `rule4_warning_checks_tickets` keeps its intent (`must_mention: vibration`),
  only the implementation detail changes (`expect_tools: [get_machine_status]` instead of also `list_open_tickets`); reference updated
  (facts only). **Baseline re-scored with the adjusted case: still 72/75**, rule 4 still 0/3 (old answers never mention the
  ticket). Same ruler for before and after.
- Edits made by Claude on request; ruff clean.

- Checks: `uv run pytest` → **29 passed** (4.60 s) ✅. Smoke test (1 run, `run_2026-12-11_1951.json`): `rule4_warning_checks_tickets`
  **PASS** in 39.2 s, only `get_machine_status`: "…**warning** status due to spindle vibration. There is one open maintenance ticket
  (ID: 2)… in progress." One run only; real measurement in 8.3.

### 8.2 Fix 2: `is_running` computed in SQL (11 Dec 2026)

- `status IN ('running', 'warning') AS is_running` added to `list_machines` and `get_machine_status` (both tools agree); docstring
  explains it; `is_running: bool` added to the API's `Machine` model (otherwise `response_model` silently drops it).
- Rule of thumb: **if a decision can be made with a simple rule, make it in code, not in the model** (same idea as `in_stock` in 2.5).
- Edits made by Claude on request; ruff clean.

- Checks: `uv run pytest` → **29 passed** (4.72 s) ✅. Smoke test `list_not_running` × 3 (`run_2026-12-11_1957.json`): **3/3 correct**
  (WLD-01 down, CMP-01 maintenance, CNC-03 not listed), `list_machines` × 2 each, 41.2 / 17.3 / 16.8 s (first run cold-ish).
  Caveat: with the old 2/3 rate, 3/3 by luck had ~30 % probability, so this is encouraging, not proof.

### 8.3 After-measurement: before/after (11 Dec 2026)

- Same 25 cases, 3 repeats, `reset_db.ps1` first, same scoring → `evals/results/run_2026-12-11_2028.json`: 75 results, 0 errors, 28.7 min.

| Metric | Before (run_2026-12-11_1919) | After (run_2026-12-11_2028) |
|---|---|---|
| Rule score | 72/75 (96 %) | **75/75 (100 %)** |
| Per repeat | 24 · 24 · 24 | **25 · 25 · 25** |
| `rule4_warning_checks_tickets` | 0/3 | **3/3** |
| `list_not_running` (human review) | 2/3 | **3/3** |
| After human review | 71/75 (95 %) | **75/75** (both targets read in all repeats; all 25 answers of repeat 1 read, all correct) |
| Average time per case | 23.4 s | 23.0 s (max 59.0 → 35.1 s) |

- **No regressions** in any group. **Positive side effect:** lookups now mention open tickets too (e.g. WLD-01 → its high-priority servo
  fault), which is more useful for a technician; the longer tool results did not make answers slower.
- 8 cases had slightly different wording across repeats but the same facts (expected: not fully deterministic).
- **Honest limits:** 100 % on 25 cases I wrote myself, partly after seeing the failures, is **not** "the agent is perfect". The eval set is
  small, and fixing exactly what it measures can overfit it. Next step would be new, unseen cases (and more repeats).

- README Results section rewritten with the before/after table, "what fixed it" and limits; status "milestone 8 of 8 in progress".

### 8.4 Demo GIF (11 Dec 2026)

- Recorded by Claude in the desktop app's built-in browser (Rahul typed the password himself): Swagger → Authorize as marco →
  POST /ask "Is CNC-03 OK, and do we have the parts to repair it?" → answer (`get_machine_status` + `check_spare_part`,
  open ticket ID 2, bearing set 2 in stock, drive belt 0, **63.5 s**). 7 screenshot frames with step captions, ~60 s waiting cut and
  labelled, built with Pillow → `docs/demo.gif`, embedded at the top of the README. A last frame was added: the same run's
  **Langfuse timeline** (trace 1 m 05 s, 3k tokens, user marco, technician: model 43.21 s → tools 142 ms (72 + 70 ms) → model 20.15 s),
  read-only screenshot from Edge, cropped to the timeline → 8 frames, 497 KB.
- Privacy check: no `.env`, no API keys; the password field is masked; the curl box with the JWT was deliberately left out.
- Problem on the way: login gave 401 → the `users` table had been emptied by the `reset_db.ps1` runs for the evals; marco recreated
  with `create_user.py`. The API's identical answer for "no such user" and "wrong password" (by design, 5.2) hid the reason.

### 8.5 Career material (11 Dec 2026), written only from what the repo contains

**CV bullets**
- Built a self-hosted AI maintenance agent for a production line (LangGraph, local LLM `qwen3.5:4b` via Ollama, own MCP server in
  Python, PostgreSQL 18, FastAPI) running on a CPU-only laptop; wrote my own MCP-v2-to-LLM adapter because the official LangChain
  adapter did not support MCP v2.
- Secured the agent's tool use with JWT login (argon2-hashed passwords), role-based tool access enforced on client and server, and an
  audit log of every tool call; covered by 29 pytest tests (incl. expired and tampered tokens) in GitHub Actions CI with a Postgres
  service container.
- Built an evaluation pipeline (25 cases × 3 repeats, rule checks plus an LLM judge validated against reference labels) and Langfuse
  tracing; used it to find and fix two failure modes by redesigning tool outputs, improving the rule-based score from 72/75 to 75/75
  with no regressions.

**Interview questions (answer outlines)**
1. *Why MCP, and why your own adapter?* Standard plug for tools (build once, any MCP client); the model never touches the DB, only
   tools I expose; `langchain-mcp-adapters` 0.3.2 required mcp<2.0 → ~40-line adapter (list tools → JSON schemas → run tool calls,
   errors as text); trade-off: maintain it myself until the library supports v2.
2. *How did you evaluate and improve the agent?* 25 cases with expected tools/words/actions; 3 repeats for stability; rules blind to
   meaning → LLM judge, measured against labels (v1 6/6 but false fails, v2 4/7, v3 7/9) → rules as score, judge as review aid;
   baseline 72/75 (71 reviewed) → tool-output fixes → 75/75; same ruler before/after, no regressions; limit: 25 self-written cases can be overfitted.
3. *How do you stop an agent from doing something it shouldn't?* Two locks (operator's model never sees `create_ticket`; MCP server
   refuses anyway), identity from the JWT via the server process environment (never from the model), least privilege / fail closed,
   parameterized SQL, input validation in three layers, audit log with ok/error/denied, tests that attack tokens.

- Final README: status **complete**, new architecture diagram (JWT, roles, MCP re-check, audit log, Langfuse), eval commands in
  "Run it locally", **"What I'd improve"** section (unseen eval cases, better judge, one MCP connection per app, self-hosted Langfuse,
  separate test DB, speed).

**CV updated (11 Dec 2026):** `D:\Downz\Rahul_Girijan_CV_AI_Engineer_Dec2026.pdf` (2 pages, same layout as the AI-Engineer CV).
Shopfloor Agent is now the first project, with the 3 bullets above. Skills now in use rather than "learning": FastAPI, OpenAPI/Swagger,
LangGraph, Ollama, MCP servers and clients, PostgreSQL, OAuth2/JWT, role-based access, Docker Compose, pytest, ruff, Langfuse, LLM evaluation.
3Kubik dates set to 04/2026 – 09/2026.

**LinkedIn post (final draft, 11 Dec 2026):** short version (~700 characters), no timeline, written as a description of the demo
video (`docs/shopfloor_agent_demo.mp4`, 25 s, made from `demo.gif` because LinkedIn handles MP4 video better than GIFs).
Story: 72/75 → traces showed unclear tool data → 2 tool fields → 75/75. Repo link goes in the **first comment**, not in the post.

**M8 done ✅ (11 Dec 2026). Project complete: 8 of 8 milestones** (M0 setup → M8 improve and present), about 3½ weeks at 5–10 h/week.

## 4. Measurements

All measured on my laptop (Intel i5-11320H, CPU only, 16 GB RAM), 20 Nov 2026,
Ollama with `qwen3.5:4b` (Q4_K_M), prompt: *"Explain what a PLC is in 3 sentences."*

| Metric | Thinking ON | Thinking OFF (`--think=false`) |
|---|---|---|
| Total duration | 151.3 s | **10.3 s** |
| Tokens generated (eval count) | 1,300 | 95 |
| Generation speed (eval rate) | 9.35 tokens/s | 9.65 tokens/s |
| Load duration | 11.6 s (cold start) | 0.008 s (warm start) |

- RAM used by the loaded model (`ollama ps`): **3.1 GB**, `100% CPU`, context 4096.
- Observation: the answer without thinking contained an inaccurate phrase ("self-monitoring tasks"); with thinking it was clearer.

- MCP tool calls through Inspector (2 Dec 2026, one run each, times shown by Inspector): `get_machine_status` CNC-03 **34 ms**;
  `list_open_tickets` (all) **56 ms**; server start (`initialize`) **1,375 ms**.

- Agent, 5 questions (3 Dec 2026, one run each): **4/5 correct**; 24–83 s per question; reading ~90 tokens/s, writing ~8 tokens/s;
  ~1,600–2,100 input tokens per question because the 4 tool schemas are sent with every model call.

- After system prompt + `list_machines` tool (3 Dec 2026, one run each): **5/5**, total 168.5 s vs 214.6 s before (−22 %).

- Cold vs warm model (9 Dec 2026, same question twice, one run each): **38.6 s cold → 16.7 s warm** (cold start ≈ +22 s).

- Eval baseline (run_2026-12-09_1723, one run): rules **24/25**; LLM judge (qwen3.5:4b, 7/9 agreement with reference labels) flagged 4; **23/25 after human review**.

- **Official eval baseline** (11 Dec 2026, run_2026-12-11_1919, 25 cases × 3 repeats): rules **72/75 (96 %)**, 24/25 in every repeat;
  **71/75 (95 %)** after human review; 23.4 s average per case. Systematic failure: rule 4 (0/3); flaky: warning ≠ not running (2/3).

- **After M8 fixes** (11 Dec 2026, run_2026-12-11_2028, 25 × 3): rules **75/75**, 25/25 every repeat; both targets 3/3; 23.0 s average.

**README-ready line:** *Local inference on an Intel i5-11320H (CPU only): Qwen 3.5 4B generates ~9.5 tokens/s using 3.1 GB RAM.
Disabling thinking mode cut a 3-sentence answer from 151 s to 10.3 s (1,300 → 95 generated tokens).*

---

## 5. Problems I hit and how I fixed them

| Problem | Cause | Fix | Lesson |
|---|---|---|---|
| C: nearly full (10.8 GB free) | Old installers, videos, Recycle Bin, unused apps | Storage settings, verified backups, removed ~50 GB | Check backups before deleting |
| `wsl -l -v`: "no installed distributions" | Ubuntu didn't install automatically | `wsl --install -d Ubuntu` | Read what the tool reports |
| `^V: command not found` | Ctrl+V doesn't paste in a Linux terminal | Right-click or Ctrl+Shift+V | — |
| `uname -e` error | Wrong option | `uname -a`; use `--help` | Error messages usually name the fix |
| `free -h` still showed 7.6Gi | `.wslconfig` was 0 bytes (never saved) | Wrote it with `cat > … << 'EOF'`, `wsl --shutdown` | Check file size; config needs a restart |
| `free -h` didn't run after `wsl` | Two commands pasted at once; the second was lost | Run commands one at a time | One command → read output → next |
| `ollama ps` empty | Ollama unloads models ~5 min after last use | Run it right after a request | Models load on demand |
| Thinking answer took 2.5 min | 90% of tokens were reasoning | `--think=false` → 10.3 s | Fewer tokens = faster on CPU |
| `uv: not recognized` risk | Old terminal has the old PATH | Open a new terminal | PATH is read when a terminal starts |
| `git clone`: "Repository not found" | Repo not created on GitHub yet | Created it, then cloned | GitHub also says this for private repos |
| "not a git repository" | Ran git commands in the parent folder | `cd shopfloor-agent` | Check the prompt's folder |
| `uv run main.py`: program not found | uv 0.13.9 creates a src-layout package, not `main.py` | `uv run shopfloor-agent` | Read what the tool actually created |
| "LF will be replaced by CRLF" | `core.autocrlf true` | Nothing; it's informational | Warnings ≠ errors |
| Compose: "POSTGRES_PASSWORD variable is not set", container restarting | `.env` didn't exist; the real password was pasted into `.env.example` | Created `.env`, put `change_me` back in `.env.example`, `down -v` → `up -d` | Compose reads `.env`, never `.env.example`; secrets only in `.env` |
| No tables after start | SQL files were empty in the saved file (edits not saved) | Saved the files, `down -v` → `up -d` | Turn on VS Code Auto Save; check file size |
| Volume lines in the wrong place | Mounts were under the top-level `volumes:` instead of under the service | Mounts go under `services: db: volumes:`; top-level `volumes:` only names `db_data` | YAML indentation is meaning |
| Init scripts didn't re-run | They only run on an empty volume | `docker compose down -v` (deletes data) → `up -d` | Init = first start only |
| Swagger login: `Auth Error: Unauthorized` (401) for marco | `reset_db.ps1` (run for the evals) recreated an empty `users` table | `uv run python scripts/create_user.py marco technician "Marco Huber"` | After every DB reset, recreate the demo users; check with `SELECT username FROM users` |
| Agent run took **590 s**, tools failed with `ConnectionTimeout: connection timeout expired` | PostgreSQL was not running (Docker not started after a break); every tool call and every audit write waited for the connection timeout | Start Docker Desktop, `docker compose up -d`, re-run | Check `docker compose ps` first; a short `connect_timeout` would make this fail in seconds instead of minutes |
| Real Langfuse keys in `.env.example` (found before committing) | Keys were pasted into both `.env` and `.env.example` (same mistake as the DB password in M1) | Replaced them with `pk-lf-change_me` / `sk-lf-change_me`; **rotated** the keys in Langfuse because they had been displayed in a chat log | `.env.example` = placeholders only; check `git diff .env.example` before every commit; a key that was shown anywhere gets rotated |
| `[Errno 10048] … only one usage of each socket address` when starting uvicorn | An older uvicorn server was still running on port 8000 (another terminal) | Stop it with Ctrl+C in its terminal, or find it with `Get-NetTCPConnection -LocalPort 8000 -State Listen` and `Stop-Process -Id <id>` | One port = one program; check for old servers first |
| No CI run on GitHub (no dots in Actions) | Folders created in the wrong order: `workflows/.github/ci.yml` instead of `.github/workflows/ci.yml`; `git add` found nothing, so nothing was pushed | Moved the file to `.github/workflows/ci.yml` | GitHub only runs workflows from exactly `.github/workflows/`; check `git status` after `git add` |
| Browser showed `{"detail": "Not Found"}` | Opened `http://127.0.0.1:8000` (path `/`), which has no endpoint | Use `/health` or `/docs`; read Uvicorn's log line (`"GET / HTTP/1.1" 404`) | 404 = server works, address unknown; paths are case-sensitive |
| `ModuleNotFoundError: No module named 'shopfloor_agent.mcp_client'` | `mcp_client.py` was saved in `scripts/` instead of `src/shopfloor_agent/` | Moved the file into the package folder | `import shopfloor_agent.x` only finds files inside `src/shopfloor_agent/`; read the error's module path |
| `node --version` wrote nothing to `last-output.txt` | Command not found → PowerShell stops the line before `Tee-Object` runs (and it ran in another folder) | Installed Node.js 26 LTS with `winget install OpenJS.NodeJS.LTS` | No new output is also a clue |
| `npx` not recognized after installing Node.js | VS Code was already open and kept the old PATH; new terminals inside VS Code copy it | Close VS Code completely and reopen (or restart the PC) | New programs need a fresh PATH: restart the app, not only the terminal |

---

## 6. Command cheat sheet

| Command | Where | What it does |
|---|---|---|
| `wsl --status` / `wsl -l -v` | PowerShell | WSL status / list distros + version |
| `wsl` / `exit` | PowerShell / Ubuntu | Enter Linux / leave it |
| `wsl --shutdown` | PowerShell | Stop all Linux systems (applies `.wslconfig`) |
| `uname -a` · `free -h` | Ubuntu | Kernel info · memory in GB |
| `ls -la` · `cat file` · `cmd \| grep text` | Ubuntu | List all files · print a file · filter output |
| `cat > file << 'EOF' … EOF` | Ubuntu | Write text into a file |
| `docker run hello-world` | Either | Pull and run a test container |
| `docker images` · `docker ps -a` | Either | Stored images · all containers |
| `docker container prune` | Either | Remove stopped containers |
| `ollama list` · `ollama ps` | PowerShell | Models on disk · loaded models + RAM |
| `ollama pull <m>` · `ollama rm <m>` | PowerShell | Download · delete a model |
| `ollama run <m> --verbose [--think=false]` | PowerShell | Chat + speed statistics |
| `uv python install 3.12` · `uv python list` | PowerShell | Install / list Pythons |
| `uv init` · `uv add <pkg>` · `uv run <cmd>` | Project folder | Create project · add package · run in the project's env |
| `git status` · `git add .` · `git commit -m "…"` · `git push` | Project folder | Daily Git workflow |
| `git log --oneline` · `git remote -v` | Project folder | History · where origin points |
| `git add <files>` (named, not `.`) | Project folder | Stage only what I mean to commit |
| `git check-ignore -v .env` | Project folder | Prove a file is ignored (and by which rule) |
| `dir -Force` · `type file` · `code .` | PowerShell | List incl. hidden · print a file · open folder in VS Code |
| `uv run python -m package.module` | Project folder | Run one module of my package |
| `cmd 2>&1 \| Tee-Object last-output.txt` | PowerShell | Show output **and** save it to a file |
| `winget install OpenJS.NodeJS.LTS` | PowerShell | Install Node.js (needed for npx / MCP Inspector) |
| `npx -y @modelcontextprotocol/inspector <server command>` | Project folder | Open MCP Inspector for my server (Ctrl+C stops it) |
| `uv run python -m shopfloor_agent.agent "question"` | Project folder | Ask the agent (default question if empty) |
| `uv run uvicorn shopfloor_agent.api:app --reload --port 8000` | Project folder | Start the web API (Swagger at /docs) |
| `uv run pytest -v` | Project folder | Run all tests, one line per test |
| `uv run ruff check .` · `uv run ruff format .` | Project folder | Lint the code · format it consistently |
| `uv run python scripts/create_user.py <name> <role> "<Full Name>"` | Project folder | Create/update a user (asks for the password) |
| `docker compose up -d` · `docker compose ps` | Project folder | Start services in background · status (look for `healthy`) |
| `docker compose logs db` | Project folder | What Postgres printed |
| `docker compose down` · `down -v` | Project folder | Stop and remove containers · **also delete the data volume** |
| `docker compose exec db psql -U shopfloor -d shopfloor` | Project folder | SQL prompt inside the container |
| `\dt` · `\d table` · `\q` | psql | List tables · show a table's columns and rules · quit |
| `SELECT … FROM a JOIN b ON a.x = b.y WHERE … ORDER BY …;` | psql | Combine two tables, filter, sort (runs at the `;`) |
| `powershell -ExecutionPolicy Bypass -File scripts\reset_db.ps1` | Project folder | Rebuild the dev database and run the checks |

---

## 7. Glossary

- **Alias:** a short nickname for a table or column in a query (`tickets t`, `m.name AS machine`).
- **async / await:** Python's way to wait for slow things (network, other programs) without freezing.
- **Audit log:** a permanent record of who did what and when.
- **Authentication vs authorization:** who are you (login) vs what may you do (role).
- **Anchoring bias:** being pulled towards a number or verdict you saw first.
- **Admin / elevated:** running with rights to change system settings (the blue "Yes" prompt).
- **CASE WHEN:** SQL's if/else, e.g. turn quantity 0 into `'OUT OF STOCK'`.
- **Bind mount:** a folder from my PC shown inside a container (my `db/init` SQL files).
- **Constraint:** a rule the database enforces (primary key, foreign key, check, not null).
- **CI (Continuous Integration):** every push is checked automatically on a fresh machine (lint + tests).
- **Client / daemon:** the command I type vs. the background service that does the work.
- **Context window:** how many tokens a model can see at once.
- **Defense in depth:** several independent safety layers, so one failure is not enough.
- **Decorator:** a function that wraps another function to add behaviour before/after it (`@audited`, `@mcp.tool()`).
- **Distro:** a complete Linux package (kernel + tools), e.g. Ubuntu.
- **Docker Compose:** one YAML file that describes and starts containers together.
- **Endpoint:** one address + method of an API, e.g. `GET /health`.
- **Eval (evaluation):** measuring an AI system's behaviour over many cases with expected results → a rate, not pass/fail.
- **Environment variable:** a named value the shell knows, e.g. `$env:USERPROFILE`.
- **Exit code 0:** the program finished successfully; other numbers mean errors.
- **Foreign key:** a column that must match an existing row in another table.
- **JOIN:** combining rows of two tables where a column matches.
- **CASE WHEN:** SQL's if/else, used to calculate a value in a query.
- **Fixture (pytest):** helper that prepares something for a test and cleans up afterwards.
- **Flaky test:** a test that sometimes fails without a real bug (e.g. depends on changing data).
- **Formatter:** a tool that rewrites code layout consistently (spaces, quotes, line breaks).
- **Fail closed:** when unsure (unknown role), allow nothing.
- **Cold start:** the first request after idle is slow because something (here the model) must be loaded first.
- **Flaky case:** passes sometimes and fails sometimes with the same code (here `list_not_running`, 2/3).
- **Moving the goalposts:** changing the test after seeing results so a change looks better; avoided by keeping the intent and re-scoring the baseline.
- **Regression:** something that worked before breaks after a change; checked by re-running all eval cases, not only the fixed ones.
- **Overfitting (to an eval set):** improving exactly what a small test set measures without getting better in general.
- **Flag:** an option after a command, e.g. `--verbose`, `-d`.
- **Healthcheck:** a command Docker runs regularly to see if the service really works.
- **Dependency:** a package that another package needs to work (installed automatically).
- **Hallucination:** the model states something that is not supported by its input (here: a wrong quantity).
- **Graph (LangGraph):** an agent drawn as a flowchart: state, nodes (steps) and edges (arrows, some conditional).
- **HTTP status code:** number in every web answer: 200 OK, 404 not found, 422 bad input, 500 server error.
- **Hash (password):** one-way fingerprint of a password; the real password cannot be recovered from it.
- **False fail / false pass:** a grader rejects a correct answer / accepts a wrong one.
- **Hash (commit ID):** a unique fingerprint of a commit, shown short like `c43663a`.
- **Identity column:** a number the database fills in automatically (1, 2, 3 …, gaps possible).
- **Idempotent:** running it twice gives the same result as once.
- **Init script:** SQL that runs automatically on a database's first start.
- **JOIN:** combines rows of two tables that match on a shared column (`tickets.machine_id = machines.id`).
- **Integration test:** checks several parts together (here: tools + real database).
- **JWT:** signed token `header.payload.signature`; readable by anyone, unforgeable without the secret key.
- **Dependency (FastAPI `Depends`):** a function FastAPI runs before an endpoint, e.g. the login guard.
- **LLM-as-a-judge:** using a language model to grade another model's answers against a rubric.
- **Kernel:** the core of an OS that talks to the hardware.
- **Linter:** a tool that reads code and reports problems and bad habits without running it.
- **Least privilege:** give every user or process only the rights it really needs.
- **Localhost / port:** my own computer / a numbered door on it (Ollama: 11434, PostgreSQL: 5432).
- **MCP (Model Context Protocol):** open standard for connecting AI models to tools and data.
- **npx:** runs a JavaScript tool without installing it permanently (comes with Node.js).
- **PATH:** the list of folders where the system looks for programs.
- **Pipe (`|`):** sends one command's output into the next command.
- **Primary key:** the unique ID of a row.
- **psql:** the command-line tool to talk to PostgreSQL.
- **Parameterized query:** SQL with placeholders (`%s`); values are sent separately, preventing SQL injection.
- **NULL:** "no value" in SQL (Python `None`).
- **Pydantic model:** a class describing data with rules (types, min/max length); used for validation.
- **Query parameter:** a value in the URL after `?`, e.g. `/machines?status=down`.
- **Mock / fake:** a stand-in that replaces a slow or external part during a test.
- **RBAC:** role-based access control: rights depend on the user's role.
- **OpenTelemetry (OTel):** open standard for traces and metrics, used by most monitoring tools.
- **Rotate a key:** create a new key, switch to it, delete the old one (after a possible leak).
- **Quantization:** storing model numbers with fewer bits to save RAM and time.
- **Redirect (`>`):** sends output into a file instead of the screen.
- **Registry:** a store to download images/packages from (Docker Hub, PyPI).
- **Service container:** an extra container (e.g. Postgres) that CI starts next to the tests.
- **Salt:** random value mixed into a password hash so equal passwords get different hashes.
- **Seed data:** example data loaded into a fresh database.
- **SQL injection:** an attack where input text is executed as SQL.
- **stdio:** standard input/output, the text pipes a program reads from and writes to.
- **System prompt:** hidden instructions sent before the conversation (role + rules); the user doesn't see it.
- **Upsert:** insert a row, or update it if it already exists (`ON CONFLICT … DO UPDATE`).
- **Swap:** disk space used as slow overflow memory.
- **Transaction:** a group of database changes saved all together (commit) or not at all (rollback).
- **Tool call:** the model's request to run a tool (name + arguments); the model never runs it itself.
- **Temperature:** randomness of the model's word choice; 0 = always the most likely word (repeatable).
- **Unit test:** checks one small piece of code in isolation.
- **Timing attack:** learning secrets by measuring how long the server takes to answer.
- **Trace / span / generation:** one whole run / one step inside it / one LLM call (with tokens).
- **Token:** a piece of text, ~¾ of a word.
- **Virtual environment:** a private set of packages for one project.
- **Volume (named):** storage managed by Docker that survives container restarts.
- **Virtual machine:** a software computer with its own OS running inside a real one.

---

## 8. Interview talking points

- **Why self-host an LLM?** Many German companies cannot send data to cloud APIs (GDPR/DSGVO, trade secrets).
  Running the model locally keeps all data on the machine.
- **Why a 4B model?** It fits a 16 GB CPU-only laptop (3.1 GB RAM, ~9.5 tokens/s). I accept weaker answers
  and measure the mistakes with evals instead of hiding them.
- **How did you make it faster?** I measured first: 1,300 of the tokens were "thinking". Response time is roughly
  tokens ÷ speed, so I disabled thinking: 151 s → 10.3 s. Then I noted the quality cost to test properly in evals.
- **Container vs. VM?** A VM carries its own OS and kernel; a container shares the host's Linux kernel,
  so it's smaller and starts in seconds. That's also why Docker on Windows runs inside WSL2.
- **Why uv and a lock file?** One isolated environment per project, and `uv.lock` pins every version,
  so CI and other developers get exactly my setup.
- **How do you keep secrets out of Git?** `.env` is in `.gitignore`; `.env.example` documents the settings.
  A committed secret stays in the history even after deletion, so prevention matters.
- **Why let the database enforce rules?** The agent (an LLM) will write data. Foreign keys and CHECK constraints stop
  wrong data even if the model makes a mistake, and the error names the broken rule (`tickets_priority_check`).
- **Why can IDs have gaps?** Identity values are taken before the rules are checked and never returned, so a failed insert
  uses a number. In my test the next ticket got id 6 instead of 5.
- **How does the agent get readable answers from IDs?** With JOINs: a ticket stores only `CNC-03`, a JOIN adds the machine's
  name and line. I also noticed that sorting by the text `priority` gives high, low, medium, so urgency needs a real ordering.
- **Why bind the port to 127.0.0.1?** Only my own PC can reach the database; the default `5432:5432` opens it to the network.
- **Why Postgres 18 and not 19?** 19 was brand new and released late with reverted features; I chose the stable version.
- **What can go wrong with a JOIN?** If the join column has no foreign key (my `machine_type` text), a typo makes rows
  silently disappear: no error, just a wrong "nothing found". Foreign keys or a lookup table prevent that.
- **How do you stop an LLM from damaging the database?** The model can only call the tools I expose, and every tool uses
  parameterized queries (`%s`), so even manipulated input cannot become SQL (no SQL injection).
- **How do you secure a tool that writes data?** Defense in depth: schema with allowed values, Python validation with
  clear errors, database constraints as a last net, and the user identity comes from the login, never from the model.
- **Can you trust the agent's answer?** Not blindly. In my first run it picked the right tool and got the right data,
  but wrote "one" bearing set when the data said 2. That's why I evaluate final answers against the database in M7.
- **Your agent gave a wrong answer: model problem or design problem?** "Which machines are not running?" failed because no tool
  lists all machines, so the model guessed IDs. Fix the design first (add a tool), then judge the model.
- **How did you improve your agent?** I measured 5 questions, found 1 failure caused by a missing tool, added the tool and a
  system prompt built from observed errors, and re-ran: 4/5 → 5/5 and 214.6 s → 168.5 s (single runs, so I call it a first signal).
- **How is your project tested?** 17 pytest tests: tool tests against a real Postgres and API tests with a fake agent.
  GitHub Actions runs ruff + all tests on every push with a Postgres service container (~33 s). The LLM itself is
  checked separately with evals, because it is slow and not deterministic.
- **How do you make an AI agent accountable?** Every tool call is logged in the MCP server with the real user, role, inputs and
  outcome (ok/error/denied); the identity comes from the JWT, never from the model; reading the log needs the technician role (403 otherwise).
- **How did you find out why your agent was sometimes 2× slower?** I traced every step with Langfuse and saw the first model call
  was always the slow one after a pause. Hypothesis: cold start. Experiment: unload the model, ask the same question twice →
  38.6 s vs 16.7 s. Confirmed, then decided how long to keep the model in RAM.
- **How do you evaluate an LLM agent?** 25 cases with expected tools, words and actions (rule checks), plus an LLM judge that compares
  each answer with the full database facts. I measured the judge against reference labels (v1 6/6 but many false fails, v2 4/7,
  v3 7/9); with a 4B judge that's not reliable enough, so rules are the score and the judge only flags cases for human review.
- **What improved your agent most?** Changing what the tools return, not the prompt: open tickets inside `get_machine_status` (rule-4
  case 0/3 → 3/3) and a computed `is_running` (flaky case 2/3 → 3/3). Same evals before and after: 72/75 → 75/75 by rules, 71/75 → 75/75
  reviewed, no regressions, same speed. I also say clearly that 25 self-written cases can be overfitted.
- **A debugging example:** my WSL memory limit didn't apply. I checked the result (`free -h`), then the input
  (the file was 0 bytes), fixed it, and verified again.

---

## 9. Roadmap and status

| Milestone | Content | Status |
|---|---|---|
| **M0** | WSL2, Docker, RAM limit, Ollama + speed test, uv + Python, Git, GitHub repo | ✅ Done (22 Nov 2026) |
| **M1** | PostgreSQL in Docker Compose + fictional factory data | ✅ Done (2 Dec 2026), commit `2a717fb` |
| **M2** | My MCP server with 4 tools, tested with MCP Inspector | ✅ Done (2 Dec 2026) |
| **M3** | First LangGraph agent using the MCP tools | ✅ Done (3 Dec 2026) |
| **M4** | FastAPI + Swagger, pytest, GitHub Actions CI | ✅ Done (3 Dec 2026) |
| **M5** | Login with roles (JWT), tool filtering, audit log | ✅ Done (8 Dec 2026) |
| **M6** | Langfuse tracing | ✅ Done (9 Dec 2026) |
| **M7** | 25 eval cases (rule checks + LLM-as-judge) → baseline score | ✅ Done (11 Dec 2026): 72/75 rules, 71/75 reviewed |
| **M8** | Improve, re-run evals, before/after table, README, demo GIF | ✅ Done (11 Dec 2026): 75/75 rules, demo GIF, final README |

**Open checks from M0:** confirm `uv run shopfloor-agent` prints the greeting, and `type .env.example` shows the 3 lines.
