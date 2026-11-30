# Strategy Engine — IndianOptionsIntelligence

**Status:** Design specification for **future** milestones. Milestone 1 does **not** run strategies, emit signals, or place paper/live orders.  
This document defines how modules 5–16 will collaborate once auth and provider adapters are stable.

---

## 1. Purpose

The strategy engine turns market context (spot, option chain, volatility, indicators, price action, optional sentiment/news) into **structured strategy definitions** and **signals**, then routes approved signals into **paper trading** (first) and eventually gated **live execution**.

Primary underlyings: **NIFTY**, **BANKNIFTY**, **SENSEX**.

---

## 2. Pipeline overview

```
Market data + Option chain + Instrument master
        │
        ▼
┌───────────────────┐     ┌─────────────────┐
│ Indicators (5)    │────▶│ Price action (6)│
└───────────────────┘     └────────┬────────┘
                                   │
        ┌──────────────────────────┼──────────────────────────┐
        ▼                          ▼                          ▼
┌───────────────┐        ┌─────────────────┐        ┌─────────────────┐
│ Volatility (8)│        │ Sentiment (9)   │        │ News (10)       │
└───────┬───────┘        └────────┬────────┘        └────────┬────────┘
        │                         │                          │
        └─────────────────────────┼──────────────────────────┘
                                  ▼
                    ┌─────────────────────────┐
                    │ Strike selection (11)   │
                    └───────────┬─────────────┘
                                ▼
                    ┌─────────────────────────┐
                    │ Strategy builder (12)   │
                    └───────────┬─────────────┘
                                ▼
                    ┌─────────────────────────┐
                    │ Signal generation (13)  │──▶ Risk gate (14)
                    └───────────┬─────────────┘
                                ▼
              ┌─────────────────┴─────────────────┐
              ▼                                   ▼
     Paper trading (16)                  Notifications (17)
              │
              ▼ (later, gated)
     Future execution (19)
```

Backtesting (15) reuses strategy definitions against `HistoricalDataProvider` + stored/replayed chains.

---

## 3. Core concepts

### 3.1 Strategy definition

A versioned, serializable object describing:

| Field | Description |
| --- | --- |
| `id` / `version` | Identity for audit and backtests |
| `underlying` | `NIFTY` \| `BANKNIFTY` \| `SENSEX` |
| `template` | e.g. `bull_call_spread`, `short_straddle`, `iron_condor` |
| `legs` | List of leg specs (see below) |
| `entry_rules` | Boolean expression tree or DSL referencing indicators/PA/IV |
| `exit_rules` | Target, stop, time stop, IV crush, etc. |
| `risk_profile` | Max loss estimate method, margin class |
| `schedule` | Session windows (IST market hours) |

### 3.2 Leg specification

| Field | Description |
| --- | --- |
| `side` | `buy` / `sell` |
| `option_type` | `CE` / `PE` (or future `FUT`) |
| `strike_rule` | Absolute strike, ATM±N, delta target, premium target |
| `expiry_rule` | Weekly/monthly / DTE range |
| `qty_lots` | Integer lots (lot size from instrument master) |

Strike selection (module 11) resolves `strike_rule` against a live `OptionChainSnapshot`.

### 3.3 Signal

| Field | Description |
| --- | --- |
| `strategy_id` / `version` | Provenance |
| `ts` | Signal time (IST/UTC stored as UTC) |
| `underlying` | |
| `action` | `enter`, `exit`, `adjust` |
| `resolved_legs` | Concrete strikes/symbols |
| `rationale` | Human-readable + structured feature snapshot |
| `risk_check` | Pass/fail + reasons from module 14 |
| `confidence` | Optional score for ranking—not a guarantee |

---

## 4. Module responsibilities (engine view)

| Module | Engine role |
| --- | --- |
| Technical indicators | Feature vectors (RSI, EMA cross, ATR) |
| Price action | Structure filters (trend day vs range day) |
| Option-chain | Premiums, OI, greeks for strike resolution |
| Volatility / India VIX | Regime gates (e.g. avoid short premium when VIX spike) |
| Global sentiment | Soft filters only |
| News | Event blackouts (e.g. RBI day) when configured |
| Strike selection | Map rules → contracts |
| Strategy builder | Authoring + validation of definitions |
| Signal generation | Evaluate rules on a schedule or event tick |
| Risk | Hard gates before paper/live |
| Backtesting | Offline evaluation |
| Paper trading | Simulated fills; **first consumer of live signals** |
| Future execution | Disabled until explicit enablement |

---

## 5. Evaluation loop (future runtime)

1. **Clock / event** — Timer (e.g. every N seconds) or quote/chain update webhook from ingestion.
2. **Context build** — Load spot, chain, indicators, VIX, preferences for each active strategy.
3. **Rule eval** — Strategy builder DSL / expression engine returns boolean + diagnostics.
4. **Strike resolve** — Module 11 fills concrete contracts.
5. **Risk gate** — Reject if limits breached.
6. **Emit signal** — Persist + notify; paper module may auto-execute if user enabled auto-paper.
7. **Audit** — Record evaluation summary (without flooding logs—sample or on state change).

M1: none of this loop is scheduled. Only provider stubs and auth exist.

---

## 6. Strategy templates (initial catalog — future)

| Template | Bias | Typical use |
| --- | --- | --- |
| Debit call / put spread | Directional | Trend continuation with defined risk |
| Credit put / call spread | Mild directional / income | Elevated IV, defined risk |
| Short straddle / strangle | Neutral | High IV crush expectations — strict risk |
| Iron condor / butterfly | Neutral range | Post-event IV crush |
| Calendar / diagonal | Term structure | Advanced; later |

Exact payoff math and margin estimates belong in Risk + Instrument master integrations.

---

## 7. Backtesting contract

Inputs:

- Strategy definition version  
- Date range  
- Underlying  
- Bar interval + chain snapshot frequency (e.g. EOD vs intraday)  
- Slippage / fees model  

Outputs:

- Equity curve, max drawdown, win rate, expectancy  
- Trade list with entry/exit premiums  
- Rule hit diagnostics  

Backtests must use `HistoricalDataProvider` and stored snapshots—not reinvent vendor APIs.

---

## 8. Safety rails

1. **Paper trading before live** — Live execution module remains off by default.
2. **Risk module is mandatory** — Signals cannot skip risk in production configs.
3. **No hidden leverage** — Lot counts and max loss displayed before enablement.
4. **Idempotent signals** — Same evaluation window should not spam duplicate enters.
5. **Kill switch** — Admin/global flag pauses signal fan-out and paper auto-trade.

---

## 9. Milestone mapping

| Capability | Milestone |
| --- | --- |
| Auth, audit, provider stubs | **M1** |
| Instrument master sync + chain ingestion | M2 |
| Indicators + basic PA | M3 |
| Strategy builder UI/API + strike selection | M4 |
| Signal generation + notifications | M5 |
| Backtesting | M5–M6 |
| Paper trading | M6 |
| Live execution (optional, gated) | M7+ |

See [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) and [ARCHITECTURE.md](./ARCHITECTURE.md).
