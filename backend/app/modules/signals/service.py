"""Persist Setup 1 evaluations and calls."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.setup1_models import (
    AlertRecord,
    CallEvent,
    CallStatus,
    DataFeedHealth,
    DataSourceKind,
    MarketSnapshot,
    NoTradeEvaluation,
    RegimeState,
    StrategyConfig,
    TradingCall,
)
from app.modules.market_data.context_builder import (
    build_fixture_context,
    build_live_paper_context,
    build_tradingview_context,
    empty_unavailable_context,
)
from app.modules.signals.call_engine import evaluate_setup1, new_call_id
from app.modules.strategy.params import (
    DEFAULT_PARAMS,
    STRATEGY_ID,
    STRATEGY_NAME,
    STRATEGY_VERSION,
)
from app.modules.strategy.regime import decide_regime
from app.modules.strategy.types import MarketContext


async def ensure_strategy_config(db: AsyncSession) -> StrategyConfig:
    result = await db.execute(
        select(StrategyConfig).where(
            StrategyConfig.strategy_id == STRATEGY_ID,
            StrategyConfig.version == STRATEGY_VERSION,
        )
    )
    row = result.scalar_one_or_none()
    if row:
        return row
    row = StrategyConfig(
        strategy_id=STRATEGY_ID,
        version=STRATEGY_VERSION,
        name=STRATEGY_NAME,
        is_active=True,
        params_json=json.dumps(DEFAULT_PARAMS.to_json_dict()),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


def resolve_context(instrument: str, mode: str, scenario: str) -> MarketContext:
    mode = mode.lower()
    if mode in {"fixture", "mock"}:
        return build_fixture_context(instrument, scenario=scenario)  # type: ignore[arg-type]
    if mode in {"live", "paper", "tradingview", "tv"}:
        # Website default: paper market pack (OI/VIX/chain) + optional TradingView price.
        # Do not scrape TradingView or NSE pages.
        if mode in {"tradingview", "tv"}:
            return build_tradingview_context(instrument)
        return build_live_paper_context(instrument, scenario=scenario or None)
    if mode == "kite":
        # Path A: live Setup 1 context via Kite lands after credentialed candle/OI mapping.
        # Until then, do not invent quotes — return explicit unavailable context.
        from app.modules.market_data.kite.credentials import load_kite_credentials

        creds = load_kite_credentials()
        ctx = empty_unavailable_context(instrument)
        if not creds.market_data_ready:
            ctx.quote.quality_notes.append("Kite credentials missing — add APP_KITE_* / KITE_* secrets")
        else:
            ctx.quote.quality_notes.append(
                "Kite credentials present; Setup 1 live kite context wiring uses archive/quote adapters next"
            )
        return ctx
    return empty_unavailable_context(instrument)


async def run_evaluation(
    db: AsyncSession,
    *,
    instrument: str,
    mode: str = "live",
    scenario: str = "bullish_trend",
) -> dict:
    await ensure_strategy_config(db)
    params = DEFAULT_PARAMS
    ctx = resolve_context(instrument, mode, scenario)
    now = datetime.now(timezone.utc)

    snap = MarketSnapshot(
        instrument=instrument,
        data_source=DataSourceKind(ctx.data_source if ctx.data_source in DataSourceKind.__members__ else "unavailable"),
        provider_ts=ctx.quote.provider_ts,
        exchange_ts=ctx.quote.exchange_ts,
        received_ts=ctx.quote.received_ts,
        quality_json=json.dumps({"notes": ctx.quote.quality_notes, "stale": ctx.quote.stale}),
        payload_json=json.dumps(
            {
                "last_price": ctx.quote.last_price,
                "oi_available": ctx.oi.available,
                "vix": ctx.vix.value,
                "source": ctx.data_source,
            }
        ),
    )
    db.add(snap)
    await db.flush()

    # Feed health
    health = (
        await db.execute(select(DataFeedHealth).where(DataFeedHealth.provider == ctx.data_source))
    ).scalar_one_or_none()
    if health is None:
        health = DataFeedHealth(provider=ctx.data_source, status="ok" if ctx.data_source != "unavailable" else "down")
        db.add(health)
    health.status = "ok" if ctx.quote.last_price is not None else "degraded"
    health.last_ok_at = now if ctx.quote.last_price is not None else health.last_ok_at
    health.meta_json = json.dumps({"instrument": instrument, "mode": mode})

    regime_decision = decide_regime(ctx, params)
    db.add(
        RegimeState(
            instrument=instrument,
            regime=regime_decision.regime,
            overall_trend=regime_decision.overall_trend,
            intraday_trend=regime_decision.intraday_trend,
            global_sentiment=ctx.global_sentiment,
            explanation=regime_decision.explanation,
            snapshot_id=snap.id,
            evaluated_at=now,
        )
    )

    # Recent duplicates
    since = now - timedelta(minutes=params.duplicate_strike_window_minutes)
    recent = (
        await db.execute(select(TradingCall).where(TradingCall.signal_generated_at >= since))
    ).scalars().all()
    recent_keys = {
        f"{c.instrument}:{c.side.value}:{c.strike}:{c.expiry}" for c in recent
    }

    proposal, audit = evaluate_setup1(ctx, params, recent_call_keys=recent_keys)

    if proposal is None:
        db.add(
            NoTradeEvaluation(
                instrument=instrument,
                strategy_id=STRATEGY_ID,
                strategy_version=STRATEGY_VERSION,
                regime=regime_decision.regime,
                evaluated_at=now,
                passed_json=json.dumps(audit.get("passed", [])),
                failed_json=json.dumps(audit.get("failed", [])),
                reason=audit.get("reason", "NO TRADE"),
                conditions_json=json.dumps(audit.get("conditions", [])),
                snapshot_id=snap.id,
            )
        )
        await _alert(
            db,
            alert_type="no_trade",
            instrument=instrument,
            message=audit.get("reason", "NO TRADE"),
            dedupe_key=f"no_trade:{instrument}:{now.strftime('%Y%m%d%H%M')}",
        )
        await db.commit()
        return {
            "decision": "NO_TRADE",
            "audit": audit,
            "regime": regime_decision.regime.value,
            "overall_trend": regime_decision.overall_trend.value,
            "intraday_trend": regime_decision.intraday_trend.value,
            "data_source": ctx.data_source,
        }

    call_id = new_call_id()
    call = TradingCall(
        call_id=call_id,
        strategy_id=STRATEGY_ID,
        strategy_version=STRATEGY_VERSION,
        instrument=proposal.instrument,
        side=proposal.side,
        regime=proposal.regime,
        status=CallStatus.generated,
        option_type=proposal.option_type,
        strike=proposal.strike,
        expiry=proposal.expiry,
        legs_json=json.dumps(proposal.legs) if proposal.legs else None,
        entry_price=proposal.entry,
        stop_loss=proposal.stop,
        target=proposal.target,
        trailing_stop=None,
        quantity=proposal.quantity,
        lot_size=proposal.lot_size,
        risk_reward=proposal.risk_reward,
        quality_score=proposal.quality_score,
        quality_calibrated=params.quality_is_calibrated,
        signal_generated_at=now,
        exchange_ts=proposal.exchange_ts,
        option_quote_ts=proposal.option_quote_ts,
        last_candle_ts=proposal.last_candle_ts,
        entry_trigger_ts=None,
        paper_fill_ts=None,
        last_updated_at=now,
        exit_ts=None,
        reason_summary=proposal.reason_summary,
        reason_detail=proposal.reason_detail,
        conditions_json=json.dumps([c.as_dict() for c in proposal.conditions]),
        data_sources_json=json.dumps(proposal.data_sources),
        snapshot_id=snap.id,
    )
    db.add(call)
    await db.flush()
    db.add(
        CallEvent(
            call_pk=call.id,
            event_type="generated",
            previous_json=None,
            new_json=json.dumps({"status": "generated"}),
            reason="Initial call generation",
            rule_id="setup1_call_engine",
            event_ts=now,
        )
    )
    await _alert(
        db,
        alert_type="new_call",
        instrument=instrument,
        call_id=call_id,
        message=proposal.reason_summary,
        dedupe_key=f"call:{call_id}",
    )
    await db.commit()
    await db.refresh(call)
    return {
        "decision": "CALL",
        "call": serialize_call(call),
        "audit": audit,
        "regime": regime_decision.regime.value,
        "data_source": ctx.data_source,
    }


async def _alert(
    db: AsyncSession,
    *,
    alert_type: str,
    message: str,
    dedupe_key: str,
    instrument: str | None = None,
    call_id: str | None = None,
) -> None:
    existing = (
        await db.execute(select(AlertRecord).where(AlertRecord.dedupe_key == dedupe_key))
    ).scalar_one_or_none()
    if existing:
        return
    db.add(
        AlertRecord(
            alert_type=alert_type,
            instrument=instrument,
            call_id=call_id,
            message=message,
            dedupe_key=dedupe_key,
        )
    )


def serialize_call(call: TradingCall) -> dict:
    return {
        "call_id": call.call_id,
        "strategy_id": call.strategy_id,
        "strategy_version": call.strategy_version,
        "instrument": call.instrument,
        "side": call.side.value,
        "regime": call.regime.value,
        "status": call.status.value,
        "option_type": call.option_type,
        "strike": float(call.strike) if call.strike is not None else None,
        "expiry": call.expiry,
        "legs": json.loads(call.legs_json) if call.legs_json else None,
        "entry_price": float(call.entry_price) if call.entry_price is not None else None,
        "stop_loss": float(call.stop_loss) if call.stop_loss is not None else None,
        "target": float(call.target) if call.target is not None else None,
        "trailing_stop": float(call.trailing_stop) if call.trailing_stop is not None else None,
        "quantity": call.quantity,
        "lot_size": call.lot_size,
        "risk_reward": float(call.risk_reward) if call.risk_reward is not None else None,
        "quality_score": float(call.quality_score) if call.quality_score is not None else None,
        "quality_calibrated": call.quality_calibrated,
        "timestamps": {
            "signal_generated_at": call.signal_generated_at.isoformat() if call.signal_generated_at else None,
            "exchange_ts": call.exchange_ts.isoformat() if call.exchange_ts else None,
            "option_quote_ts": call.option_quote_ts.isoformat() if call.option_quote_ts else None,
            "last_candle_ts": call.last_candle_ts.isoformat() if call.last_candle_ts else None,
            "entry_trigger_ts": call.entry_trigger_ts.isoformat() if call.entry_trigger_ts else None,
            "paper_fill_ts": call.paper_fill_ts.isoformat() if call.paper_fill_ts else None,
            "last_updated_at": call.last_updated_at.isoformat() if call.last_updated_at else None,
            "exit_ts": call.exit_ts.isoformat() if call.exit_ts else None,
            "timezone_display": "Asia/Kolkata",
        },
        "reason_summary": call.reason_summary,
        "reason_detail": call.reason_detail,
        "conditions": json.loads(call.conditions_json),
        "data_sources": json.loads(call.data_sources_json),
    }


async def list_calls(db: AsyncSession, limit: int = 50) -> list[dict]:
    rows = (
        await db.execute(
            select(TradingCall).order_by(TradingCall.signal_generated_at.desc()).limit(limit)
        )
    ).scalars().all()
    return [serialize_call(r) for r in rows]


async def get_call(db: AsyncSession, call_id: str) -> dict | None:
    row = (
        await db.execute(
            select(TradingCall)
            .options(selectinload(TradingCall.events))
            .where(TradingCall.call_id == call_id)
        )
    ).scalar_one_or_none()
    if not row:
        return None
    data = serialize_call(row)
    data["events"] = [
        {
            "event_type": e.event_type,
            "reason": e.reason,
            "rule_id": e.rule_id,
            "event_ts": e.event_ts.isoformat(),
            "previous": json.loads(e.previous_json) if e.previous_json else None,
            "new": json.loads(e.new_json) if e.new_json else None,
        }
        for e in row.events
    ]
    return data


async def list_no_trades(db: AsyncSession, limit: int = 50) -> list[dict]:
    rows = (
        await db.execute(
            select(NoTradeEvaluation).order_by(NoTradeEvaluation.evaluated_at.desc()).limit(limit)
        )
    ).scalars().all()
    return [
        {
            "instrument": r.instrument,
            "strategy_id": r.strategy_id,
            "strategy_version": r.strategy_version,
            "regime": r.regime.value,
            "evaluated_at": r.evaluated_at.isoformat(),
            "passed": json.loads(r.passed_json),
            "failed": json.loads(r.failed_json),
            "reason": r.reason,
            "conditions": json.loads(r.conditions_json),
        }
        for r in rows
    ]


async def overview(db: AsyncSession, instrument: str, mode: str, scenario: str) -> dict:
    ctx = resolve_context(instrument, mode, scenario)
    decision = decide_regime(ctx, DEFAULT_PARAMS)
    return {
        "instrument": instrument,
        "data_source": ctx.data_source,
        "regime": decision.regime.value,
        "overall_trend": decision.overall_trend.value,
        "intraday_trend": decision.intraday_trend.value,
        "global_sentiment": ctx.global_sentiment.value,
        "eligible_strategies": decision.eligible_strategies,
        "explanation": decision.explanation,
        "oi": {
            "available": ctx.oi.available,
            "pcr": ctx.oi.pcr,
            "stale": ctx.oi.stale,
        },
        "vix": {
            "available": ctx.vix.available,
            "value": ctx.vix.value,
            "pct_change": ctx.vix.pct_change,
            "regime": ctx.vix.regime,
            "stale": ctx.vix.stale,
        },
        "quote": {
            "last_price": ctx.quote.last_price,
            "exchange_ts": ctx.quote.exchange_ts.isoformat() if ctx.quote.exchange_ts else None,
            "source": ctx.quote.source,
            "stale": ctx.quote.stale,
        },
        "patterns": decision.patterns,
        "zones_detected": decision.zones_detected,
        "conditions": [c.as_dict() for c in decision.conditions],
        "news": [
            {
                "title": n.title,
                "source": n.source,
                "published_at": n.published_at.isoformat() if n.published_at else None,
                "retrieved_at": n.retrieved_at.isoformat(),
                "risk_flag": n.risk_flag,
            }
            for n in ctx.news
        ],
    }
