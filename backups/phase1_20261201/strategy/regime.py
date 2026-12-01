"""Central market regime decision engine."""

from __future__ import annotations

from dataclasses import dataclass

from app.db.setup1_models import ConditionResult, MarketRegime, SentimentLabel, TrendLabel
from app.modules.price_action.engine import detect_patterns
from app.modules.strategy.params import Setup1Params
from app.modules.strategy.trend import classify_trend, combine_trends
from app.modules.strategy.types import ConditionRecord, MarketContext
from app.modules.strategy.zones import detect_zones, price_respects_zone


@dataclass
class RegimeDecision:
    regime: MarketRegime
    overall_trend: TrendLabel
    intraday_trend: TrendLabel
    eligible_strategies: list[str]
    conditions: list[ConditionRecord]
    explanation: str
    zones_detected: int
    patterns: list[str]


def _trend_bucket(label: TrendLabel) -> str:
    if label in {TrendLabel.bullish, TrendLabel.strong_bullish}:
        return "bull"
    if label in {TrendLabel.bearish, TrendLabel.strong_bearish}:
        return "bear"
    if label == TrendLabel.sideways:
        return "side"
    return "unc"


def decide_regime(ctx: MarketContext, params: Setup1Params) -> RegimeDecision:
    conditions: list[ConditionRecord] = []

    # Overall trend from HTF
    htf_results = []
    for tf in params.htf_timeframes:
        candles = ctx.candles_by_tf.get(tf, [])
        htf_results.append(classify_trend(candles, tf, params))
    overall, overall_ev, overall_disagree = combine_trends(
        htf_results, align_required=params.require_htf_ltf_align
    )

    itf_results = []
    for tf in params.itf_timeframes:
        candles = ctx.candles_by_tf.get(tf, [])
        itf_results.append(classify_trend(candles, tf, params))
    intraday, intra_ev, intra_disagree = combine_trends(
        itf_results, align_required=params.require_htf_ltf_align
    )

    conditions.append(
        ConditionRecord(
            "overall_trend",
            ConditionResult.fail if overall_disagree else ConditionResult.pass_,
            overall_ev,
            mandatory=True,
        )
    )
    conditions.append(
        ConditionRecord(
            "intraday_trend",
            ConditionResult.fail if intra_disagree else ConditionResult.pass_,
            intra_ev,
            mandatory=True,
        )
    )

    # Global / news — contextual filter only
    if ctx.global_sentiment == SentimentLabel.event_risk:
        conditions.append(
            ConditionRecord(
                "global_market",
                ConditionResult.warning,
                "event_risk / uncertain global context",
                mandatory=False,
            )
        )
        conditions.append(
            ConditionRecord(
                "news_risk",
                ConditionResult.fail,
                "event-risk sentiment blocks new directional calls",
                mandatory=True,
            )
        )
    else:
        conditions.append(
            ConditionRecord(
                "global_market",
                ConditionResult.pass_,
                f"sentiment={ctx.global_sentiment.value}",
                mandatory=False,
            )
        )
        risky_news = [n for n in ctx.news if n.risk_flag]
        if risky_news:
            conditions.append(
                ConditionRecord(
                    "news_risk",
                    ConditionResult.warning,
                    f"{len(risky_news)} risk-flagged items; latest={risky_news[0].title[:80]}",
                    mandatory=False,
                )
            )
        else:
            conditions.append(
                ConditionRecord(
                    "news_risk",
                    ConditionResult.pass_,
                    "no risk-flagged news in context window",
                    mandatory=False,
                )
            )

    # Zones
    all_zones = list(ctx.zones)
    for tf, candles in ctx.candles_by_tf.items():
        all_zones.extend(detect_zones(candles, tf, params))
    price = ctx.quote.last_price
    if price is None:
        conditions.append(
            ConditionRecord("demand_supply", ConditionResult.unavailable, "no last price", True)
        )
    else:
        # Prefer demand for bullish / supply for bearish later; here record confluence presence
        ok_d, ev_d = price_respects_zone(price, all_zones, "demand")
        ok_s, ev_s = price_respects_zone(price, all_zones, "supply")
        conditions.append(
            ConditionRecord(
                "demand_supply",
                ConditionResult.pass_ if (ok_d or ok_s) else ConditionResult.fail,
                f"{ev_d} | {ev_s}",
                mandatory=True,
            )
        )

    # Price action
    pa_tf = params.itf_timeframes[0] if params.itf_timeframes else "15m"
    patterns = detect_patterns(ctx.candles_by_tf.get(pa_tf, []), params)
    if patterns:
        conditions.append(
            ConditionRecord(
                "price_action",
                ConditionResult.pass_,
                "; ".join(f"{p.name}:{p.evidence}" for p in patterns),
                mandatory=True,
            )
        )
    else:
        conditions.append(
            ConditionRecord(
                "price_action",
                ConditionResult.fail,
                f"no confirmed pattern on completed {pa_tf} candles",
                mandatory=True,
            )
        )

    # OI
    if not ctx.oi.available or ctx.oi.stale:
        conditions.append(
            ConditionRecord(
                "oi_confirmation",
                ConditionResult.unavailable,
                "OI missing or stale",
                mandatory=params.oi_required_for_buy,
            )
        )
    else:
        conditions.append(
            ConditionRecord(
                "oi_confirmation",
                ConditionResult.pass_,
                f"PCR={ctx.oi.pcr} call_oi={ctx.oi.call_oi} put_oi={ctx.oi.put_oi}",
                mandatory=params.oi_required_for_buy,
            )
        )

    # VIX
    if not ctx.vix.available or ctx.vix.stale:
        conditions.append(
            ConditionRecord(
                "india_vix",
                ConditionResult.unavailable,
                "India VIX missing or stale",
                mandatory=params.vix_required,
            )
        )
    else:
        ok = ctx.vix.value is not None and ctx.vix.value <= params.vix_max_for_buy
        conditions.append(
            ConditionRecord(
                "india_vix",
                ConditionResult.pass_ if ok else ConditionResult.fail,
                f"vix={ctx.vix.value} pct={ctx.vix.pct_change} regime={ctx.vix.regime}",
                mandatory=params.vix_required,
            )
        )

    # Quote freshness / volume
    if ctx.quote.stale or ctx.quote.last_price is None:
        conditions.append(
            ConditionRecord(
                "liquidity",
                ConditionResult.unavailable,
                "quote stale or missing",
                mandatory=True,
            )
        )
    else:
        conditions.append(
            ConditionRecord(
                "liquidity",
                ConditionResult.pass_,
                f"source={ctx.quote.source} exchange_ts={ctx.quote.exchange_ts}",
                mandatory=True,
            )
        )

    # Regime classification
    ob, ib = _trend_bucket(overall), _trend_bucket(intraday)
    news_block = any(c.name == "news_risk" and c.result == ConditionResult.fail for c in conditions)

    if ctx.is_expiry_day:
        regime = MarketRegime.expiry_caution
    elif news_block or ob == "unc" or ib == "unc" or (ob != ib and ob != "side" and ib != "side"):
        regime = MarketRegime.uncertain
    elif ob == "bull" and ib == "bull":
        regime = MarketRegime.trending_bullish
    elif ob == "bear" and ib == "bear":
        regime = MarketRegime.trending_bearish
    elif ob == "side" and ib == "side":
        regime = MarketRegime.sideways
    else:
        regime = MarketRegime.uncertain

    eligible: list[str] = []
    if regime == MarketRegime.trending_bullish:
        eligible = ["buy_ce"]
    elif regime == MarketRegime.trending_bearish:
        eligible = ["buy_pe"]
    elif regime == MarketRegime.sideways and params.allow_credit_spreads:
        eligible = ["credit_spread"]
    elif regime == MarketRegime.expiry_caution:
        eligible = []  # stricter path handled in call engine with flags
    else:
        eligible = []

    explanation = (
        f"regime={regime.value}; overall={overall.value}; intraday={intraday.value}; "
        f"eligible={eligible}; expiry_day={ctx.is_expiry_day}"
    )
    return RegimeDecision(
        regime=regime,
        overall_trend=overall,
        intraday_trend=intraday,
        eligible_strategies=eligible,
        conditions=conditions,
        explanation=explanation,
        zones_detected=len(all_zones),
        patterns=[p.name for p in patterns],
    )
