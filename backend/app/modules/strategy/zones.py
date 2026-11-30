"""Demand/supply zone detection on completed candles (no lookahead)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.modules.indicators.engine import last_completed
from app.modules.strategy.params import Setup1Params
from app.modules.strategy.types import Candle, Zone


def detect_zones(candles: list[Candle], timeframe: str, params: Setup1Params) -> list[Zone]:
    completed = last_completed(candles)[-params.zone_lookback :]
    zones: list[Zone] = []
    if len(completed) < 10:
        return zones

    # Swing pivots: local min/max using 2-bar confirmation (no future bars beyond i+2 at time i+2)
    for i in range(2, len(completed) - 2):
        window = completed[i - 2 : i + 3]
        mid = completed[i]
        if mid.low == min(c.low for c in window):
            # Demand: reaction count = later touches within band
            band_low, band_high = mid.low, mid.low + (mid.high - mid.low) * 0.5 + 1e-9
            retests = sum(
                1
                for c in completed[i + 1 :]
                if c.low <= band_high and c.high >= band_low
            )
            impulse = abs(completed[i + 1].close - mid.low) if i + 1 < len(completed) else 0
            strength = min(1.0, 0.2 * retests + 0.1 * (impulse / max(mid.close, 1)))
            if strength >= params.zone_min_strength:
                zones.append(
                    Zone(
                        zone_type="demand",
                        timeframe=timeframe,
                        low=band_low,
                        high=band_high,
                        strength=strength,
                        retest_count=retests,
                        created_ts=mid.ts if mid.ts.tzinfo else mid.ts.replace(tzinfo=timezone.utc),
                        invalidation=f"close below {band_low}",
                    )
                )
        if mid.high == max(c.high for c in window):
            band_high, band_low = mid.high, mid.high - (mid.high - mid.low) * 0.5
            retests = sum(
                1
                for c in completed[i + 1 :]
                if c.high >= band_low and c.low <= band_high
            )
            impulse = abs(mid.high - completed[i + 1].close) if i + 1 < len(completed) else 0
            strength = min(1.0, 0.2 * retests + 0.1 * (impulse / max(mid.close, 1)))
            if strength >= params.zone_min_strength:
                zones.append(
                    Zone(
                        zone_type="supply",
                        timeframe=timeframe,
                        low=band_low,
                        high=band_high,
                        strength=strength,
                        retest_count=retests,
                        created_ts=mid.ts if mid.ts.tzinfo else mid.ts.replace(tzinfo=timezone.utc),
                        invalidation=f"close above {band_high}",
                    )
                )

    # Previous day H/L as structural zones if daily available length allows
    if timeframe in {"1D", "D"} and len(completed) >= 2:
        prev = completed[-2]
        zones.append(
            Zone("supply", timeframe, prev.high * 0.999, prev.high, 0.7, 0, prev.ts, "PDH break")
        )
        zones.append(
            Zone("demand", timeframe, prev.low, prev.low * 1.001, 0.7, 0, prev.ts, "PDL break")
        )

    # Keep strongest few
    zones.sort(key=lambda z: z.strength, reverse=True)
    return zones[:12]


def price_respects_zone(price: float, zones: list[Zone], want: str) -> tuple[bool, str]:
    relevant = [z for z in zones if z.zone_type == want]
    for z in relevant:
        if z.low <= price <= z.high or (want == "demand" and abs(price - z.high) / max(price, 1) < 0.002):
            return True, f"{want} zone {z.low:.2f}-{z.high:.2f} tf={z.timeframe} strength={z.strength:.2f}"
    return False, f"no active {want} zone confluence at price={price}"
