# Phase 2 — Market Data Sources Report (Path A: Zerodha Kite)

**Date:** 2026-12-01 (IST)  
**Decision:** Path **A** — Zerodha Kite Connect as primary authorised feed.  
**Policy:** No exchange website scraping. No paid vendor purchase without separate approval. Paper trading only.

---

## 1. Executive summary

| Need | Kite Connect (paid ₹500/mo) | Sufficient for Phases 4–9? |
| --- | --- | --- |
| Index OHLCV (NIFTY, BANKNIFTY, SENSEX) | Yes — historical candles for live index tokens | **Yes** for index-level ORB/VWAP research |
| Futures OHLCV | Live contract candles; **expired FUT continuous = day only** | Partial |
| Options contract OHLCV | **Active contracts only**; **no expired options history** | **No** for multi-year option P&L |
| Strike-wise historical OI | OI on historical candles for **active** F&O; not for expired options | **No** for long history |
| Bid/ask / depth | Full quote + WS (paid plan) | Live yes; history no |
| IV / Greeks | Not provided by Kite as first-class history | No |
| India VIX | Via index/instrument if listed | Usually yes as index |
| Pre-open / GIFT / global / news | Not in Kite | Need secondary sources |

**Hard truth for Path A:** Kite alone **cannot** produce a multi-year out-of-sample **options-premium** backtest. Official Zerodha guidance: historical candles for expired options are not available; continuous day candles exist only for expired **futures**.

**What Path A enables immediately**

1. Index + near futures + **live** option chain research and paper signals.  
2. Forward archive: daily instrument dump + active-contract candles/OI so a research dataset grows from today.  
3. Index-level ORB/VWAP/PA validation (clearly labeled as **not** option P&L proof).

**What still needs approval later** for full Phase 9 option-contract validation: TrueData / Global Datafeeds / TejHQ EOD FO (or similar licensed/history vendor). Documented below as optional Path B add-ons — **not purchased**.

---

## 2. A. NSE (NIFTY / BANKNIFTY)

| Dataset | API availability | Historical depth | Intraday resolution | Update frequency | Latency | Cost | Licensing / usage | Gaps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Index OHLCV | Kite historical + quote | Multi-year for indices (vendor archive) | minute … day | On request / WS live | Seconds (REST); near-real-time WS | Incl. in Connect ₹500/mo/key | Zerodha T&Cs; personal/algo use; **no redistribution** of raw feed on public apps without exchange rights | Need correct `instrument_token` from daily instruments CSV |
| Futures OHLCV | Same | Live contract: intraday+; expired: **day continuous only** | minute+ for live | Same | Same | Same | Same | No minute history for expired FUT |
| Options OHLCV | Same | **Active only** | minute+ while live | Same | Same | Same | Same | **Expired options empty** — blocks long option BT |
| Strike OI / ΔOI | Historical `oi=1` on F&O candles; quote OI snapshot | Active contracts | Candle interval | Snapshot / candle | Same | Same | Same | No expired OI series via Kite |
| Options volume | In candles / quote | Active | Candle | Same | Same | Same | Same | Same |
| Bid/ask / depth | `/quote` + WS | Live snapshots only | N/A | On poll / tick | Low on WS | Same | Same | No historical depth |
| IV / Greeks | Not native | — | — | — | — | — | — | Compute offline or vendor |
| India VIX | Index instrument if present | Similar to indices | minute+ | Same | Same | Same | Same | Confirm token daily |
| Pre-open / close auction | Limited via quote session fields; not full auction book | Weak | — | Session | — | — | — | Supplement with official auction stats if needed |

**Official refs:** [Historical candles](https://kite.trade/docs/connect/v3/historical/), [Market quotes & instruments](https://kite.trade/docs/connect/v3/market-quotes/), [Pricing](https://zerodha.com/products/api/) (Connect ₹500/mo includes historical + live WS as of 2025).

---

## 3. B. BSE (SENSEX)

| Dataset | Via Kite | Notes |
| --- | --- | --- |
| SENSEX index | Yes if listed in instruments (BSE) | Resolve token from daily dump (`exchange=BSE`, index name) |
| SENSEX futures / options (BFO) | Yes for **live** BFO contracts | Same expired-options limitation |
| Strike OI / volume | Quote + historical oi on live | Same |
| Expiry / lot / tick | Instruments CSV | Cache daily |

BSE depth and commercial redistribution follow exchange + Zerodha terms; do not scrape bseindia.com.

---

## 4. C. Global markets (pre-market context)

| Source | API | Depth | Resolution | Cost | Use in engine | Licensing note |
| --- | --- | --- | --- | --- | --- | --- |
| GIFT Nifty | Not in Kite; Yahoo/vendor | Varies | Delayed free / paid live | Free delayed / paid | Gap & overnight bias | Yahoo unofficial delayed |
| US close (SPX, NDX, DJI) | Yahoo chart meta / paid | Years EOD | EOD + limited intraday | Free delayed | Alignment score | Same |
| Asian open | Same | EOD | EOD | Free | Context only | Same |
| US yields / USDINR / Crude | Yahoo / FRED / vendors | Years | EOD | Free / paid | Risk flags | Prefer FRED for yields |
| Risk calendar | Manual / economic calendar APIs | — | Event | Free–paid | HIGH VOL / WAIT | Prefer timestamped curated list |

**Engine rule:** global context adjusts confidence and can force WAIT; it never alone fires BUY CALL/PUT.

---

## 5. D. News and sentiment

| Source | API | Timestamps | Cost | Permitted use | Status in repo |
| --- | --- | --- | --- | --- | --- |
| NSE/BSE announcements | Official feeds / licensed news APIs | Yes when licensed | Varies | No scrape of exchange HTML | Stub `news/` module |
| RBI / Gov / macro | Official releases + calendar | Yes | Free | Link + timestamp only | Stub |
| Sector / banking | NewsAPI / licensed wires | Yes | Paid often | Attribution required | Not wired |
| Global events | Calendar APIs | Yes | Free–paid | Context | Stub |

Until a licensed news API is approved, the engine records `news_available=false` and must not invent sentiment.

---

## 6. Vendor comparison (not purchased)

| Vendor | Strength | Weakness | Approx cost | When to approve |
| --- | --- | --- | --- | --- |
| **Kite Connect** (chosen) | Authorised live + hist for **active**; index history; OI on live F&O candles | No expired options hist; access_token daily login; redistribution limits | ₹500/mo/key | Now (Path A) |
| TrueData | Live tick, chain, Greeks; NSE/BSE/MCX | Quote-based pricing; **no gaming/sim** per their policy; exchange fees | Quote | If need low-latency live chain commercially |
| Global Datafeeds | Hist tick/intraday/EOD; FO; Greeks on demand | Hist windows limited by TF; single-subscriber charting/analysis | Quote | Multi-month intraday FO hist |
| TejHQ FO | NSE FO **EOD** chain/OI/Greeks since 2010 | **EOD only** — not 5m option BT | ₹599 retail / ₹4,999 pro | Daily OI/premium research supplement |

---

## 7. Path A operating model

### Credentials (never paste in chat)

| Env / secret | Purpose |
| --- | --- |
| `APP_KITE_API_KEY` / `KITE_API_KEY` | App key |
| `APP_KITE_API_SECRET` / `KITE_API_SECRET` | Login exchange of request_token |
| `APP_KITE_ACCESS_TOKEN` / `KITE_ACCESS_TOKEN` | Daily session token (expires next morning) |

Hosted secrets are bound for the published app when you add them in Cursor’s secure form. Local research also reads plain `KITE_*` from `.env`.

**Public app warning:** Raw Kite market data must not be redistributed on a public URL without exchange redistribution rights. Prefer private/team publish for Kite-backed live chain, or keep public UI on paper/Yahoo with Kite used only on your private backend.

### Daily research archive (mandatory for Path A longevity)

1. Download `/instruments` CSV once per morning (~08:30 IST).  
2. Resolve NIFTY / BANKNIFTY / SENSEX index + near FUT + ATM±N CE/PE.  
3. Pull `5minute` / `15minute` / `day` candles with `oi=1` for those tokens.  
4. Snapshot full quote (OI, volume, depth) near open / noon / close.  
5. Store under `backend/data/kite_archive/YYYY-MM-DD/` (gitignored large dumps).

Without this archive, option history for today’s contracts disappears after expiry.

### Auth flow

Kite login → `request_token` → checksum with API secret → `access_token` (valid trading day). Paper/order APIs are **out of scope**; we only use market data endpoints until you authorise live execution separately.

---

## 8. What this repo implements in Phase 2

| Component | Path | Behavior without secrets |
| --- | --- | --- |
| Credentials helper | `market_data/kite/credentials.py` | `configured=false`, mock fallback |
| HTTP client | `market_data/kite/client.py` | No network if unconfigured |
| Instrument map | `market_data/kite/instruments.py` | Static expected symbols + CSV parser |
| Historical helper | `market_data/kite/historical.py` | Returns empty + explicit limitation flags |
| Status API | `GET /api/v1/kite/status` | Reports config + limitations |
| Smoke script | `scripts/kite_smoke_check.py` | Safe dry-run |

---

## 9. Implications for later phases

| Phase | Path A alone |
| --- | --- |
| 3 Regime / pre-market | Proceed using index hist + Yahoo global + paper news flags |
| 4–6 ORB/VWAP/PA | Proceed on **index** candles; report as index expectancy |
| 7 Strike selection | Live/active chain when token present; else WAIT |
| 8–9 Option P&L BT | **Cannot claim** until archived live options or vendor hist exists |
| 10 Selection | May select index setup first; option confirmation gated |

---

## 10. Next step (Phase 3)

Build previous-session, pre-open, and regime classification engines on index data + transparent confidence — **without** generating BUY CALL/PUT from score alone.
