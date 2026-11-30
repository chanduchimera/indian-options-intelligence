"""Setup 1 persistence: market snapshots, regime, zones, calls, evaluations, config."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base


class DataSourceKind(str, enum.Enum):
    mock = "mock"
    fixture = "fixture"
    live = "live"
    tradingview = "tradingview"
    kite = "kite"
    secondary = "secondary"
    unavailable = "unavailable"


class MarketRegime(str, enum.Enum):
    trending_bullish = "trending_bullish"
    trending_bearish = "trending_bearish"
    sideways = "sideways"
    uncertain = "uncertain"
    expiry_caution = "expiry_caution"


class TrendLabel(str, enum.Enum):
    strong_bullish = "strong_bullish"
    bullish = "bullish"
    strong_bearish = "strong_bearish"
    bearish = "bearish"
    sideways = "sideways"
    transition = "transition"


class SentimentLabel(str, enum.Enum):
    strong_bullish = "strong_bullish"
    bullish = "bullish"
    neutral = "neutral"
    bearish = "bearish"
    strong_bearish = "strong_bearish"
    event_risk = "event_risk"


class CallSide(str, enum.Enum):
    buy_ce = "buy_ce"
    buy_pe = "buy_pe"
    credit_spread = "credit_spread"
    no_trade = "no_trade"


class CallStatus(str, enum.Enum):
    generated = "generated"
    entry_pending = "entry_pending"
    active = "active"
    target_hit = "target_hit"
    stop_hit = "stop_hit"
    exited = "exited"
    cancelled = "cancelled"
    expired = "expired"


class ConditionResult(str, enum.Enum):
    pass_ = "PASS"
    fail = "FAIL"
    warning = "WARNING"
    unavailable = "UNAVAILABLE"


class StrategyConfig(Base):
    __tablename__ = "strategy_configs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    strategy_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    params_json: Mapped[str] = mapped_column(Text, nullable=False)  # versioned JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("strategy_id", "version", name="uq_strategy_version"),)


class MarketSnapshot(Base):
    """Point-in-time market context used for an evaluation (traceability)."""

    __tablename__ = "market_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instrument: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    data_source: Mapped[DataSourceKind] = mapped_column(Enum(DataSourceKind), nullable=False)
    provider_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exchange_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    quality_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RegimeState(Base):
    __tablename__ = "regime_states"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instrument: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    regime: Mapped[MarketRegime] = mapped_column(Enum(MarketRegime), nullable=False)
    overall_trend: Mapped[TrendLabel] = mapped_column(Enum(TrendLabel), nullable=False)
    intraday_trend: Mapped[TrendLabel] = mapped_column(Enum(TrendLabel), nullable=False)
    global_sentiment: Mapped[SentimentLabel] = mapped_column(Enum(SentimentLabel), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("market_snapshots.id"))
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SupplyDemandZone(Base):
    __tablename__ = "supply_demand_zones"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instrument: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    zone_type: Mapped[str] = mapped_column(String(16), nullable=False)  # demand|supply
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    strength: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    retest_count: Mapped[int] = mapped_column(Integer, default=0)
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    invalidation: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    meta_json: Mapped[str] = mapped_column(Text, default="{}")


class TradingCall(Base):
    """Immutable core of a generated call; mutations go to call_events."""

    __tablename__ = "trading_calls"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    strategy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    strategy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    instrument: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    side: Mapped[CallSide] = mapped_column(Enum(CallSide), nullable=False)
    regime: Mapped[MarketRegime] = mapped_column(Enum(MarketRegime), nullable=False)
    status: Mapped[CallStatus] = mapped_column(Enum(CallStatus), nullable=False, default=CallStatus.generated)

    # Contract
    option_type: Mapped[str | None] = mapped_column(String(8), nullable=True)  # CE/PE
    strike: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    expiry: Mapped[str | None] = mapped_column(String(32), nullable=True)
    legs_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    entry_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    target: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    trailing_stop: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    lot_size: Mapped[int] = mapped_column(Integer, default=0)
    risk_reward: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    quality_score: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    quality_calibrated: Mapped[bool] = mapped_column(Boolean, default=False)

    # Timestamps (timezone-aware UTC storage)
    signal_generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exchange_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    option_quote_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_candle_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    entry_trigger_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paper_fill_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    reason_summary: Mapped[str] = mapped_column(Text, nullable=False)
    reason_detail: Mapped[str] = mapped_column(Text, nullable=False)  # human-readable; never overwrite
    conditions_json: Mapped[str] = mapped_column(Text, nullable=False)
    data_sources_json: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("market_snapshots.id"))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    events: Mapped[list[CallEvent]] = relationship("CallEvent", back_populates="call", cascade="all, delete-orphan")


class CallEvent(Base):
    """Append-only mutations (SL/target/exit) — original call reason stays immutable."""

    __tablename__ = "call_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_pk: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("trading_calls.id", ondelete="CASCADE"))
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    call: Mapped[TradingCall] = relationship("TradingCall", back_populates="events")


class NoTradeEvaluation(Base):
    __tablename__ = "no_trade_evaluations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instrument: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    strategy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    strategy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    regime: Mapped[MarketRegime] = mapped_column(Enum(MarketRegime), nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    passed_json: Mapped[str] = mapped_column(Text, nullable=False)
    failed_json: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    conditions_json: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("market_snapshots.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AlertRecord(Base):
    __tablename__ = "alert_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    alert_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    instrument: Mapped[str | None] = mapped_column(String(32), nullable=True)
    call_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="info")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DataFeedHealth(Base):
    __tablename__ = "data_feed_health"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta_json: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
