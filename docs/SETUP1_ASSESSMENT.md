# Setup 1 Assessment — Market Regime Intelligence & Call Generation

**Date:** 2026-11-30 (Asia/Kolkata)  
**Status:** Approved to implement · Stage-gated delivery

---

## 1. Repository assessment (Milestone 1)

| Area | Current state | Reuse plan |
| --- | --- | --- |
| Frontend | Next.js 15, dark shell, login/register/dashboard | Extend AppShell + new pages under `/dashboard/*` |
| Backend | FastAPI modular monolith, JWT cookies, roles | Add modules; keep auth untouched |
| DB | Users/roles/sessions/prefs/audit + Alembic | New tables via `0002_setup1_regime_calls` |
| Market data | `MarketDataProvider` Protocols + mocks | Add Kite adapter (optional) + quality metadata |
| Broker execution | Empty placeholder | **Out of scope** — paper only |
| Strategy/signals | Empty packages | Implement Setup 1 engines here |

**Gaps to close for Setup 1**

1. No candle/OI/VIX/news persistence or quality flags  
2. No regime / trend / zone / PA engines  
3. No call entity with IST audit trail  
4. No strategy config versioning  
5. No monitoring/alerts or backtest parity harness  
6. No Kite credentials on agent — must support **explicit MOCK/FIXTURE** mode (never claim live)

---

## 2. Architecture changes

```
market_data (ingest + quality)
    → indicators / price_action / option_chain / volatility / sentiment / news
        → regime (central decision)
            → strike + strategy + signals (call generation)
                → paper_trading (fill/monitor) + notifications
                    → backtesting (same rule functions)
```

- **Single rule library** shared by live evaluation and backtest (`app/modules/strategy/rules/`).  
- **Immutable call snapshots** + append-only `call_events` for SL/target changes.  
- **No-trade evaluations** stored every cycle when rejected.  
- Providers remain swappable: `mock` | `kite` | (future licensed secondary).

---

## 3. Data dependencies

| Data | Preferred source | Initial integration | Notes |
| --- | --- | --- | --- |
| Live quotes / ticks | Authorized feed | **Zerodha Kite Connect** when `KITE_API_KEY` + `KITE_ACCESS_TOKEN` set | No NSE page scraping |
| Historical candles | Broker/historical API | Kite historical **or** labeled fixtures | Fixtures for unit/replay tests only |
| Option chain / OI | Broker chain API | Kite (when available) else block OI-required strategies | Never fabricate OI/IV/Greeks |
| India VIX | Broker/index feed | Same | Volatility filter only |
| News / announcements | Configured RSS/API list | Stubs + structure; no fabricated headlines | Store pub + retrieval times |
| Global indices | Licensed/public delayed feeds | Structured placeholders until keys provided | Contextual filter only |

**Commercial rights:** Operators must ensure Kite/NSE licensed usage for their account. Platform does not bypass exchange terms.

---

## 4. Implementation sequence (small stages)

| Stage | Deliverable | Exit criteria |
| --- | --- | --- |
| **S1A** | Schema + strategy config + data quality models | Migrations apply; models tested |
| **S1B** | Pure engines: trend, zones, PA, OI/VIX filters, regime | Unit tests on fixtures |
| **S1C** | Call generator + audit trail + no-trade log | Duplicate/cooldown/mandatory-fail tests |
| **S1D** | APIs + data-health + paper monitor hooks | Integration tests |
| **S1E** | UI screens (10 priority) | Manual + API-backed smoke |
| **S1F** | Backtest harness reusing same rules | Parity test on fixture session |

This delivery implements **S1A–S1E** fully and **S1F** as a working harness with fixture replay (not full multi-year broker history without credentials).

---

## 5. Risks

| Risk | Mitigation |
| --- | --- |
| No live Kite keys on agent | Explicit `data_source=mock|fixture|kite`; UI shows DATA UNAVAILABLE / MOCK |
| Fabrication temptation | Engines refuse call if mandatory data missing/stale |
| Repainting | PA confirmation on **completed** candles only (default) |
| Regime flip-flop | Hysteresis / min dwell in config |
| Backtest vs live drift | Shared rule functions; parity tests |
| NSE scraping | **Forbidden** by policy |
| Dependency upgrades | None unless required; `kiteconnect` added only as optional extra |

---

## 6. Non-goals (this setup)

- Live order placement  
- Unrelated strategies beyond regime/options call Setup 1  
- Guaranteed “high confidence” claims without statistical calibration (quality score optional / uncalibrated flagged)
