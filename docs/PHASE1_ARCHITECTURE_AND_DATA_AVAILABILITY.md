# Phase 1 — Architecture & Data Availability Report

**Project:** IndianOptionsIntelligence — High-Accuracy Intraday Index Options Signal Engine  
**Date:** 2026-12-01 (Asia/Kolkata)  
**Scope:** Phase 1 audit only. No strategy overwrite. No paid data purchase. Paper trading only.  
**Backup location:** `backups/phase1_20261201/` (strategy, signals, price_action, backtesting, indicators, context_builder, frontend server)

---

## 1. Executive verdict

| Question | Answer |
| --- | --- |
| Can we run a scientifically valid ORB+VWAP+OI+premium backtest today? | **No** — missing historical options OHLCV, strike-wise OI time series, and licensed intraday futures history |
| What exists today? | Auth shell, Setup 1 regime/call engine (rule-based), paper monitor, fixture backtest harness, live Yahoo index/VIX quotes, TradingView widgets/snapshots, editable OI pack, dashboard |
| What must be acquired/approved next? | Licensed historical index+futures+options+OI dataset (or Kite historical + chain when credentials approved) before Phase 4–9 claims |
| Immediate next phase | Phase 2 research catalog + proposed free/paid source matrix — **awaiting your approval to proceed** |

---

## 2. Existing project inspection

### 2.1 Stack

| Layer | Location | Role |
| --- | --- | --- |
| Frontend (published app) | `frontend/` Next.js | Dashboard + same-origin API routes for auth/calls/live quotes |
| Backend (local FastAPI) | `backend/` | Setup 1 engines, fixture backtest, TradingView intake, paper monitor |
| DB | SQLite (agent) / Postgres (Compose) | Users, sessions, Setup 1 calls/audit |
| Live app | `https://indian-options-intelligence.apps.grok.bot` | Public paper demo |

### 2.2 Strategy / signal modules present (preserved)

| Module | Path | What it does today |
| --- | --- | --- |
| Setup 1 params | `backend/app/modules/strategy/params.py` | EMA/ADX/ATR, OI/VIX gates, RR, quality thresholds |
| Regime | `backend/app/modules/strategy/regime.py` | Trend + PA + OI + VIX → regime + eligible strategies |
| Trend | `backend/app/modules/strategy/trend.py` | Multi-TF EMA/ADX classification |
| Zones | `backend/app/modules/strategy/zones.py` | Demand/supply from completed candles |
| Indicators | `backend/app/modules/indicators/engine.py` | EMA, ADX, ATR, VWAP helpers |
| Price action | `backend/app/modules/price_action/engine.py` | Engulfing, pin, breakout-retest, VWAP reclaim/reject |
| Call engine | `backend/app/modules/signals/call_engine.py` | Mandatory conditions → CE/PE or NO TRADE + audit |
| Context builder | `backend/app/modules/market_data/context_builder.py` | Fixture / live-paper / TradingView contexts |
| Paper monitor | `backend/app/modules/paper_trading/monitor.py` | Fill / trail / SL / target on paper marks |
| Backtest harness | `backend/app/modules/backtesting/harness.py` | **Fixture replay only** — same `evaluate_setup1` |
| Frontend live path | `frontend/src/lib/server/setup1.ts` + `liveQuotes.ts` | Yahoo spot/VIX + pack OI → selective calls + analysis tab |

**Not present:** Pine Script v6 files, CPR engine, opening-range engine, pre-market/GIFT engine, strike selector with real chain, news/sentiment adapters, walk-forward historical options backtester.

### 2.3 Provider interfaces (stubs)

`backend/app/modules/market_data/providers.py` defines Protocols only:

- `MarketDataProvider`
- `OptionChainProvider`
- `HistoricalDataProvider`
- `InstrumentMasterProvider`

`broker/`, `option_chain/`, `strike/`, `volatility/`, `news/`, `sentiment/` packages are scaffold stubs.

### 2.4 MCP / skills / libraries available in this environment

| Capability | Status |
| --- | --- |
| Cursor Cloud MCP | Run info, publish-app, secrets, network (egress allow-all) |
| Cursor Origin / GitHub MCP | Code search only — not market data |
| Broker MCP (Kite etc.) | **None installed** |
| Python libs | FastAPI, SQLAlchemy, httpx, pytest — **no** pandas/numpy/ta-lib/vectorbt yet |
| Node libs | Next.js, jose, bcryptjs |
| Market APIs wired | Yahoo Finance chart meta (spot + India VIX); TradingView embed + webhook/snapshot; Kite env keys optional but unused |

---

## 3. Backtesting engine — assumptions & limits

Current harness (`backtesting/harness.py`):

1. Builds **synthetic fixture candles**, not historical bars.
2. Calls the **same** `evaluate_setup1` as “live”.
3. Simulates a **winning mark path** to target for P&L sample.
4. Explicitly **does not** apply brokerage, STT, GST, slippage, or bid/ask.
5. Explicitly **not** option-contract PnL.

**Therefore:** any win rate / profit factor from the current harness must **not** be used as evidence for ORB+VWAP+OI option profitability.

---

## 4. Data availability matrix (research — no purchase)

### 4.A NSE — NIFTY / BANKNIFTY

| Dataset | Currently in project | Typical authorised paths | Historical depth (typical) | Intraday | Cost / license notes | Gap for Phase 9 |
| --- | --- | --- | --- | --- | --- | --- |
| Index OHLCV | Live LTP via Yahoo (`^NSEI`, `^NSEBANK`); fixtures | NSE data vendors, Kite historical, TrueData/Global Datafeeds, etc. | Vendor-dependent (months–years) | 1m+ | Licensed; Yahoo is delayed unofficial retail — **not** a substitute for licensed research | Need continuous 1m/5m/15m history |
| Futures OHLCV | Absent | Same as above | Same | 1m+ | Licensed | Missing entirely |
| Options contract OHLCV | Absent (premium = heuristic 1% of spot) | Exchange-approved vendors / broker historical | Often limited / expensive | 1m | Licensed; contract continuity hard | **Critical gap** |
| Strike-wise OI / ΔOI | Editable pack only | NSE FO vendors, broker APIs (snapshot), some paid history | Sparse for long history | Snapshot / EOD / intraday vendor | Licensed | **Critical gap** |
| Options volume | Absent | Same | Same | Same | Licensed | Missing |
| Bid/ask / spread | Absent | Live broker WS / L2 vendors | Live mostly | Tick | Licensed | Missing |
| IV / Greeks | Absent | Broker chain / vendors | Snapshot | Snapshot | Licensed | Missing |
| India VIX | Live via Yahoo `^INDIAVIX` | Official / vendor | Good EOD; intraday vendor | Varies | Licensed preferred | Need historical series for regimes |
| Pre-open / close | Absent | NSE pre-open APIs / vendors | Limited | Session | Licensed | Missing |

**Policy already in repo:** no NSE HTML scraping.

### 4.B BSE — SENSEX

| Dataset | Currently in project | Gap |
| --- | --- | --- |
| Index LTP | Yahoo `^BSESN` live | Need licensed historical intraday |
| Sensex F&O OHLCV / OI | Absent | Critical for Sensex options validation |
| Expiry calendars | Absent | Required for strike engine |

### 4.C Global markets

| Series | Currently | Notes |
| --- | --- | --- |
| GIFT Nifty | Absent | Needed for pre-market; vendor/broker |
| US indices (SPX/NDX/DJI) | Absent | Yahoo possible for research proxies; license caution |
| Asia / USDINR / Crude / yields | Absent | Same |
| Event calendar | Absent | Manual / calendar APIs |

### 4.D News & sentiment

| Source | Currently | Notes |
| --- | --- | --- |
| Exchange announcements | Absent | Prefer official RSS/APIs |
| RBI / macro | Absent | Manual calendar + approved feeds |
| Headlines in UI | Synthetic paper notes | Not a news wire |

### 4.E What we can use **now** without purchase

| Source | Use | Limitation |
| --- | --- | --- |
| Yahoo Finance chart API | Spot + VIX for **paper** signals / regime context | Delayed; licensing/ToS limits; **no** options chain/OI |
| TradingView official widgets + alert webhooks | Visual check + manual/alert last price | Not historical; webhooks need public HTTPS |
| Fixture/synth candles | Unit tests / rule parity | Not scientific backtest |
| Paper OI pack | Gate testing | Not exchange OI |

**Do not purchase** TrueData / GDFL / NSE products / Kite paid plans until you approve.

---

## 5. Candidate architecture (for later phases — design only)

Preserve Setup 1; **add** parallel modules under new packages (do not overwrite):

```
ingestion/
  yahoo_spot.py          # already: liveQuotes.ts / optional Python port
  kite_adapter.py        # gated on credentials
  historical_store.py    # parquet/DB once data approved
premarket/
  session_levels.py      # PDH/PDL/POC/gap
  gift_nifty.py
regime/
  setup1_regime.py       # existing — wrap, don’t replace
  orb_regime.py          # new
levels/
  cpr.py                 # TC/BC/PIVOT/R1–R3/S1–S3
  opening_range.py
  vwap.py                # extend indicators
oi/
  pack_adapter.py        # existing pack
  chain_adapter.py       # when licensed
patterns/
  research_harness.py    # Phase 6 metrics
  setup1_pa.py           # existing engine reused
strategy/
  orb_vwap_oi.py         # Candidate A/B — new file
  alternatives/          # mean-reversion etc.
strike/
  selector.py            # requires real chain
risk/
  rr_gate.py             # enforce ≥1:3, session limits
backtesting/
  fixture_harness.py     # existing — keep
  historical_runner.py   # chronological 60/20/20 + costs
  costs_india.py         # brokerage/STT/GST/slippage
signals/
  audit_schema.py        # Phase 11 payload
pine/
  orb_vwap_overlay.pine  # chart validation only
```

**Decision pipeline (target):**

1. Previous session + pre-open → context  
2. Regime (WAIT if UNCERTAIN / EVENT RISK)  
3. Levels (CPR, OR, VWAP, S/R, OI zones when available)  
4. Candidate setup gates (ORB + VWAP retest + volume + OI + PA)  
5. Strike selection from **real** chain or WAIT  
6. Risk (≥1:3, liquidity, spread) or WAIT  
7. Signal with IST timestamp + full audit  
8. Paper monitor → Call Analysis (already started)

---

## 6. Gap analysis vs your Phase 3–11 requirements

| Requirement | Status |
| --- | --- |
| Common core setup research (ORB+VWAP+OI+PA) | **Not started** — Phase 4 |
| CPR / OR / PDH-PDL engine | Missing |
| Pre-market / GIFT / news | Missing |
| Pattern occurrence stats by regime/TOD | Missing historical dataset |
| Real option strike/premium selection | Missing — current premium is heuristic |
| Cost-aware walk-forward options backtest | Missing |
| Pine Script v6 | Missing |
| Selective WAIT when data stale | Partially present (VIX gate, NO TRADE) |
| Immutable reason + IST + analysis tab | Present in frontend paper path |

---

## 7. Risks if we skip data work

1. Presenting Yahoo/fixture results as “validated 1:3 options edge” would be **false**.  
2. OI confirmation without historical OI cannot be measured.  
3. Index breakout ≠ option premium behaviour (IV crush, spread, theta).  
4. Overfitting Training-only fixtures will fail OOS.

---

## 8. Recommended sequence (per your Phase 13)

| Step | Action | Gate |
| --- | --- | --- |
| **1 (this doc)** | Audit + backup + architecture | Done — awaiting your OK |
| **2** | Phase 2: detailed source comparison + shortlist free vs paid | Approve data budget / Kite keys |
| **3** | Build reproducible dataset + methodology (no fake fills) | Approve schema |
| **4** | Run real backtests; present comparison table | **You approve strategy** |
| **5** | Implement signal engine + Pine overlays + dashboard | After approval |

---

## 9. Decisions needed from you before Phase 2 implementation

1. **Historical data path:**  
   - (A) Zerodha Kite historical + instruments (you provide API key/token via secrets), or  
   - (B) Approve a paid vendor shortlist for quote, or  
   - (C) Research-only on free delayed Yahoo **index** bars (explicitly **not** options proof).  
2. Confirm: keep existing Setup 1 engine intact while adding ORB research modules beside it (**recommended: yes**).  
3. Confirm: paper-only until you separately authorise live execution (**already project policy**).

---

## 10. Backup inventory

```
backups/phase1_20261201/
  strategy/          # params, regime, trend, zones, types
  signals/           # call_engine, service, router
  price_action/      # pattern engine
  backtesting/       # fixture harness
  frontend_server/   # setup1.ts, liveQuotes.ts, auth, store
  context_builder.py
  engine.py          # indicators
```

Existing strategy files were **copied**, not deleted or overwritten.

---

**Phase 1 complete.** Reply with approval to start **Phase 2** (data-source research catalog + methodology draft) and your choice among data paths A/B/C above.
