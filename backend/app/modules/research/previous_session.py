"""Previous trading session structure for pre-market intelligence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from app.modules.research.cpr import CPRLevels, compute_cpr
from app.modules.strategy.types import Candle

SessionStructure = Literal["trending_up", "trending_down", "consolidating", "reversing", "unknown"]


@dataclass
class PreviousSessionReport:
    open: float
    high: float
    low: float
    close: float
    range: float
    range_pct: float
    volume: float | None
    vwap: float | None
    candle_body: float
    upper_wick: float
    lower_wick: float
    structure: SessionStructure
    structure_evidence: str
    cpr: CPRLevels
    session_date: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "range": self.range,
            "range_pct": self.range_pct,
            "volume": self.volume,
            "vwap": self.vwap,
            "candle_body": self.candle_body,
            "upper_wick": self.upper_wick,
            "lower_wick": self.lower_wick,
            "structure": self.structure,
            "structure_evidence": self.structure_evidence,
            "cpr": self.cpr.as_dict(),
            "session_date": self.session_date,
        }


def _session_vwap(intraday: list[Candle]) -> float | None:
    num = 0.0
    den = 0.0
    for c in intraday:
        typical = (c.high + c.low + c.close) / 3.0
        vol = c.volume or 0.0
        if vol <= 0:
            continue
        num += typical * vol
        den += vol
    if den <= 0:
        return None
    return num / den


def _classify_structure(o: float, h: float, l: float, c: float, range_: float) -> tuple[SessionStructure, str]:
    if range_ <= 0:
        return "unknown", "zero range"
    body = abs(c - o)
    body_frac = body / range_
    close_loc = (c - l) / range_
    # Reversal: long wick against close
    upper = h - max(o, c)
    lower = min(o, c) - l
    if body_frac < 0.35 and (upper / range_ > 0.4 or lower / range_ > 0.4):
        return "reversing", f"wick-dominant session (body_frac={body_frac:.2f})"
    if body_frac >= 0.55 and c > o and close_loc >= 0.65:
        return "trending_up", f"strong bullish body close_loc={close_loc:.2f}"
    if body_frac >= 0.55 and c < o and close_loc <= 0.35:
        return "trending_down", f"strong bearish body close_loc={close_loc:.2f}"
    if body_frac < 0.45:
        return "consolidating", f"small body vs range body_frac={body_frac:.2f}"
    if c > o:
        return "trending_up", "modest bullish close"
    if c < o:
        return "trending_down", "modest bearish close"
    return "consolidating", "doji-like session"


def analyze_previous_session(
    daily_candle: Candle | None = None,
    *,
    open_: float | None = None,
    high: float | None = None,
    low: float | None = None,
    close: float | None = None,
    volume: float | None = None,
    intraday_candles: list[Candle] | None = None,
) -> PreviousSessionReport:
    if daily_candle is not None:
        o, h, l, c = daily_candle.open, daily_candle.high, daily_candle.low, daily_candle.close
        volume = daily_candle.volume if volume is None else volume
        session_date = daily_candle.ts.date().isoformat()
    else:
        if None in (open_, high, low, close):
            raise ValueError("Provide daily_candle or open/high/low/close")
        o, h, l, c = float(open_), float(high), float(low), float(close)
        session_date = None

    range_ = h - l
    mid = (h + l) / 2.0 or 1.0
    structure, evidence = _classify_structure(o, h, l, c, range_)
    vwap = _session_vwap(intraday_candles or [])
    cpr = compute_cpr(h, l, c)
    return PreviousSessionReport(
        open=o,
        high=h,
        low=l,
        close=c,
        range=range_,
        range_pct=(range_ / mid) * 100.0,
        volume=volume,
        vwap=vwap,
        candle_body=abs(c - o),
        upper_wick=h - max(o, c),
        lower_wick=min(o, c) - l,
        structure=structure,
        structure_evidence=evidence,
        cpr=cpr,
        session_date=session_date,
    )
