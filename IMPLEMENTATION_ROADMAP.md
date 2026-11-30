# Implementation Roadmap — IndianOptionsIntelligence

Roadmap is organized by **milestones and technical dependencies**, not calendar estimates. Each milestone should leave the modular monolith deployable with Compose on Windows.

---

## Milestone 0 — Scaffold (complete / in progress)

- Repository layout: `backend/`, `frontend/`, `infrastructure/`, `scripts/`, `tests/`, `docs/`  
- Module directories for all 20 bounded contexts  
- Next.js 15 + Tailwind app shell  
- Documentation set at repo root  

**Exit criteria:** Docs and empty module tree exist; frontend boots on port 3847.

---

## Milestone 1 — Auth & platform shell (**current**)

### Backend

- FastAPI app with settings, CORS, structured logging  
- SQLAlchemy 2 models: users, roles, sessions, preferences, audit_logs  
- Alembic migrations (Postgres); SQLite create path for agent  
- Auth: register, login, logout, refresh, me  
- JWT access + refresh httpOnly cookies  
- Roles `admin` / `user`; seed `admin@localhost.local`  
- Admin APIs: list users, patch user, revoke sessions, audit query, system summary  
- Health + readiness  
- Provider Protocols + stub implementations (market, chain, historical, instruments, broker)  

### Frontend

- Login / register pages  
- Authenticated dashboard shell  
- Admin shell (users / audit / health)  
- Cookie-based API client to `:8847`  

### Ops

- `docker-compose.yml` with Postgres + Redis + backend + frontend  
- PowerShell: `setup-dev`, `start-dev`, `stop-dev`, `health-check`  
- Agent fallback documented (SQLite, no Redis)  

**Exit criteria:** Full auth round-trip; admin can list users and audit; health green; stubs report `configured: false`; no live broker calls.

---

## Milestone 2 — Instrument master & market ingestion foundation

- Persist instruments / expiries for NIFTY, BANKNIFTY, SENSEX  
- First **real** adapter behind Protocols (chosen vendor documented at implementation)  
- Redis quote cache  
- Admin provider status shows live health when configured  
- Background refresh job for instrument master  

**Depends on:** M1 auth (protect admin credential entry), Protocols from M1.

---

## Milestone 3 — Option chain & volatility context

- Option chain snapshots persisted  
- India VIX ingestion (via market provider or dedicated feed)  
- Basic chain explorer UI (authenticated)  
- IV rank/percentile scaffolding  

**Depends on:** M2 instruments + quotes.

---

## Milestone 4 — Indicators, price action, strike selection, strategy builder

- Indicator engine on historical bars  
- Price-action helpers  
- Strike selection rules against chain snapshots  
- Strategy definition CRUD + validation  
- No auto trading yet  

**Depends on:** M2–M3 data.

---

## Milestone 5 — Signals, risk gates, notifications, backtesting MVP

- Signal evaluation loop (scheduled)  
- Risk limits per user/global  
- In-app notifications  
- Backtest runner (EOD first)  

**Depends on:** M4 strategies + historical provider.

---

## Milestone 6 — Paper trading

- Virtual accounts, orders, fills, PnL  
- Optional auto-execute paper from signals  
- Parity of order shapes with future broker adapter  

**Depends on:** M5 signals + risk. **Still no live money.**

---

## Milestone 7+ — Gated live execution

- Trading credential vault  
- Live order adapter behind feature flag  
- Dual confirmation UX  
- Enhanced audit + kill switch  
- Load / chaos testing of order path  

**Depends on:** Proven paper trading; explicit product go-ahead.

---

## Cross-cutting work (any milestone)

| Track | Items |
| --- | --- |
| Quality | Unit + integration + e2e; CI with Compose when available |
| Security | Rate limits, secret rotation, npm/pip audit |
| UX | Dashboard widgets as data modules come online |
| Docs | Keep CHANGELOG + IMPLEMENTATION_STATUS updated each milestone |

---

## Explicit non-goals (until stated otherwise)

- Microservices split  
- Mobile native apps  
- Equities-first product (indices first)  
- Inventing undocumented broker HTTP APIs  
- Live execution in M1–M6  

See [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md) for the live checklist and [STRATEGY_ENGINE.md](./STRATEGY_ENGINE.md) for engine design.
