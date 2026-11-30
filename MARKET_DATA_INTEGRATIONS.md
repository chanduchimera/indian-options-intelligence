# Market Data Integrations — IndianOptionsIntelligence

**Policy:** Provider-independent adapters. Milestone 1 ships **interfaces and stubs only**.  
**Do not invent broker-specific REST paths, WebSocket URLs, or auth schemes** in this document or in M1 code. Concrete adapters land in later milestones with vendor documentation cited at implementation time.

Focus underlyings: **NIFTY 50** (`NIFTY`), **BANK NIFTY** (`BANKNIFTY`), **SENSEX** (`SENSEX`).

### Temporary check (current default): TradingView

| Piece | Behavior |
| --- | --- |
| UI | Official TradingView advanced-chart embed (`TradingViewChart`) — visual only |
| Intake | Manual snapshot POST or TradingView alert webhook → `data/tradingview_snapshots.json` |
| Evaluate | `mode=tradingview` builds context from latest snapshot; candles are synthesized around TV last price |
| Gaps | OI / India VIX / option chain are **not** provided by widgets → Setup 1 correctly leans **NO TRADE** |
| Forbidden | Scraping TradingView pages or NSE HTML |
| Later | Zerodha Kite Connect when API key + access token are configured (`mode=kite`) |

Env: `MARKET_DATA_MODE=tradingview`, optional `TRADINGVIEW_WEBHOOK_TOKEN`.  
Webhook note: TradingView cloud alerts only POST to public HTTPS on ports 80/443 — use a tunnel for local alert delivery.

---

## 1. Goals

1. Isolate vendor SDKs behind stable Protocols / ABCs under `backend/app/modules/`.
2. Normalize quotes, bars, chains, and instruments into internal Pydantic / dataclass models.
3. Allow swapping providers (or using mocks) without changing strategy, risk, or UI code.
4. Support Compose environments with Redis caching and agent environments with stub/no-op providers.

---

## 2. Package placement

| Interface | Suggested module path |
| --- | --- |
| `MarketDataProvider` | `backend/app/modules/market_data/protocols.py` |
| `OptionChainProvider` | `backend/app/modules/option_chain/protocols.py` |
| `HistoricalDataProvider` | `backend/app/modules/market_data/protocols.py` (or `historical/`) |
| `InstrumentMasterProvider` | `backend/app/modules/instruments/protocols.py` |
| Broker order façade (future) | `backend/app/modules/broker/protocols.py` |

Registration: a simple factory / dependency in `app/core` or `app/services/providers.py` reads settings (`MARKET_DATA_PROVIDER=stub|…`) and returns the implementation.

---

## 3. Shared domain types (conceptual)

Implementations map vendor payloads → these shapes. Field names are internal.

```python
from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional, Sequence
from pydantic import BaseModel, Field

UnderlyingCode = Literal["NIFTY", "BANKNIFTY", "SENSEX"]

class Quote(BaseModel):
    underlying: UnderlyingCode
    last: Decimal
    bid: Optional[Decimal] = None
    ask: Optional[Decimal] = None
    ts: datetime
    provider: str

class Bar(BaseModel):
    underlying: UnderlyingCode
    interval: str  # e.g. "1m", "5m", "1d"
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Optional[Decimal] = None
    ts: datetime  # bar open or close — document per provider adapter

class OptionContract(BaseModel):
    underlying: UnderlyingCode
    expiry: datetime  # date at UTC midnight or exchange local date as date
    strike: Decimal
    option_type: Literal["CE", "PE"]
    symbol: str  # internal or exchange trading symbol
    lot_size: int
    tick_size: Decimal
    exchange_token: Optional[str] = None  # opaque vendor id when known

class OptionChainRow(BaseModel):
    contract: OptionContract
    ltp: Optional[Decimal] = None
    bid: Optional[Decimal] = None
    ask: Optional[Decimal] = None
    oi: Optional[int] = None
    volume: Optional[int] = None
    iv: Optional[Decimal] = None
    delta: Optional[Decimal] = None
    gamma: Optional[Decimal] = None
    theta: Optional[Decimal] = None
    vega: Optional[Decimal] = None

class OptionChainSnapshot(BaseModel):
    underlying: UnderlyingCode
    spot: Optional[Decimal] = None
    ts: datetime
    rows: Sequence[OptionChainRow]
    provider: str

class Instrument(BaseModel):
    code: str
    name: str
    kind: Literal["index", "future", "option", "equity"]
    exchange: Optional[str] = None
    lot_size: Optional[int] = None
    tick_size: Optional[Decimal] = None
    underlying: Optional[UnderlyingCode] = None
    expiry: Optional[datetime] = None
    strike: Optional[Decimal] = None
    option_type: Optional[Literal["CE", "PE"]] = None
    provider_symbol: Optional[str] = None
```

---

## 4. Interface specifications

Use either `typing.Protocol` (structural) or `abc.ABC` (nominal). Specs below use Protocol style.

### 4.1 `MarketDataProvider`

```python
from typing import Protocol, runtime_checkable, Sequence
from datetime import datetime

@runtime_checkable
class MarketDataProvider(Protocol):
    """Live or delayed quotes for focus underlyings."""

    name: str  # stable id, e.g. "stub"

    async def get_quote(self, underlying: UnderlyingCode) -> Quote:
        """Return latest quote. Raise ProviderNotConfiguredError if unset."""
        ...

    async def get_quotes(
        self, underlyings: Sequence[UnderlyingCode]
    ) -> Sequence[Quote]:
        ...

    async def health(self) -> bool:
        """True if the upstream session/credentials appear usable."""
        ...
```

**M1 stub behavior:** `health()` → `False`; quote methods raise `ProviderNotConfiguredError` or return empty with clear API mapping to HTTP 501.

### 4.2 `OptionChainProvider`

```python
@runtime_checkable
class OptionChainProvider(Protocol):
    name: str

    async def get_expiries(self, underlying: UnderlyingCode) -> Sequence[datetime]:
        ...

    async def get_chain(
        self,
        underlying: UnderlyingCode,
        expiry: datetime | None = None,
    ) -> OptionChainSnapshot:
        """
        If expiry is None, adapters choose the near-week/month expiry
        per their documented policy (must be stated in the adapter README).
        """
        ...

    async def health(self) -> bool:
        ...
```

### 4.3 `HistoricalDataProvider`

```python
@runtime_checkable
class HistoricalDataProvider(Protocol):
    name: str

    async def get_bars(
        self,
        underlying: UnderlyingCode,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> Sequence[Bar]:
        """Inclusive/exclusive bounds must be documented per adapter."""
        ...

    async def health(self) -> bool:
        ...
```

### 4.4 `InstrumentMasterProvider`

```python
@runtime_checkable
class InstrumentMasterProvider(Protocol):
    name: str

    async def list_underlyings(self) -> Sequence[Instrument]:
        """At minimum NIFTY, BANKNIFTY, SENSEX index rows."""
        ...

    async def search(self, query: str, limit: int = 50) -> Sequence[Instrument]:
        ...

    async def get_by_symbol(self, provider_symbol: str) -> Instrument | None:
        ...

    async def refresh(self) -> int:
        """
        Pull latest master from upstream into local cache/DB.
        Returns number of instruments upserted.
        """
        ...

    async def health(self) -> bool:
        ...
```

**M1 stub:** `list_underlyings()` may return the three static index instruments; `refresh()` is a no-op returning `0`.

---

## 5. Broker adapter boundary (orders — future)

Order placement is **out of scope for M1**. A separate protocol will cover:

- `place_order`, `cancel_order`, `get_positions`, `get_orders`

Those methods must not appear on market-data providers. Keep **market data** and **trading** adapters distinct even if one vendor supplies both.

---

## 6. Error types

```python
class ProviderError(Exception):
    """Base for adapter failures."""

class ProviderNotConfiguredError(ProviderError):
    """No credentials / stub selected."""

class ProviderTransientError(ProviderError):
    """Timeouts, rate limits — safe to retry with backoff."""

class ProviderPermanentError(ProviderError):
    """Auth rejected, unsupported underlying, etc."""
```

API layer maps:

| Exception | HTTP |
| --- | --- |
| `ProviderNotConfiguredError` | 501 |
| `ProviderTransientError` | 503 |
| `ProviderPermanentError` | 502 or 400 depending on cause |

---

## 7. Configuration (env)

```text
MARKET_DATA_PROVIDER=stub
OPTION_CHAIN_PROVIDER=stub
HISTORICAL_DATA_PROVIDER=stub
INSTRUMENT_MASTER_PROVIDER=stub
# Future: vendor-specific secrets via env / secret store — never commit
```

---

## 8. Caching guidance (post-stub)

| Data | Suggested TTL |
| --- | --- |
| Index quote | 1–5 seconds (Redis) |
| Option chain snapshot | 5–30 seconds during market hours |
| Instrument master | Hours to daily; refresh job |
| Historical bars | Immutable once closed; cache aggressively |

Caching is optional when Redis is absent (agent SQLite mode).

---

## 9. Compliance note

Adapters must respect exchange and vendor terms of use. Rate limits, redistribution rules, and delayed vs real-time entitlements are adapter responsibilities and must be documented **per concrete implementation**, not assumed here.

See [ARCHITECTURE.md](./ARCHITECTURE.md) for module dependencies and [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) for when live adapters are scheduled.
