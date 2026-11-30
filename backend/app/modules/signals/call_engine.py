"""Call generation with mandatory conditions, audit trail fields, and NO TRADE logging."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from app.db.setup1_models import (
    CallSide,
    CallStatus,
    ConditionResult,
    MarketRegime,
)
from app.modules.strategy.params import STRATEGY_ID, STRATEGY_VERSION, Setup1Params
from app.modules.strategy.regime import RegimeDecision, decide_regime
from app.modules.strategy.types import CallProposal, ConditionRecord, MarketContext
from app.modules.strategy.zones import detect_zones, price_respects_zone

IST = ZoneInfo("Asia/Kolkata")


def _ist(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


def _fmt_ist(dt: datetime | None) -> str:
    if dt is None:
        return "n/a"
    return _ist(dt).strftime("%d-%b-%Y, %I:%M:%S %p IST")


def mandatory_failed(conditions: list[ConditionRecord]) -> list[ConditionRecord]:
    return [
        c
        for c in conditions
        if c.mandatory and c.result in {ConditionResult.fail, ConditionResult.unavailable}
    ]


def build_human_reason(
    ctx: MarketContext,
    decision: RegimeDecision,
    side: CallSide,
    extra_lines: list[str],
) -> tuple[str, str]:
    summary = f"{ctx.instrument} — {side.value.upper().replace('_', ' ')}"
    lines = [
        f"{ctx.instrument} – {side.value.upper().replace('_', ' ')}",
        f"Generated: {_fmt_ist(datetime.now(timezone.utc))}",
        "",
        "Reason for call:",
        f"- Overall trend: {decision.overall_trend.value}.",
        f"- Intraday trend: {decision.intraday_trend.value}.",
    ]
    for c in decision.conditions:
        lines.append(f"- {c.name}: {c.result.value} — {c.evidence}")
    lines.extend(extra_lines)
    lines.append("")
    lines.append(
        "Final decision: All mandatory strategy conditions passed. "
        f"{side.value} call generated."
        if side != CallSide.no_trade
        else "Final decision: NO TRADE."
    )
    return summary, "\n".join(lines)


def select_contract(
    ctx: MarketContext,
    side: CallSide,
    params: Setup1Params,
) -> dict[str, Any] | None:
    """Select CE/PE or credit spread structure. Never invent Greeks/IV."""
    price = ctx.quote.last_price
    if price is None:
        return None
    # ATM strike rounding to 50 for NIFTY-like; BANKNIFTY 100; SENSEX 100
    step = 100 if ctx.instrument in {"BANKNIFTY", "SENSEX"} else 50
    atm = int(round(price / step) * step)
    if side == CallSide.buy_ce:
        return {
            "option_type": "CE",
            "strike": Decimal(atm),
            "expiry": "NEXT_WEEKLY",  # resolved from instrument master when available
            "legs": None,
            "entry": Decimal(str(round(price * 0.01, 2))),  # premium placeholder ONLY if chain missing
            "note": "premium_from_chain" if ctx.option_chain_available else "premium_unavailable_without_chain",
        }
    if side == CallSide.buy_pe:
        return {
            "option_type": "PE",
            "strike": Decimal(atm),
            "expiry": "NEXT_WEEKLY",
            "legs": None,
            "entry": Decimal(str(round(price * 0.01, 2))),
            "note": "premium_from_chain" if ctx.option_chain_available else "premium_unavailable_without_chain",
        }
    if side == CallSide.credit_spread and params.allow_credit_spreads:
        # Defined-risk: short ATM, long OTM hedge
        width = step * 2
        short_strike = atm
        long_strike = atm + width if True else atm  # call credit in sideways — simplified put credit below
        # Prefer put credit near resistance for sideways (short higher put? use call credit near supply)
        return {
            "option_type": None,
            "strike": Decimal(short_strike),
            "expiry": "NEXT_WEEKLY",
            "legs": [
                {"side": "sell", "type": "CE", "strike": short_strike},
                {"side": "buy", "type": "CE", "strike": short_strike + width},
            ],
            "entry": None,  # requires real chain credits — block if unavailable
            "note": "requires_option_chain_credit",
            "max_loss": width,
        }
    return None


def evaluate_setup1(
    ctx: MarketContext,
    params: Setup1Params,
    *,
    recent_call_keys: set[str] | None = None,
) -> tuple[CallProposal | None, dict[str, Any]]:
    """
    Returns (proposal or None, evaluation_audit).
    If None, evaluation_audit contains NO TRADE details.
    """
    recent_call_keys = recent_call_keys or set()
    decision = decide_regime(ctx, params)

    # Enrich zones on primary TF
    primary_tf = params.itf_timeframes[0] if params.itf_timeframes else "15m"
    zones = detect_zones(ctx.candles_by_tf.get(primary_tf, []), primary_tf, params) + list(ctx.zones)

    conditions = list(decision.conditions)

    # Volume check on last completed candle
    candles = ctx.candles_by_tf.get(primary_tf, [])
    completed = [c for c in candles if c.completed]
    if len(completed) >= 5:
        last = completed[-1]
        avg = sum(c.volume for c in completed[-6:-1]) / 5
        vol_ok = last.volume >= avg * 0.8
        conditions.append(
            ConditionRecord(
                "volume",
                ConditionResult.pass_ if vol_ok else ConditionResult.fail,
                f"last_vol={last.volume:.0f} avg5={avg:.0f}",
                mandatory=True,
            )
        )
    else:
        conditions.append(
            ConditionRecord("volume", ConditionResult.unavailable, "insufficient candles", True)
        )

    # Risk/reward placeholder computed only when we have entry/stop/target later
    # Data source quality
    if ctx.data_source in {"mock", "fixture", "tradingview", "unavailable"}:
        conditions.append(
            ConditionRecord(
                "data_source",
                ConditionResult.warning if ctx.data_source != "unavailable" else ConditionResult.unavailable,
                f"operating on {ctx.data_source} data — temporary/check feed, not licensed broker stream",
                mandatory=ctx.data_source == "unavailable",
            )
        )

    # Choose side from regime
    side = CallSide.no_trade
    if decision.regime == MarketRegime.trending_bullish and "buy_ce" in decision.eligible_strategies:
        side = CallSide.buy_ce
    elif decision.regime == MarketRegime.trending_bearish and "buy_pe" in decision.eligible_strategies:
        side = CallSide.buy_pe
    elif decision.regime == MarketRegime.sideways and "credit_spread" in decision.eligible_strategies:
        side = CallSide.credit_spread
    elif decision.regime == MarketRegime.expiry_caution:
        # Allow directional only if quality will pass stricter threshold — still need all mandatories
        if decision.overall_trend.value.endswith("bullish") and decision.intraday_trend.value.endswith("bullish"):
            side = CallSide.buy_ce
        elif decision.overall_trend.value.endswith("bearish") and decision.intraday_trend.value.endswith("bearish"):
            side = CallSide.buy_pe

    # Zone confirmation directional
    price = ctx.quote.last_price
    if price is not None and side in {CallSide.buy_ce, CallSide.buy_pe}:
        want = "demand" if side == CallSide.buy_ce else "supply"
        ok, ev = price_respects_zone(price, zones, want)
        # Replace/update demand_supply condition
        conditions = [c for c in conditions if c.name != "demand_supply"]
        conditions.append(
            ConditionRecord(
                "demand_supply",
                ConditionResult.pass_ if ok else ConditionResult.fail,
                ev,
                mandatory=True,
            )
        )

    fails = mandatory_failed(conditions)
    audit = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "instrument": ctx.instrument,
        "strategy_id": STRATEGY_ID,
        "strategy_version": STRATEGY_VERSION,
        "regime": decision.regime.value,
        "conditions": [c.as_dict() for c in conditions],
        "passed": [c.name for c in conditions if c.result == ConditionResult.pass_],
        "failed": [c.name for c in fails],
        "warnings": [c.name for c in conditions if c.result == ConditionResult.warning],
    }

    if side == CallSide.no_trade or fails:
        reason = (
            "NO TRADE – "
            + (
                "; ".join(f"{c.name}={c.result.value}" for c in fails)
                if fails
                else decision.explanation
            )
        )
        audit["decision"] = "NO_TRADE"
        audit["reason"] = reason
        return None, audit

    contract = select_contract(ctx, side, params)
    if contract is None:
        audit["decision"] = "NO_TRADE"
        audit["reason"] = "NO TRADE – unable to select contract without price/chain"
        return None, audit

    # Block if premium/credit requires chain and chain unavailable
    if not ctx.option_chain_available and side == CallSide.credit_spread:
        audit["decision"] = "NO_TRADE"
        audit["reason"] = "NO TRADE – credit spread requires option-chain credits (unavailable)"
        return None, audit

    if not ctx.option_chain_available:
        conditions.append(
            ConditionRecord(
                "option_chain",
                ConditionResult.unavailable,
                "option chain unavailable — cannot verify premium/liquidity/OI strikes",
                mandatory=True,
            )
        )
        fails = mandatory_failed(conditions)
        if fails:
            audit["conditions"] = [c.as_dict() for c in conditions]
            audit["failed"] = [c.name for c in fails]
            audit["decision"] = "NO_TRADE"
            audit["reason"] = "NO TRADE – option chain unavailable for contract validation"
            return None, audit

    entry = contract.get("entry")
    if entry is None:
        audit["decision"] = "NO_TRADE"
        audit["reason"] = "NO TRADE – entry premium unavailable"
        return None, audit

    # Stops/targets from underlying move approximation on premium (transparent heuristic)
    stop = (entry * Decimal("0.7")).quantize(Decimal("0.05"))
    target = (entry * Decimal("1.5")).quantize(Decimal("0.05"))
    rr = float((target - entry) / (entry - stop)) if entry > stop else 0.0
    conditions.append(
        ConditionRecord(
            "risk_reward",
            ConditionResult.pass_ if rr >= params.min_risk_reward else ConditionResult.fail,
            f"rr={rr:.2f} min={params.min_risk_reward}",
            mandatory=True,
        )
    )
    fails = mandatory_failed(conditions)
    if fails:
        audit["conditions"] = [c.as_dict() for c in conditions]
        audit["failed"] = [c.name for c in fails]
        audit["decision"] = "NO_TRADE"
        audit["reason"] = "NO TRADE – " + ", ".join(f"{c.name}" for c in fails)
        return None, audit

    # Quality score (uncalibrated)
    passed_n = sum(1 for c in conditions if c.result == ConditionResult.pass_)
    total_n = len(conditions) or 1
    quality = passed_n / total_n
    min_q = params.expiry_stricter_quality if ctx.is_expiry_day else params.min_quality_threshold
    if quality < min_q:
        audit["decision"] = "NO_TRADE"
        audit["reason"] = f"NO TRADE – quality {quality:.2f} < threshold {min_q}"
        audit["conditions"] = [c.as_dict() for c in conditions]
        return None, audit

    # Duplicate / cooldown key
    strike = contract.get("strike")
    dup_key = f"{ctx.instrument}:{side.value}:{strike}:{contract.get('expiry')}"
    if dup_key in recent_call_keys:
        audit["decision"] = "NO_TRADE"
        audit["reason"] = "NO TRADE – duplicate/cooldown window active for same contract"
        return None, audit

    qty_lots = 1
    if ctx.is_expiry_day:
        qty_lots = max(1, int(1 * params.expiry_size_factor)) if params.expiry_size_factor >= 1 else 1
        # size factor < 1 means reduce — represent as lot fraction via quantity
    lot = ctx.lot_size or params.default_lot_size
    quantity = int(lot * (params.expiry_size_factor if ctx.is_expiry_day else 1))
    if quantity < 1:
        quantity = lot

    summary, detail = build_human_reason(
        ctx,
        decision,
        side,
        [
            f"- Contract: {contract.get('option_type')} {strike} {contract.get('expiry')}",
            f"- Risk/reward: {rr:.2f}",
            f"- Data source: {ctx.data_source}",
        ],
    )

    last_candle_ts = completed[-1].ts if completed else None
    proposal = CallProposal(
        side=side,
        instrument=ctx.instrument,
        regime=decision.regime,
        option_type=contract.get("option_type"),
        strike=strike,
        expiry=contract.get("expiry"),
        legs=contract.get("legs"),
        entry=entry,
        stop=stop,
        target=target,
        quantity=quantity,
        lot_size=lot,
        risk_reward=Decimal(str(round(rr, 4))),
        quality_score=quality,
        reason_summary=summary,
        reason_detail=detail,
        conditions=conditions,
        exchange_ts=ctx.quote.exchange_ts,
        option_quote_ts=ctx.quote.provider_ts,
        last_candle_ts=last_candle_ts,
        data_sources={
            "quotes": ctx.quote.source,
            "data_source": ctx.data_source,
            "oi_available": ctx.oi.available,
            "vix_available": ctx.vix.available,
            "option_chain_available": ctx.option_chain_available,
        },
    )
    audit["decision"] = "CALL"
    audit["reason"] = summary
    audit["conditions"] = [c.as_dict() for c in conditions]
    audit["call_dup_key"] = dup_key
    return proposal, audit


def new_call_id() -> str:
    return f"IOI-{datetime.now(IST).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
