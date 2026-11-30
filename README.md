# IndianOptionsIntelligence

Modular monolith for **Indian index options intelligence** — focused on **NIFTY 50**, **BANK NIFTY**, and **SENSEX**. Auth shell, Setup 1 regime/call engine, paper monitoring, and a **TradingView temporary market check** (official widgets + snapshot/webhook intake). Paper trading only — **no live order placement**. Default data mode is TradingView (not Kite); OI/VIX are not supplied by TV widgets so many evaluations correctly choose **NO TRADE**.

| Layer | Stack | Port |
| --- | --- | --- |
| Frontend | Next.js 15, React, TypeScript, Tailwind | **3847** |
| Backend | FastAPI, SQLAlchemy 2, Pydantic v2, Alembic | **8847** |
| Data | PostgreSQL 16 + Redis 7 (Docker Compose) | 5432 / 6379 |
| Fallback | SQLite + DB sessions (agent / no Compose) | — |

**Target DX:** Windows + Docker Desktop + Cursor Pro, with PowerShell scripts under `scripts/`.

**Default local admin (dev only):** `admin@example.com` / `ChangeMeAdmin!234`

---

## Quick start (Windows + Docker)

```powershell
git clone <repo-url> IndianOptionsIntelligence
cd IndianOptionsIntelligence
copy .env.example .env   # when present — set JWT_SECRET
.\scripts\setup-dev.ps1
.\scripts\start-dev.ps1
.\scripts\health-check.ps1
```

- App UI: http://localhost:3847  
- API docs: http://localhost:8847/docs  
- Health: http://localhost:8847/health  

Without Docker (agent / constrained hosts), see [DEPLOYMENT.md](./DEPLOYMENT.md) §6 and `docs/SETUP_REPORT.md`.

---

## What Milestone 1 includes

- Register / login / logout with JWT access + refresh **httpOnly cookies**  
- Roles: `admin`, `user`  
- Persistence: users, roles, sessions, preferences, audit logs  
- Dashboard shell + admin shell  
- Health / readiness  
- Stubs for market data, option chain, historical, instrument master, and broker adapters  

## What it does **not** include yet

- Live broker execution  
- Paper trading runtime  
- Real vendor API calls (no invented endpoints)  
- Strategy/signal engines in production mode  

---

## Documentation index

| Document | Contents |
| --- | --- |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Modular monolith, 20 modules, M1 vs future |
| [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) | M1 tables + reserved future schema |
| [API_DOCUMENTATION.md](./API_DOCUMENTATION.md) | HTTP API for auth, admin, health, stubs |
| [MARKET_DATA_INTEGRATIONS.md](./MARKET_DATA_INTEGRATIONS.md) | Provider Protocols (no fake broker URLs) |
| [STRATEGY_ENGINE.md](./STRATEGY_ENGINE.md) | Future strategy/signal pipeline design |
| [SECURITY.md](./SECURITY.md) | Cookies, hashing, secrets, audit rules |
| [DEPLOYMENT.md](./DEPLOYMENT.md) | Compose, PowerShell, SQLite fallback |
| [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) | Milestone sequence |
| [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md) | Live M1 checklist |
| [TECHNICAL_DECISIONS.md](./TECHNICAL_DECISIONS.md) | ADRs |
| [KNOWN_ISSUES.md](./KNOWN_ISSUES.md) | Apt/Docker agent limits, Next upgrade notes |
| [CHANGELOG.md](./CHANGELOG.md) | Unreleased / 0.1.0 |
| [docs/SETUP_REPORT.md](./docs/SETUP_REPORT.md) | Agent environment inspection |

---

## Repository layout

```
backend/app/modules/   # auth, market_data, broker, … (20 contexts)
frontend/              # Next.js App Router
infrastructure/        # Docker, nginx
scripts/               # setup-dev / start-dev / stop-dev / health-check
tests/                 # integration + e2e
docs/                  # setup reports
```

---

## Development principles

1. **Modular monolith** — clear packages, one deployable API.  
2. **Provider-independent adapters** — Protocols first; concrete vendors later.  
3. **Paper before live** — execution module stays gated.  
4. **Audit early** — security-relevant actions are logged.  

---

## License

Proprietary / TBD — add a `LICENSE` file before public distribution.
