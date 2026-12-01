# Phase 3 — Pre-Market & Market Regime Engine

**Status:** Implemented as additive research modules (does not replace Setup 1).  
**Code:** `backend/app/modules/research/`

---

## Order of analysis (mandatory)

1. **Previous session** → `analyze_previous_session`  
2. **Pre-open** → `analyze_premarket` (never assumes gap continuation)  
3. **Regime** → `classify_market_regime` (confidence 0–100; PA confirmation required)

---

## A. Previous session outputs

- OHLC, range, range %, volume  
- Candle body / wick structure  
- Structure: `trending_up` | `trending_down` | `consolidating` | `reversing` | `unknown`  
- Session VWAP when intraday bars provided  
- CPR + classic R1–R3 / S1–S3

API: `GET /api/v1/research/levels/{NIFTY|BANKNIFTY|SENSEX}?prev_high=&prev_low=&prev_close=`

---

## B. Pre-open outputs

- Gap % / points / direction / gap vs previous range  
- GIFT Nifty direction (when supplied)  
- Global alignment: bullish / bearish / mixed / unknown  
- Expected volatility including **event** when calendar/news risk set  
- `continuation_assumed: false` always

API: `POST /api/v1/research/premarket`

---

## C. Regime labels

| Label | Meaning |
| --- | --- |
| BULLISH | Clear bullish factor lead |
| BEARISH | Clear bearish factor lead |
| SIDEWAYS | Range / weak ADX / mixed EMAs |
| HIGH_VOLATILITY_EVENT | VIX/event/premarket vol dominates |
| UNCERTAIN | Weak or conflicting scores |

Factors: EMA20/50 stack, VWAP, ADX proxy, previous session, global context, India VIX.

**Policy:** Weighted score alone never emits BUY CALL/PUT. `requires_price_action_confirmation=true` always. Sideways/uncertain/event → prefer WAIT.

API: `POST /api/v1/research/regime`

---

## Data dependency

- With Kite credentials: feed real daily/15m/5m candles into the regime endpoint.  
- Without credentials: engines still run on caller-supplied OHLC (fixtures / Yahoo / manual).  
- News sentiment remains unavailable until a licensed feed is approved.
