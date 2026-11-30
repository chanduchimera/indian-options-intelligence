# Architecture — IndianOptionsIntelligence

**Style:** Modular monolith (single deployable backend + Next.js frontend)  
**Milestone focus:** Milestone 1 — authentication, session shell, health, provider stubs  
**Not in scope for M1:** Live order execution, paper trading, signals, strategy runtime

---

## 1. System overview

IndianOptionsIntelligence is an options-intelligence platform aimed at Indian index derivatives (**NIFTY 50**, **BANK NIFTY**, **SENSEX**). The backend is a **modular monolith**: one FastAPI process, one PostgreSQL database (SQLite fallback for agent/CI without Compose), one Redis instance for cache/session support, and clear internal module boundaries. Modules communicate through in-process service APIs and shared domain schemas—not network RPC.

```
┌─────────────────────────────────────────────────────────────┐
│  Next.js 15 (port 3847)                                     │
│  Auth UI · Dashboard shell · Admin stubs                    │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP / cookies (JWT)
┌──────────────────────────▼──────────────────────────────────┐
│  FastAPI (port 8847)                                        │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────────────┐  │
│  │ Auth     │ │ Admin    │ │ Audit    │ │ Provider stubs │  │
│  │ Users    │ │ Health   │ │ Prefs    │ │ (market/broker)│  │
│  └──────────┘ └──────────┘ └──────────┘ └────────────────┘  │
│  Future modules: indicators → signals → risk → paper/exec   │
└──────────────┬───────────────────────────────┬──────────────┘
               │                               │
        ┌──────▼──────┐                 ┌──────▼──────┐
        │ PostgreSQL  │                 │ Redis       │
        │ (or SQLite) │                 │ (optional)  │
        └─────────────┘                 └─────────────┘
```

| Layer | Stack | Port |
| --- | --- | --- |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS | **3847** |
| Backend API | FastAPI, SQLAlchemy 2, Pydantic v2, Alembic | **8847** |
| Database | PostgreSQL 16 (Compose) / SQLite (agent fallback) | 5432 (Compose) |
| Cache | Redis 7 (Compose); DB-session fallback when Redis absent | 6379 (Compose) |

---

## 2. Design principles

1. **Modular monolith first** — Extract services only when a module’s scale, team, or failure domain demands it.
2. **Provider-independent adapters** — Market data and broker access go through Python `Protocol` / ABC interfaces. Milestone 1 ships stubs only; no invented broker endpoints.
3. **Auth before alpha** — JWT access + refresh in httpOnly cookies; roles `admin` / `user`; audit trail for security-relevant actions.
4. **Paper before live** — Paper trading precedes any live execution module. Live execution remains a gated future module.
5. **Index focus** — Domain models and instrument master prioritize NIFTY 50, BANK NIFTY, and SENSEX option chains.

---

## 3. Repository layout

```
IndianOptionsIntelligence/
├── backend/
│   ├── app/
│   │   ├── api/              # HTTP routers / dependency wiring
│   │   ├── core/             # settings, security, logging
│   │   ├── db/               # engine, session, base
│   │   ├── schemas/          # shared Pydantic models
│   │   ├── services/         # cross-module application services
│   │   └── modules/          # bounded contexts (see §4)
│   ├── alembic/
│   └── tests/
├── frontend/                 # Next.js App Router
├── database/                 # seed SQL / reference DDL notes
├── infrastructure/           # Docker, nginx
├── scripts/                  # setup-dev / start-dev / stop-dev / health-check (.ps1)
├── tests/                    # integration + e2e
└── docs/                     # setup reports and runbooks
```

---

## 4. Module catalog (20 modules)

Each module lives under `backend/app/modules/<name>/`. **M1** = implemented or stubbed in Milestone 1. **Future** = interface/placeholder only until a later milestone.

### 4.1 Auth — **M1**

| | |
| --- | --- |
| **Responsibility** | Register, login, logout; issue/rotate JWT access + refresh tokens in httpOnly cookies; password hashing; role claims (`admin`, `user`); session lifecycle. |
| **Depends on** | Users (identity store), Audit (login/logout events), core security helpers, Redis or DB-backed session store. |
| **Consumed by** | Every authenticated API route; frontend auth pages; Admin. |

### 4.2 Market data ingestion — **M1 stub / Future runtime**

| | |
| --- | --- |
| **Responsibility** | Ingest quotes, candles, and ticks for focus indices via `MarketDataProvider` / `HistoricalDataProvider`. Normalize to internal bar/quote models; publish to Redis cache and persistence. |
| **Depends on** | Instrument master; provider adapters; Redis (cache); Audit (provider failures). |
| **Consumed by** | Indicators, Price action, Option-chain enrichment, Volatility, Signals, Backtesting, Paper trading. |
| **M1** | Protocol stubs + health-aware “not configured” responses only. |

### 4.3 Broker adapters — **M1 stub / Future runtime**

| | |
| --- | --- |
| **Responsibility** | Provider-independent broker façade: account/session, order placement (future), positions (future). Concrete adapters implement shared ABCs without leaking vendor types into domain modules. |
| **Depends on** | Instrument master (symbol mapping); Auth (credential vault hooks, future); Audit. |
| **Consumed by** | Paper trading (simulated fills may still use quote providers); Future execution. |
| **M1** | Interface stubs only—no live API credentials or invented endpoints. |

### 4.4 Instrument master — **M1 stub / Future runtime**

| | |
| --- | --- |
| **Responsibility** | Canonical catalog of underlyings, expiries, strikes, lot sizes, tick sizes for NIFTY 50, BANK NIFTY, SENSEX (and extensible equities later). Sync via `InstrumentMasterProvider`. |
| **Depends on** | Broker/market providers for refresh; Audit. |
| **Consumed by** | Market data, Option-chain, Strike selection, Strategy builder, Execution. |
| **M1** | Schema + stub provider returning empty/static placeholders. |

### 4.5 Technical indicators — **Future**

| | |
| --- | --- |
| **Responsibility** | Compute RSI, EMA/SMA, MACD, ATR, Bollinger, VWAP, and custom indicator series from OHLC. |
| **Depends on** | Market data ingestion; Instrument master. |
| **Consumed by** | Price action (context), Strategy builder, Signal generation, Backtesting. |

### 4.6 Price action — **Future**

| | |
| --- | --- |
| **Responsibility** | Structure detection: swing highs/lows, support/resistance, candlestick patterns, breakout/breakdown context for indices. |
| **Depends on** | Market data; Technical indicators (optional confluence). |
| **Consumed by** | Strategy builder; Signal generation; Strike selection (bias). |

### 4.7 Option-chain — **M1 stub / Future runtime**

| | |
| --- | --- |
| **Responsibility** | Fetch and normalize option chains (CE/PE, OI, IV, greeks when available) via `OptionChainProvider`. Snapshot storage for analysis. |
| **Depends on** | Instrument master; Market data (spot); provider adapters. |
| **Consumed by** | Strike selection; Volatility; Strategy builder; Risk; Paper trading. |
| **M1** | Protocol stub only. |

### 4.8 Volatility / India VIX — **Future**

| | |
| --- | --- |
| **Responsibility** | Track India VIX and implied volatility surfaces; regime classification (low/normal/elevated); IV rank/percentile. |
| **Depends on** | Market data; Option-chain. |
| **Consumed by** | Strategy builder; Signal generation; Risk; Strike selection. |

### 4.9 Global sentiment — **Future**

| | |
| --- | --- |
| **Responsibility** | Aggregate non-Indian risk cues (e.g. US futures, DXY, crude) as optional context features—not trading signals by themselves. |
| **Depends on** | Market data providers (external feeds); News (optional). |
| **Consumed by** | Signal generation; Strategy builder (filters). |

### 4.10 News — **Future**

| | |
| --- | --- |
| **Responsibility** | Ingest and tag market-relevant headlines (RBI, FII/DII, corporate events affecting indices). Deduplicate and attach to instruments/dates. |
| **Depends on** | External news sources (future adapters); Instrument master. |
| **Consumed by** | Global sentiment; Notifications; Admin content review. |

### 4.11 Strike selection — **Future**

| | |
| --- | --- |
| **Responsibility** | Rank strikes by delta, premium, OI, distance from spot, and strategy template constraints. |
| **Depends on** | Option-chain; Instrument master; Volatility; Price action (bias). |
| **Consumed by** | Strategy builder; Signal generation; Paper trading. |

### 4.12 Strategy builder — **Future**

| | |
| --- | --- |
| **Responsibility** | Compose multi-leg option strategies (straddle, strangle, iron condor, directional debit/credit spreads, etc.) with defined entry/exit rules. |
| **Depends on** | Strike selection; Indicators; Price action; Volatility; Risk (constraints). |
| **Consumed by** | Signal generation; Backtesting; Paper trading. |

### 4.13 Signal generation — **Future**

| | |
| --- | --- |
| **Responsibility** | Evaluate strategy rules against live/recent market state; emit actionable signals with confidence metadata. |
| **Depends on** | Strategy builder; Indicators; Option-chain; Volatility; Sentiment; Risk. |
| **Consumed by** | Notifications; Paper trading; Admin monitoring. |

### 4.14 Risk — **Future**

| | |
| --- | --- |
| **Responsibility** | Position sizing, max loss per trade/day, portfolio exposure caps, margin estimates, kill-switch hooks. |
| **Depends on** | Instrument master; Option-chain; Paper trading / Execution positions. |
| **Consumed by** | Signal generation (gate); Paper trading; Future execution. |

### 4.15 Backtesting — **Future**

| | |
| --- | --- |
| **Responsibility** | Replay historical chains/bars against strategy definitions; produce PnL, drawdown, win-rate reports. |
| **Depends on** | HistoricalDataProvider; Strategy builder; Risk; Instrument master. |
| **Consumed by** | Admin analytics; Strategy promotion workflows. |

### 4.16 Paper trading — **Future (post-M1)**

| | |
| --- | --- |
| **Responsibility** | Simulated order book fills using live or delayed quotes; virtual portfolio, fills, and PnL. **No live money.** |
| **Depends on** | Market data / Option-chain; Risk; Strategy/Signals; Broker adapter abstractions (for order shape parity). |
| **Consumed by** | Notifications; Admin; Future execution (parity testing). |

### 4.17 Notifications — **Future**

| | |
| --- | --- |
| **Responsibility** | Deliver signal alerts, risk breaches, system health events via in-app and (later) email/push channels. |
| **Depends on** | Auth/Users (preferences); Signals; Risk; Audit. |
| **Consumed by** | Frontend notification center; Admin broadcast. |

### 4.18 Admin — **M1 (shell)**

| | |
| --- | --- |
| **Responsibility** | Admin-only views and APIs: user listing, role assignment, session revoke, system health summary, audit log query. |
| **Depends on** | Auth; Users; Audit; Health. |
| **Consumed by** | Frontend admin routes. |

### 4.19 Future execution — **Future (gated)**

| | |
| --- | --- |
| **Responsibility** | Live order routing through broker adapters with dual confirmation, risk gates, and full audit. Disabled until paper trading maturity and explicit configuration. |
| **Depends on** | Broker adapters; Risk; Instrument master; Audit; Auth (elevated consent). |
| **Consumed by** | Live trading UI (not scheduled). |
| **Policy** | **Not enabled in Milestone 1 or early milestones.** |

### 4.20 Audit logging — **M1**

| | |
| --- | --- |
| **Responsibility** | Append-only security and domain audit events: auth outcomes, admin mutations, preference changes, (future) order lifecycle. |
| **Depends on** | DB persistence; request context (user id, IP, user-agent). |
| **Consumed by** | Admin; Compliance review; debugging. |

---

## 5. Milestone 1 module matrix

| # | Module | M1 status |
| --- | --- | --- |
| 1 | Auth | **Implemented** |
| 2 | Market data ingestion | Interface stub |
| 3 | Broker adapters | Interface stub |
| 4 | Instrument master | Interface stub + schema hooks |
| 5 | Technical indicators | Future |
| 6 | Price action | Future |
| 7 | Option-chain | Interface stub |
| 8 | Volatility / India VIX | Future |
| 9 | Global sentiment | Future |
| 10 | News | Future |
| 11 | Strike selection | Future |
| 12 | Strategy builder | Future |
| 13 | Signal generation | Future |
| 14 | Risk | Future |
| 15 | Backtesting | Future |
| 16 | Paper trading | Future |
| 17 | Notifications | Future |
| 18 | Admin | **Dashboard / API shell** |
| 19 | Future execution | Future (disabled) |
| 20 | Audit logging | **Implemented** |

Supporting M1 surfaces outside the numbered modules: **Users / roles / sessions / preferences**, **Health** (`/health`), and the **frontend dashboard shell**.

---

## 6. Request flow (M1)

1. Browser hits Next.js on `:3847`.
2. Login/register forms POST to FastAPI `:8847` under `/api/v1/auth/*`.
3. Backend sets httpOnly cookies for access + refresh JWTs; creates a session row; writes audit event.
4. Subsequent API calls include cookies; FastAPI dependencies resolve current user + role.
5. Dashboard routes require authenticated session; admin routes require `admin` role.
6. Provider endpoints return stub payloads or `501`/`503` with clear “not configured” messaging.

---

## 7. Cross-cutting concerns

| Concern | Approach |
| --- | --- |
| Configuration | Pydantic Settings from env (`.env`); no secrets in repo |
| Migrations | Alembic against PostgreSQL; SQLite create-all / light migrations for agent fallback |
| Observability | Structured logs; `/health` liveness; readiness checks for DB (and Redis when present) |
| CORS | Explicit allowlist for `http://localhost:3847` (and configured origins) |
| Testing | `backend/tests` unit; `tests/integration` API; `tests/e2e` browser flows when available |

---

## 8. What this architecture deliberately avoids

- Microservices and message-bus sprawl before product-market fit  
- Live broker order placement in early milestones  
- Hard-coding a single broker’s API shapes into domain modules  
- Coupling the frontend to vendor-specific market data schemas  

See also: [TECHNICAL_DECISIONS.md](./TECHNICAL_DECISIONS.md), [STRATEGY_ENGINE.md](./STRATEGY_ENGINE.md), [MARKET_DATA_INTEGRATIONS.md](./MARKET_DATA_INTEGRATIONS.md).
