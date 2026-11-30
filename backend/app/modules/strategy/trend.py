"""Overall and intraday trend classification."""

from __future__ import annotations

from dataclasses import dataclass

from app.db.setup1_models import TrendLabel
from app.modules.indicators.engine import adx, atr, ema, last_completed, vwap
from app.modules.strategy.params import Setup1Params
from app.modules.strategy.types import Candle


@dataclass
class TrendResult:
    label: TrendLabel
    timeframe: str
    adx: float | None
    ema_fast: float | None
    ema_slow: float | None
    structure: str
    evidence: str


def _structure(candles: list[Candle]) -> str:
    if len(candles) < 5:
        return "insufficient"
    highs = [c.high for c in candles[-5:]]
    lows = [c.low for c in candles[-5:]]
    hh = highs[-1] > max(highs[:-1])
    hl = lows[-1] > min(lows[:-1]) and lows[-1] > lows[0]
    ll = lows[-1] < min(lows[:-1])
    lh = highs[-1] < max(highs[:-1]) and highs[-1] < highs[0]
    if hh and hl:
        return "hh_hl"
    if ll and lh:
        return "lh_ll"
    return "mixed"


def classify_trend(candles: list[Candle], timeframe: str, params: Setup1Params) -> TrendResult:
    completed = last_completed(candles)
    if len(completed) < max(params.ema_slow, params.adx_period) + 2:
        return TrendResult(
            label=TrendLabel.transition,
            timeframe=timeframe,
            adx=None,
            ema_fast=None,
            ema_slow=None,
            structure="insufficient",
            evidence=f"{timeframe}: insufficient completed candles",
        )
    closes = [c.close for c in completed]
    ef = ema(closes, params.ema_fast)
    es = ema(closes, params.ema_slow)
    ax = adx(completed, params.adx_period)
    atrs = atr(completed, params.atr_period)
    vw = vwap(completed)
    i = len(completed) - 1
    ema_f, ema_s, adx_v = ef[i], es[i], ax[i]
    struct = _structure(completed)
    atr_v = atrs[i]
    vwap_v = vw[i]
    price = closes[i]

    evidence_parts = [
        f"tf={timeframe}",
        f"close={price:.2f}",
        f"ema{params.ema_fast}={ema_f}",
        f"ema{params.ema_slow}={ema_s}",
        f"adx={adx_v}",
        f"structure={struct}",
        f"vwap={vwap_v}",
        f"atr={atr_v}",
    ]
    evidence = "; ".join(str(p) for p in evidence_parts)

    if ema_f is None or ema_s is None or adx_v is None:
        return TrendResult(TrendLabel.transition, timeframe, adx_v, ema_f, ema_s, struct, evidence)

    bullish_stack = ema_f > ema_s and price > (vwap_v or price)
    bearish_stack = ema_f < ema_s and price < (vwap_v or price)

    if adx_v >= params.adx_strong and bullish_stack and struct == "hh_hl":
        label = TrendLabel.strong_bullish
    elif adx_v >= params.adx_trend_min and bullish_stack:
        label = TrendLabel.bullish
    elif adx_v >= params.adx_strong and bearish_stack and struct == "lh_ll":
        label = TrendLabel.strong_bearish
    elif adx_v >= params.adx_trend_min and bearish_stack:
        label = TrendLabel.bearish
    elif adx_v < params.adx_trend_min:
        label = TrendLabel.sideways
    else:
        label = TrendLabel.transition

    return TrendResult(label, timeframe, adx_v, ema_f, ema_s, struct, evidence)


def combine_trends(results: list[TrendResult], *, align_required: bool) -> tuple[TrendLabel, str, bool]:
    """Combine multi-TF results into one label + disagreement flag."""
    if not results:
        return TrendLabel.transition, "no trend results", True
    labels = [r.label for r in results]
    bullish = {TrendLabel.bullish, TrendLabel.strong_bullish}
    bearish = {TrendLabel.bearish, TrendLabel.strong_bearish}
    disagree = bool(set(labels) & bullish) and bool(set(labels) & bearish)
    if disagree and align_required:
        return TrendLabel.transition, "HTF/LTF disagreement", True
    # Prefer strongest directional agreement
    if all(l in bullish | {TrendLabel.sideways} for l in labels) and any(l in bullish for l in labels):
        label = TrendLabel.strong_bullish if any(l == TrendLabel.strong_bullish for l in labels) else TrendLabel.bullish
        return label, "; ".join(r.evidence for r in results), False
    if all(l in bearish | {TrendLabel.sideways} for l in labels) and any(l in bearish for l in labels):
        label = TrendLabel.strong_bearish if any(l == TrendLabel.strong_bearish for l in labels) else TrendLabel.bearish
        return label, "; ".join(r.evidence for r in results), False
    if all(l == TrendLabel.sideways for l in labels):
        return TrendLabel.sideways, "; ".join(r.evidence for r in results), False
    return TrendLabel.transition, "; ".join(r.evidence for r in results), True
