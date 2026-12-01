"""Historical candle helpers with explicit Path A limitations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.modules.market_data.kite.client import KiteClient
from app.modules.market_data.kite.instruments import KNOWN_LIMITATIONS
from app.modules.strategy.types import Candle


VALID_INTERVALS = {
    "minute",
    "3minute",
    "5minute",
    "10minute",
    "15minute",
    "30minute",
    "60minute",
    "day",
}


@dataclass
class HistoricalResult:
    candles: list[Candle]
    raw_count: int
    interval: str
    instrument_token: int | str
    oi_included: bool
    continuous: bool
    limitations: list[str]
    source: str = "kite"

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "instrument_token": self.instrument_token,
            "interval": self.interval,
            "raw_count": self.raw_count,
            "oi_included": self.oi_included,
            "continuous": self.continuous,
            "limitations": self.limitations,
            "candles": [
                {
                    "ts": c.ts.isoformat(),
                    "open": c.open,
                    "high": c.high,
                    "low": c.low,
                    "close": c.close,
                    "volume": c.volume,
                    "oi": getattr(c, "oi", None),
                }
                for c in self.candles
            ],
        }


def _parse_ts(value: str) -> datetime:
    # e.g. 2017-12-15T09:15:00+0530
    cleaned = value.replace("+0530", "+05:30")
    return datetime.fromisoformat(cleaned)


@dataclass
class CandleWithOI(Candle):
    oi: float | None = None


def fetch_candles(
    client: KiteClient,
    instrument_token: int | str,
    interval: str,
    start: datetime,
    end: datetime,
    *,
    oi: bool = False,
    continuous: bool = False,
    kind: str = "index",
) -> HistoricalResult:
    if interval not in VALID_INTERVALS:
        raise ValueError(f"Unsupported interval {interval}; expected one of {sorted(VALID_INTERVALS)}")

    limitations = list(KNOWN_LIMITATIONS)
    if continuous and interval != "day":
        limitations.append("continuous=1 is only meaningful for day futures candles on Kite.")
    if kind == "option":
        limitations.append(
            "Option historical candles exist only while the contract is live; "
            "do not treat empty history as zero trades."
        )

    if not client.configured:
        return HistoricalResult(
            candles=[],
            raw_count=0,
            interval=interval,
            instrument_token=instrument_token,
            oi_included=oi,
            continuous=continuous,
            limitations=limitations + ["Kite not configured — returned empty (mock fallback)."],
        )

    raw = client.get_historical(
        instrument_token,
        interval,
        start,
        end,
        continuous=continuous,
        oi=oi,
    )
    candles: list[Candle] = []
    for row in raw:
        # [ts, o, h, l, c, volume] or + oi
        ts = _parse_ts(row[0])
        o, h, l, c, vol = map(float, row[1:6])
        oi_val = float(row[6]) if oi and len(row) > 6 else None
        candles.append(CandleWithOI(ts=ts, open=o, high=h, low=l, close=c, volume=vol, completed=True, oi=oi_val))

    if kind == "option" and not candles:
        limitations.append("Empty candle list for option token — likely expired or unavailable on Kite.")

    return HistoricalResult(
        candles=candles,
        raw_count=len(raw),
        interval=interval,
        instrument_token=instrument_token,
        oi_included=oi,
        continuous=continuous,
        limitations=limitations,
    )
