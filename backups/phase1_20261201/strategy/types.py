"""Shared Setup 1 domain types for engines (pure data)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from app.db.setup1_models import (
    CallSide,
    ConditionResult,
    MarketRegime,
    SentimentLabel,
    TrendLabel,
)


@dataclass
class Candle:
    ts: datetime  # candle open/close time from exchange/provider (timezone-aware)
    open: float
    high: float
    low: float
    close: float
    volume: float
    completed: bool = True


@dataclass
class QuoteStamp:
    """Never substitute server time for market time."""

    last_price: float | None
    exchange_ts: datetime | None
    provider_ts: datetime | None
    received_ts: datetime
    source: str
    stale: bool = False
    quality_notes: list[str] = field(default_factory=list)


@dataclass
class OISnapshot:
    call_oi: float | None
    put_oi: float | None
    pcr: float | None
    strike_concentration: dict[str, Any] = field(default_factory=dict)
    exchange_ts: datetime | None = None
    available: bool = False
    stale: bool = False


@dataclass
class VixSnapshot:
    value: float | None
    pct_change: float | None
    direction: Literal["up", "down", "flat", "unknown"] = "unknown"
    regime: Literal["low", "normal", "elevated", "spike", "unknown"] = "unknown"
    exchange_ts: datetime | None = None
    available: bool = False
    stale: bool = False


@dataclass
class NewsItem:
    title: str
    source: str
    published_at: datetime | None
    retrieved_at: datetime
    url: str | None = None
    risk_flag: bool = False


@dataclass
class Zone:
    zone_type: Literal["demand", "supply"]
    timeframe: str
    low: float
    high: float
    strength: float
    retest_count: int
    created_ts: datetime
    invalidation: str | None = None


@dataclass
class ConditionRecord:
    name: str
    result: ConditionResult
    evidence: str
    mandatory: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "condition": self.name,
            "result": self.result.value,
            "evidence": self.evidence,
            "mandatory": self.mandatory,
        }


@dataclass
class MarketContext:
    instrument: str
    candles_by_tf: dict[str, list[Candle]]
    quote: QuoteStamp
    oi: OISnapshot
    vix: VixSnapshot
    global_sentiment: SentimentLabel
    news: list[NewsItem]
    zones: list[Zone]
    is_expiry_day: bool
    minutes_to_expiry_close: int | None
    lot_size: int
    option_chain_available: bool
    data_source: str


@dataclass
class CallProposal:
    side: CallSide
    instrument: str
    regime: MarketRegime
    option_type: str | None
    strike: Decimal | None
    expiry: str | None
    legs: list[dict[str, Any]] | None
    entry: Decimal | None
    stop: Decimal | None
    target: Decimal | None
    quantity: int
    lot_size: int
    risk_reward: Decimal | None
    quality_score: float
    reason_summary: str
    reason_detail: str
    conditions: list[ConditionRecord]
    exchange_ts: datetime | None
    option_quote_ts: datetime | None
    last_candle_ts: datetime | None
    data_sources: dict[str, Any]
