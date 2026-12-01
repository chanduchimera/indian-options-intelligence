"""Configurable price-action pattern detection on completed candles."""

from __future__ import annotations

from dataclasses import dataclass

from app.modules.indicators.engine import last_completed, vwap
from app.modules.strategy.params import Setup1Params
from app.modules.strategy.types import Candle


@dataclass
class PatternHit:
    name: str
    direction: str  # bullish|bearish|neutral
    evidence: str
    candle_ts: str


def detect_patterns(candles: list[Candle], params: Setup1Params) -> list[PatternHit]:
    completed = last_completed(candles)
    if params.confirm_on_closed_candle:
        completed = [c for c in completed if c.completed]
    if len(completed) < 3:
        return []
    hits: list[PatternHit] = []
    a, b, c = completed[-3], completed[-2], completed[-1]
    vw = vwap(completed)
    vwap_now = vw[-1]

    # Engulfing
    if b.close < b.open and c.close > c.open and c.close >= b.open and c.open <= b.close:
        hits.append(
            PatternHit(
                "bullish_engulfing",
                "bullish",
                f"engulfing at {c.close}",
                c.ts.isoformat(),
            )
        )
    if b.close > b.open and c.close < c.open and c.close <= b.open and c.open >= b.close:
        hits.append(
            PatternHit(
                "bearish_engulfing",
                "bearish",
                f"engulfing at {c.close}",
                c.ts.isoformat(),
            )
        )

    # Pin bar
    body = abs(c.close - c.open)
    upper = c.high - max(c.close, c.open)
    lower = min(c.close, c.open) - c.low
    if lower > body * 2 and upper < body:
        hits.append(PatternHit("bullish_pin", "bullish", f"lower wick={lower:.2f}", c.ts.isoformat()))
    if upper > body * 2 and lower < body:
        hits.append(PatternHit("bearish_pin", "bearish", f"upper wick={upper:.2f}", c.ts.isoformat()))

    # Breakout + retest (simple): prior high broken then close back above
    prior_high = max(a.high, b.high)
    prior_low = min(a.low, b.low)
    if b.high > prior_high and c.low <= prior_high <= c.close:
        hits.append(
            PatternHit("breakout_retest", "bullish", f"retest PDH-like {prior_high:.2f}", c.ts.isoformat())
        )
    if b.low < prior_low and c.high >= prior_low >= c.close:
        hits.append(
            PatternHit("breakdown_retest", "bearish", f"retest PDL-like {prior_low:.2f}", c.ts.isoformat())
        )

    # VWAP reclaim / rejection
    if vwap_now is not None:
        if b.close < vwap_now <= c.close:
            hits.append(PatternHit("vwap_reclaim", "bullish", f"vwap={vwap_now:.2f}", c.ts.isoformat()))
        if b.close > vwap_now >= c.close:
            hits.append(PatternHit("vwap_rejection", "bearish", f"vwap={vwap_now:.2f}", c.ts.isoformat()))

    return hits
