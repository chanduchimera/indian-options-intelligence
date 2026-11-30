# Deployment — IndianOptionsIntelligence

**Primary target:** Windows 10/11 + Docker Desktop + Cursor Pro  
**Secondary:** Linux/macOS with Docker Compose  
**Agent VM note:** Ubuntu archives may be unreachable via `apt`; Docker/Postgres/Redis packages can be unavailable. Use **SQLite + DB-session fallback** for verification when Compose cannot run.

---

## 1. Ports

| Service | Host port | Container / process |
| --- | --- | --- |
| Frontend (Next.js) | **3847** | Next dev/start |
| Backend (FastAPI) | **8847** | Uvicorn |
| PostgreSQL | 5432 | `postgres:16-alpine` |
| Redis | 6379 | `redis:7-alpine` |

---

## 2. Prerequisites (Windows)

1. [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) with WSL2 backend  
2. Git  
3. Optional host tooling: Node.js 22/24 LTS, Python 3.12+ (for running outside Compose)  
4. PowerShell 7+ recommended for `scripts/*.ps1`

---

## 3. Environment files

Copy `.env.example` → `.env` at repo root (and/or `backend/.env` as implemented).

Minimum variables:

```text
ENVIRONMENT=development
JWT_SECRET=replace-with-long-random-string
DATABASE_URL=postgresql+asyncpg://ioi:ioi@postgres:5432/indian_options
REDIS_URL=redis://redis:6379/0
CORS_ORIGINS=http://localhost:3847
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=14
SEED_ADMIN_EMAIL=admin@localhost.local
SEED_ADMIN_PASSWORD=ChangeMeAdmin!234
```

**Agent / no-Compose fallback:**

```text
DATABASE_URL=sqlite+aiosqlite:///./dev.db
REDIS_URL=
SESSION_BACKEND=database
```

---

## 4. Docker Compose (preferred local stack)

Expected services in `docker-compose.yml` (or under `infrastructure/docker/`):

| Service | Image / build | Role |
| --- | --- | --- |
| `postgres` | `postgres:16-alpine` | Primary DB |
| `redis` | `redis:7-alpine` | Cache / optional session assist |
| `backend` | Build `backend/` | FastAPI on 8847 |
| `frontend` | Build `frontend/` | Next.js on 3847 |

Typical flow:

```powershell
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.scripts.seed_admin   # if provided
```

Health:

```powershell
curl http://localhost:8847/health
curl http://localhost:3847
```

---

## 5. PowerShell developer scripts

Located in `scripts/` (Windows-first):

| Script | Purpose |
| --- | --- |
| `setup-dev.ps1` | Copy env examples, pull images, install deps, migrate, seed |
| `start-dev.ps1` | Start Compose stack (or local processes) |
| `stop-dev.ps1` | Stop containers / release ports |
| `health-check.ps1` | Probe frontend, backend `/health`, DB/Redis as available |

Example:

```powershell
cd C:\path\to\IndianOptionsIntelligence
.\scripts\setup-dev.ps1
.\scripts\start-dev.ps1
.\scripts\health-check.ps1
```

Linux/macOS equivalents: use `docker compose` directly; Bash wrappers may be added later.

---

## 6. Running without Docker (agent / constrained VM)

When `apt` cannot reach Ubuntu archives and Docker Engine cannot be installed:

1. Create a Python 3.12 venv under `backend/`.  
2. Install requirements from `requirements.txt`.  
3. Set `DATABASE_URL` to SQLite and `SESSION_BACKEND=database`.  
4. Run migrations or `Base.metadata.create_all` for M1 tables.  
5. Start Uvicorn: `uvicorn app.main:app --host 0.0.0.0 --port 8847`.  
6. In `frontend/`: `npm ci` && `npm run dev -- -p 3847`.  

Redis is skipped; sessions rely on the `sessions` table. Provider stubs remain offline.

See `docs/SETUP_REPORT.md` for the agent environment findings.

---

## 7. Database migrations

```bash
cd backend
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

SQLite limitations: some Postgres-specific types (`JSONB`, `TIMESTAMPTZ`) need dialect-tolerant models. Prefer portable SQLAlchemy types for dual-engine support in early milestones.

---

## 8. Frontend production build

```bash
cd frontend
npm ci
npm run build
npm run start -- -p 3847
```

Ensure `NEXT_PUBLIC_API_BASE_URL=http://localhost:8847` (or the public API URL) is set as designed by the app.

---

## 9. Backend production process

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8847 --workers 2
```

Place TLS termination at nginx / cloud load balancer (`infrastructure/nginx`). Never terminate TLS inside Uvicorn alone for public deployments without a reverse proxy.

---

## 10. Health checks & readiness

| Probe | URL | Expect |
| --- | --- | --- |
| Liveness | `GET /health` | 200 |
| Readiness | `GET /api/v1/health/ready` | 200 when DB up |
| Frontend | `GET http://localhost:3847` | 200 |
| Script | `.\scripts\health-check.ps1` | Non-zero exit on failure |

---

## 11. CI sketch

1. Lint / typecheck frontend and backend.  
2. Unit tests with SQLite.  
3. Integration tests with Compose Postgres service when runners have Docker.  
4. Do not require live broker credentials.

---

## 12. Rollback

1. `docker compose down` (preserve volumes unless intentionally wiping).  
2. Restore Postgres volume / backup.  
3. `alembic downgrade -1` only when a downgrade revision exists and is tested.  
4. Redeploy previous image tags.

---

## 13. Checklist before sharing a environment

- [ ] `JWT_SECRET` rotated from example  
- [ ] Admin password changed  
- [ ] `ENVIRONMENT` not left as development with debug open on public hosts  
- [ ] CORS origins locked  
- [ ] Compose ports firewalled appropriately  

See [SECURITY.md](./SECURITY.md) and [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md).
