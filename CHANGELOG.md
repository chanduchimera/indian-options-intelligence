# Changelog

## [0.4.0-phase2-3] — Path A Kite + pre-market/regime research (2026-12-01)

### Added
- `docs/PHASE2_DATA_SOURCES_REPORT.md` — NSE/BSE/global/news source matrix; Kite Path A limits
- `docs/PHASE3_PREMARKET_REGIME_ENGINE.md` — previous session, pre-open, regime policy
- Kite Connect client scaffold (`backend/app/modules/market_data/kite/`) — no live orders
- Research engines: CPR, previous session, pre-market, regime classifier
- APIs: `GET /kite/status`, `GET /research/levels/{index}`, `POST /research/premarket`, `POST /research/regime`
- `scripts/kite_smoke_check.py`; unit tests without network
- Hosted secret bindings requested: `APP_KITE_API_KEY`, `APP_KITE_API_SECRET`, `APP_KITE_ACCESS_TOKEN`

### Notes
- Expired options history **not** available on Kite — option P&L backtests remain blocked until archive/vendor
- Existing Setup 1 strategy modules preserved (Phase 1 backup untouched)

## [0.3.0-phase1] — Intraday signal engine Phase 1 audit (2026-12-01)

### Added
- `docs/PHASE1_ARCHITECTURE_AND_DATA_AVAILABILITY.md` — project audit, data gaps, architecture
- `backups/phase1_20261201/` — snapshot of strategy/signals/PA/backtest/frontend server modules

### Notes
- No strategy overwrite; no paid data purchased; Phase 2 gated on approval

## [0.2.3] — Live paper call generation (2026-11-30)

### Added
- Paper **market pack** (OI, India VIX, scenario, chain flag) with API + editable OI/VIX screen
- `mode=live` default: call-ready context so Setup 1 generates CE/PE calls end-to-end
- Overview + Live Calls **Generate call** flow with instrument/scenario controls

### Changed
- TradingView widgets remain optional price check; OI/VIX no longer block calls in live paper mode
- Fixture bullish/bearish contexts stamped with engulfing PA + zone confluence for reliable CALL parity

## [0.2.2] — TradingView temporary market check (2026-11-30)

### Changed
- Default market data mode is **TradingView** (not Kite) for temporary checks
- Dashboard evaluate/overview defaults to `mode=tradingview`

### Added
- Official TradingView chart widgets (NIFTY / BANKNIFTY / SENSEX) under **TradingView Check**
- Manual snapshot + optional alert webhook intake (`/api/v1/tradingview/*`)
- Setup 1 context builder from TradingView snapshots (OI/VIX stay unavailable → NO TRADE when gates fail)
- Policy: no TradingView or NSE scraping; Kite remains optional later

## [0.2.1] — Paper monitor & fixture backtest (2026-11-30)

### Added
- Paper trading monitor engine and APIs (fill, trail, target/stop, manual exit)
- Append-only call event audit; original reason remains immutable
- Active calls + alerts endpoints
- Fixture backtest report with rule-parity statement
- Monitoring dashboard controls for paper marks


## [0.2.0] — Setup 1 Market Regime Intelligence (2026-11-30)

### Added
- Regime / trend / zone / price-action engines and call generator with mandatory condition gates
- Immutable call reason + condition audit trail; NO TRADE evaluation log; call events
- Setup 1 APIs and dashboard screens
- Fixture/mock market context builder; Kite mode gated on credentials
- Fixture replay backtest harness (rule parity)

### Notes
- Paper trading only; no live orders
- Quality score flagged as uncalibrated
- Full historical option-contract backtest pending authorized historical data

# Changelog — IndianOptionsIntelligence

All notable changes to this project are documented in this file.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning follows SemVer for tagged releases.

---

## [Unreleased]

### Added

- Root documentation set for modular monolith architecture, schema, API, market-data protocols, strategy engine design, security, deployment, roadmap, status, ADRs, known issues, and README.
- Module directory scaffold under `backend/app/modules/` for all twenty bounded contexts.
- Next.js 15 frontend workspace (`frontend/`) targeting port 3847.
- `docs/SETUP_REPORT.md` notes for agent VM apt/Docker limitations and SQLite fallback.

### Changed

- N/A

### Fixed

- N/A

### Security

- Documented JWT httpOnly cookie plan and default admin seed warnings.
- Frontend Next.js dependency band set to ^15.5.7 (patched 15.x line)—re-verify on lockfile updates.

---

## [0.1.0] — Milestone 1 (Auth & platform shell)

> **Release target.** Items below describe the Milestone 1 deliverable set. Check [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md) for what is already merged vs still in progress.

### Added

- FastAPI backend on port **8847** with health and readiness endpoints.
- Authentication: register, login, logout, refresh; JWT **access + refresh** in httpOnly cookies.
- Roles **admin** / **user**; tables for users, roles, sessions, preferences, audit logs.
- Default local admin seed: `admin@example.com` / `ChangeMeAdmin!234` (development only).
- Admin shell APIs: user list/update, session revoke, audit query, system summary.
- Dashboard shell in Next.js (authenticated) + admin UI shell.
- Provider **interface stubs**: `MarketDataProvider`, `OptionChainProvider`, `HistoricalDataProvider`, `InstrumentMasterProvider`, broker façade stub.
- Focus underlying constants: NIFTY 50, BANK NIFTY, SENSEX.
- Docker Compose stack: PostgreSQL 16, Redis 7, backend, frontend.
- PowerShell scripts: `setup-dev.ps1`, `start-dev.ps1`, `stop-dev.ps1`, `health-check.ps1`.
- Agent verification path: SQLite + DB-session fallback when Compose/Docker unavailable.

### Out of scope for 0.1.0

- Live order execution  
- Paper trading runtime  
- Real broker/market HTTP adapters  
- Strategy engine runtime, signals, backtesting  

---

## Versioning notes

| Version | Milestone |
| --- | --- |
| 0.1.x | Auth & platform shell |
| 0.2.x | Instrument master + market ingestion (planned) |
| 0.3.x+ | Chain/volatility → strategies → paper → gated live |

[Unreleased]: https://github.com/local/IndianOptionsIntelligence/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/local/IndianOptionsIntelligence/releases/tag/v0.1.0
