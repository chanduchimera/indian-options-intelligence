"""Build MarketContext from providers or labeled fixtures (never claim live if mock)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal

from app.db.setup1_models import SentimentLabel
from app.modules.strategy.types import (
    Candle,
    MarketContext,
    NewsItem,
    OISnapshot,
    QuoteStamp,
    VixSnapshot,
)


def _synth_candles(
    n: int,
    start: float,
    *,
    bullish: bool,
    start_ts: datetime,
    step_minutes: int,
) -> list[Candle]:
    candles: list[Candle] = []
    price = start
    ts = start_ts
    for i in range(n):
        drift = 8 if bullish else -8
        o = price
        c = price + drift + (i % 3 - 1) * 2
        h = max(o, c) + 5
        l = min(o, c) - 5
        candles.append(
            Candle(
                ts=ts,
                open=o,
                high=h,
                low=l,
                close=c,
                volume=1000 + i * 10,
                completed=True,
            )
        )
        price = c
        ts += timedelta(minutes=step_minutes)
    return candles


def build_fixture_context(
    instrument: str = "NIFTY",
    *,
    scenario: Literal["bullish_trend", "bearish_trend", "sideways", "uncertain_missing_oi"] = "bullish_trend",
) -> MarketContext:
    """
    Labeled FIXTURE context for tests and offline demos.
    Not live market data. Timestamps are synthetic but timezone-aware.
    """
    now = datetime.now(timezone.utc)
    base = 24000.0 if instrument == "NIFTY" else (52000.0 if instrument == "BANKNIFTY" else 79000.0)

    if scenario == "bullish_trend":
        bullish = True
        oi_available = True
        sentiment = SentimentLabel.bullish
    elif scenario == "bearish_trend":
        bullish = False
        oi_available = True
        sentiment = SentimentLabel.bearish
    elif scenario == "sideways":
        bullish = True
        oi_available = True
        sentiment = SentimentLabel.neutral
    else:
        bullish = True
        oi_available = False
        sentiment = SentimentLabel.event_risk

    # Build multi-TF series
    c15 = _synth_candles(80, base, bullish=bullish, start_ts=now - timedelta(minutes=15 * 80), step_minutes=15)
    c5 = _synth_candles(80, base, bullish=bullish, start_ts=now - timedelta(minutes=5 * 80), step_minutes=5)
    c60 = _synth_candles(60, base, bullish=bullish, start_ts=now - timedelta(minutes=60 * 60), step_minutes=60)
    c1d = _synth_candles(40, base, bullish=bullish, start_ts=now - timedelta(days=40), step_minutes=60 * 24)

    if scenario == "sideways":
        # Flatten last part
        for series in (c15, c5):
            last = series[-1].close
            for i in range(-20, 0):
                series[i] = Candle(
                    ts=series[i].ts,
                    open=last,
                    high=last + 3,
                    low=last - 3,
                    close=last + (1 if i % 2 == 0 else -1),
                    volume=series[i].volume,
                    completed=True,
                )

    last = c15[-1]
    quote = QuoteStamp(
        last_price=last.close,
        exchange_ts=last.ts,
        provider_ts=last.ts,
        received_ts=now,
        source="fixture",
        stale=False,
        quality_notes=["FIXTURE_DATA"],
    )
    oi = OISnapshot(
        call_oi=1_200_000 if oi_available else None,
        put_oi=1_450_000 if oi_available else None,
        pcr=(1_450_000 / 1_200_000) if oi_available else None,
        available=oi_available,
        stale=False,
        exchange_ts=last.ts if oi_available else None,
    )
    vix = VixSnapshot(
        value=14.5,
        pct_change=-2.0,
        direction="down",
        regime="normal",
        exchange_ts=last.ts,
        available=True,
        stale=False,
    )
    news = [
        NewsItem(
            title="FIXTURE: sample market note (not a real headline)",
            source="fixture",
            published_at=now - timedelta(hours=2),
            retrieved_at=now,
            risk_flag=scenario == "uncertain_missing_oi",
        )
    ]

    return MarketContext(
        instrument=instrument,
        candles_by_tf={"1D": c1d, "60m": c60, "15m": c15, "5m": c5, "3m": c5},
        quote=quote,
        oi=oi,
        vix=vix,
        global_sentiment=sentiment,
        news=news,
        zones=[],
        is_expiry_day=False,
        minutes_to_expiry_close=None,
        lot_size=25 if instrument == "NIFTY" else 15,
        option_chain_available=(scenario != "uncertain_missing_oi"),
        data_source="fixture",
    )


def empty_unavailable_context(instrument: str) -> MarketContext:
    now = datetime.now(timezone.utc)
    return MarketContext(
        instrument=instrument,
        candles_by_tf={},
        quote=QuoteStamp(None, None, None, now, "unavailable", True, ["DATA_UNAVAILABLE"]),
        oi=OISnapshot(None, None, None, available=False, stale=True),
        vix=VixSnapshot(None, None, available=False, stale=True),
        global_sentiment=SentimentLabel.event_risk,
        news=[],
        zones=[],
        is_expiry_day=False,
        minutes_to_expiry_close=None,
        lot_size=25,
        option_chain_available=False,
        data_source="unavailable",
    )
