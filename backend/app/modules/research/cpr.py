"""Central Pivot Range and classic floor pivots from previous-day OHLC."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CPRLevels:
    pivot: float
    bc: float  # bottom central
    tc: float  # top central
    r1: float
    r2: float
    r3: float
    s1: float
    s2: float
    s3: float
    width: float
    width_pct: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "pivot": self.pivot,
            "bc": self.bc,
            "tc": self.tc,
            "r1": self.r1,
            "r2": self.r2,
            "r3": self.r3,
            "s1": self.s1,
            "s2": self.s2,
            "s3": self.s3,
            "width": self.width,
            "width_pct": self.width_pct,
        }


def compute_cpr(prev_high: float, prev_low: float, prev_close: float) -> CPRLevels:
    pivot = (prev_high + prev_low + prev_close) / 3.0
    bc = (prev_high + prev_low) / 2.0
    tc = (pivot - bc) + pivot
    # Ensure tc >= bc visually
    top = max(tc, bc)
    bottom = min(tc, bc)
    width = abs(top - bottom)
    mid = (prev_high + prev_low) / 2.0 or 1.0
    r1 = 2 * pivot - prev_low
    s1 = 2 * pivot - prev_high
    r2 = pivot + (prev_high - prev_low)
    s2 = pivot - (prev_high - prev_low)
    r3 = prev_high + 2 * (pivot - prev_low)
    s3 = prev_low - 2 * (prev_high - pivot)
    return CPRLevels(
        pivot=pivot,
        bc=bottom,
        tc=top,
        r1=r1,
        r2=r2,
        r3=r3,
        s1=s1,
        s2=s2,
        s3=s3,
        width=width,
        width_pct=(width / mid) * 100.0,
    )


def pivot_levels(prev_high: float, prev_low: float, prev_close: float) -> dict[str, float]:
    return compute_cpr(prev_high, prev_low, prev_close).as_dict()
