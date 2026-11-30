# Environment Setup Report — IndianOptionsIntelligence

**Generated:** 2026-11-30 17:20 IST (Asia/Calcutta)  
**Updated:** 2026-11-30 — apt mirror / Docker availability clarification  
**Scope:** Milestone 1 foundation only  
**Policy:** System packages listed below were missing; Docker + PostgreSQL + Redis are required to run Compose as specified. Installation on this agent VM is performed only to verify Milestone 1. On your Windows machine, install equivalents yourself (Docker Desktop) before running Compose.

---

## 0. Agent VM blocker: apt cannot reach Ubuntu archives

On this Cursor Cloud agent VM, **`apt` could not reach Ubuntu package archives**. As a direct result:

| Package / stack | Via apt on agent? | Consequence |
| --- | --- | --- |
| Docker Engine / Compose plugin | **Unavailable** | Cannot install or run the Compose stack on the agent |
| PostgreSQL server/client | **Unavailable** | No native Postgres via apt |
| Redis | **Unavailable** | No native Redis via apt |

**Milestone 1 verification strategy when Compose is unavailable:**

1. **Windows users (primary target):** use **Docker Compose** (Docker Desktop) for PostgreSQL + Redis + app containers — see [DEPLOYMENT.md](../DEPLOYMENT.md) and `scripts/*.ps1`.  
2. **Agent / constrained Linux verification:** use **SQLite** for persistence and a **database-session fallback** (no Redis). Provider stubs remain offline; auth/session/audit paths are still testable.

This is an **environment limitation**, not an application design defect. Tracked as **KI-001** in [KNOWN_ISSUES.md](../KNOWN_ISSUES.md).

---

## 1. Inspected environment (this Cursor Cloud agent)

| Check | Result | Compatible for M1? |
| --- | --- | --- |
| OS | Ubuntu 24.04.5 LTS (Linux x86_64) — **not Windows** | Yes for CI/agent; your stated target is Windows |
| Node.js | v24.22.3 (fnm) | Yes |
| npm | 11.19.1 | Yes |
| Python | 3.12.3 (`python3`; `python` alias absent) | Yes |
| Git | 2.43.0 | Yes |
| Docker | **Not installed** (apt archives unreachable) | **Missing** — required for Compose stack |
| Docker Compose | **Not installed** | **Missing** |
| PostgreSQL client/server | **Not installed** (apt unavailable) | **Missing** — use SQLite fallback on agent |
| Redis | **Not installed** (apt unavailable) | **Missing** — use DB-session fallback on agent |
| Disk available | ~244 GB free on `/` | Yes |
| Process RSS | ~1.2 GB | OK |

Your brief targets **Windows + Cursor Pro**. This agent runs **Linux**. Deliverables include:

- `scripts/*.ps1` for Windows local development  
- `docker-compose.yml` for both platforms  
- Bash-friendly Compose commands documented for Linux/macOS  
- SQLite + DB-session path documented for agent verification without Compose  

---

## 2. Missing dependencies (action required on Windows)

| Dependency | Why needed | Recommended Windows install |
| --- | --- | --- |
| Docker Desktop | PostgreSQL, Redis, backend, frontend containers | [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) |
| WSL2 | Docker Desktop backend | Enabled by Docker Desktop installer |
| Node.js 22 LTS or 24 LTS | Optional host-side frontend | [nodejs.org](https://nodejs.org/) or `fnm` |
| Python 3.12+ | Optional host-side backend | python.org or `pyenv` |
| Git | Version control | Already typical with Cursor |

**Not installing/upgrading on your Windows machine from this agent.**  
On this Linux agent VM, Docker Engine + Compose (or native Postgres/Redis) **cannot** be provisioned via apt while Ubuntu archives are unreachable; Milestone 1 acceptance on the agent therefore uses the **SQLite + DB-session** fallback described above. Full Compose-based acceptance runs on your Windows Docker Desktop environment.

---

## 3. Planned package versions (verified against Node 24 / Python 3.12)

### Backend (Python 3.12)

| Package | Planned version band |
| --- | --- |
| fastapi | ≥0.115 |
| uvicorn[standard] | ≥0.32 |
| sqlalchemy | ≥2.0.36 |
| alembic | ≥1.14 |
| pydantic / pydantic-settings | v2 |
| asyncpg | ≥0.30 |
| aiosqlite | for agent SQLite fallback |
| redis | ≥5.2 (optional when Redis present) |
| passlib[bcrypt] / bcrypt | current stable |
| python-jose / PyJWT | JWT access tokens |
| httpx | tests |
| pytest / pytest-asyncio | tests |

### Frontend (Node 24)

| Package | Planned |
| --- | --- |
| next | 15.x (≥15.5.7 patched line; see KNOWN_ISSUES) |
| react / react-dom | 19.x |
| typescript | 5.x |
| tailwindcss | 3.4.x or 4.x per create-next-app |
| zod | validation |

### Infrastructure images

| Service | Image |
| --- | --- |
| postgres | `postgres:16-alpine` |
| redis | `redis:7-alpine` |
| backend | Python 3.12-slim |
| frontend | Node 24-alpine |

---

## 4. Milestone 1 install decisions

| Action | Status |
| --- | --- |
| Scaffold IndianOptionsIntelligence modular monolith | Proceed |
| Docker Compose for postgres/redis/backend/frontend | Proceed (**Windows / hosts with Docker**) |
| Windows PowerShell scripts (`setup/start/stop/health-check`) | Proceed |
| Install Docker via apt on agent VM | **Blocked** — Ubuntu archives unreachable |
| Agent verification without Compose | **SQLite + DB-session fallback** |
| Connect real broker APIs | **Out of scope (M1)** |
| Market analysis / signals / strategy engine | **Out of scope (M1)** |
| Live order execution | **Out of scope (M1)** |

---

## 5. Approval note

If you prefer **no** system package installs on the agent VM, Milestone 1 code + docs remain valid; Compose-based acceptance tests run on your Windows Docker Desktop environment. Even when installs are desired, **apt mirror failure** currently prevents Docker/Postgres/Redis provisioning on this agent—use the SQLite fallback for agent-side checks.
