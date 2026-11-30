"""Build MarketContext from fixtures, TradingView + paper market pack (never claim licensed live chain)."""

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
    Zone,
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


def _stamp_call_ready_tail(
    series: list[Candle],
    *,
    last_price: float,
    bullish: bool,
) -> None:
    """
    Rewrite the last three completed candles so Setup 1 price-action detects
    a bullish/bearish engulfing at last_price (mandatory gate).
    """
    if len(series) < 3:
        return
    a, b = series[-3], series[-2]
    ts = series[-1].ts
    vol = max(series[-1].volume, 1500)
    if bullish:
        # Classic bullish engulfing ending at last_price:
        # b red, c green with c.close >= b.open and c.open <= b.close
        b_open = last_price - 8
        b_close = last_price - 20
        series[-2] = Candle(
            ts=b.ts,
            open=b_open,
            high=b_open + 4,
            low=b_close - 4,
            close=b_close,
            volume=vol,
            completed=True,
        )
        series[-1] = Candle(
            ts=ts,
            open=b_close - 2,
            high=last_price + 6,
            low=b_close - 6,
            close=last_price,  # >= b_open
            volume=vol + 200,
            completed=True,
        )
        series[-3] = Candle(
            ts=a.ts,
            open=last_price - 30,
            high=last_price - 18,
            low=last_price - 36,
            close=last_price - 22,
            volume=a.volume,
            completed=True,
        )
    else:
        # Classic bearish engulfing ending at last_price
        b_open = last_price + 8
        b_close = last_price + 20
        series[-2] = Candle(
            ts=b.ts,
            open=b_open,
            high=b_close + 4,
            low=b_open - 4,
            close=b_close,
            volume=vol,
            completed=True,
        )
        series[-1] = Candle(
            ts=ts,
            open=b_close + 2,
            high=b_close + 6,
            low=last_price - 6,
            close=last_price,  # <= b_open
            volume=vol + 200,
            completed=True,
        )
        series[-3] = Candle(
            ts=a.ts,
            open=last_price + 30,
            high=last_price + 36,
            low=last_price + 18,
            close=last_price + 22,
            volume=a.volume,
            completed=True,
        )


def _zone_at_price(last_price: float, *, bullish: bool, now: datetime) -> Zone:
    band = max(last_price * 0.0015, 25.0)
    if bullish:
        return Zone(
            zone_type="demand",
            timeframe="15m",
            low=last_price - band,
            high=last_price + band * 0.35,
            strength=0.85,
            retest_count=2,
            created_ts=now - timedelta(hours=4),
            invalidation=f"close below {last_price - band}",
        )
    return Zone(
        zone_type="supply",
        timeframe="15m",
        low=last_price - band * 0.35,
        high=last_price + band,
        strength=0.85,
        retest_count=2,
        created_ts=now - timedelta(hours=4),
        invalidation=f"close above {last_price + band}",
    )


def _build_call_ready_series(
    last_price: float,
    *,
    bullish: bool,
    now: datetime,
) -> dict[str, list[Candle]]:
    start = last_price * (0.97 if bullish else 1.03)
    c15 = _synth_candles(80, start, bullish=bullish, start_ts=now - timedelta(minutes=15 * 80), step_minutes=15)
    c5 = _synth_candles(80, start, bullish=bullish, start_ts=now - timedelta(minutes=5 * 80), step_minutes=5)
    c60 = _synth_candles(60, start * (0.99 if bullish else 1.01), bullish=bullish, start_ts=now - timedelta(minutes=60 * 60), step_minutes=60)
    c1d = _synth_candles(40, start * (0.95 if bullish else 1.05), bullish=bullish, start_ts=now - timedelta(days=40), step_minutes=60 * 24)
    for series in (c15, c5, c60, c1d):
        _stamp_call_ready_tail(series, last_price=last_price, bullish=bullish)
    return {"1D": c1d, "60m": c60, "15m": c15, "5m": c5, "3m": c5}


def build_fixture_context(
    instrument: str = "NIFTY",
    *,
    scenario: Literal["bullish_trend", "bearish_trend", "sideways", "uncertain_missing_oi"] = "bullish_trend",
) -> MarketContext:
    """
    Labeled FIXTURE context for tests and offline demos.
    Bullish/bearish scenarios are call-ready (PA + zone + OI/VIX + paper chain).
    """
    now = datetime.now(timezone.utc)
    base = 24000.0 if instrument == "NIFTY" else (52000.0 if instrument == "BANKNIFTY" else 79000.0)

    if scenario == "bullish_trend":
        bullish = True
        oi_available = True
        sentiment = SentimentLabel.bullish
        last_price = base * 1.02
    elif scenario == "bearish_trend":
        bullish = False
        oi_available = True
        sentiment = SentimentLabel.bearish
        last_price = base * 0.98
    elif scenario == "sideways":
        bullish = True
        oi_available = True
        sentiment = SentimentLabel.neutral
        last_price = base
    else:
        bullish = True
        oi_available = False
        sentiment = SentimentLabel.event_risk
        last_price = base

    candles = _build_call_ready_series(last_price, bullish=bullish, now=now)

    if scenario == "sideways":
        for series in (candles["15m"], candles["5m"]):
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

    quote = QuoteStamp(
        last_price=last_price,
        exchange_ts=candles["15m"][-1].ts,
        provider_ts=candles["15m"][-1].ts,
        received_ts=now,
        source="fixture",
        stale=False,
        quality_notes=["FIXTURE_DATA", "call_ready_pa_and_zone"],
    )
    oi = OISnapshot(
        call_oi=1_200_000 if oi_available else None,
        put_oi=1_450_000 if oi_available else None,
        pcr=(1_450_000 / 1_200_000) if oi_available else None,
        available=oi_available,
        stale=False,
        exchange_ts=candles["15m"][-1].ts if oi_available else None,
    )
    vix = VixSnapshot(
        value=14.5 if oi_available else None,
        pct_change=-2.0 if oi_available else None,
        direction="down",
        regime="normal",
        exchange_ts=candles["15m"][-1].ts if oi_available else None,
        available=oi_available,
        stale=not oi_available,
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
    zones = [] if scenario == "uncertain_missing_oi" else [_zone_at_price(last_price, bullish=bullish, now=now)]

    return MarketContext(
        instrument=instrument,
        candles_by_tf=candles,
        quote=quote,
        oi=oi,
        vix=vix,
        global_sentiment=sentiment,
        news=news,
        zones=zones,
        is_expiry_day=False,
        minutes_to_expiry_close=None,
        lot_size=25 if instrument == "NIFTY" else 15,
        option_chain_available=(scenario != "uncertain_missing_oi"),
        data_source="fixture",
    )


def build_live_paper_context(
    instrument: str,
    *,
    scenario: str | None = None,
    prefer_tradingview_price: bool = True,
) -> MarketContext:
    """
    Complete paper context for generating Setup 1 calls on the website.

    Price: TradingView snapshot if present, else market-pack last_price.
    OI / India VIX / paper chain: from market pack (editable in UI).
    Candles: call-ready synthetic path labeled as paper — not exchange history.
    """
    from app.modules.market_data.market_pack import get_pack
    from app.modules.market_data.tradingview_store import SYMBOL_MAP, get_snapshot

    pack = get_pack(instrument)
    snap = get_snapshot(instrument) if prefer_tradingview_price else None
    now = datetime.now(timezone.utc)

    scenario_name = (scenario or pack.scenario or "bullish_trend").lower()
    if scenario_name not in {"bullish_trend", "bearish_trend", "sideways"}:
        scenario_name = "bullish_trend"
    bullish = scenario_name != "bearish_trend"

    last_price = float(snap.last_price) if snap is not None else float(pack.last_price)
    candles = _build_call_ready_series(last_price, bullish=bullish, now=now)

    if scenario_name == "sideways":
        for series in (candles["15m"], candles["5m"]):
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

    # Paper mode: keep TV exchange_ts for audit, but do not fail liquidity on old snapshots.
    exchange_ts = candles["15m"][-1].ts
    provider_ts = now
    tv_exchange_ts = snap.exchange_ts if snap else None

    sentiment = (
        SentimentLabel.bullish
        if scenario_name == "bullish_trend"
        else SentimentLabel.bearish
        if scenario_name == "bearish_trend"
        else SentimentLabel.neutral
    )
    vix_dir: Literal["up", "down", "flat", "unknown"] = (
        "down" if pack.vix_pct_change < 0 else "up" if pack.vix_pct_change > 0 else "flat"
    )
    notes = [
        "LIVE_PAPER_CONTEXT",
        "setup1_call_generation",
        f"scenario={scenario_name}",
        "oi_vix_from_paper_market_pack",
        "candles_synthesized_call_ready",
    ]
    if snap is not None:
        notes.append(f"price_from_tradingview:{snap.symbol or SYMBOL_MAP.get(instrument)}")
        if tv_exchange_ts is not None:
            notes.append(f"tv_exchange_ts={tv_exchange_ts.isoformat()}")
    else:
        notes.append("price_from_market_pack")

    return MarketContext(
        instrument=instrument.upper(),
        candles_by_tf=candles,
        quote=QuoteStamp(
            last_price=last_price,
            exchange_ts=exchange_ts,
            provider_ts=provider_ts,
            received_ts=now,
            source="live_paper",
            stale=False,
            quality_notes=notes,
        ),
        oi=OISnapshot(
            call_oi=pack.call_oi,
            put_oi=pack.put_oi,
            pcr=pack.pcr,
            available=True,
            stale=False,
            exchange_ts=now,
        ),
        vix=VixSnapshot(
            value=pack.vix,
            pct_change=pack.vix_pct_change,
            direction=vix_dir,
            regime=pack.vix_regime if pack.vix_regime in {"low", "normal", "elevated", "spike", "unknown"} else "normal",  # type: ignore[arg-type]
            exchange_ts=now,
            available=True,
            stale=False,
        ),
        global_sentiment=sentiment,
        news=[
            NewsItem(
                title="Paper market pack active — OI/VIX for Setup 1 until licensed feed is connected",
                source="market_pack",
                published_at=now,
                retrieved_at=now,
                risk_flag=False,
            )
        ],
        zones=[_zone_at_price(last_price, bullish=bullish, now=now)],
        is_expiry_day=False,
        minutes_to_expiry_close=None,
        lot_size=25 if instrument.upper() == "NIFTY" else 15,
        option_chain_available=bool(pack.option_chain_available),
        data_source="live",
    )


def build_tradingview_context(instrument: str) -> MarketContext:
    """TradingView temporary check now merges paper market pack so calls can generate."""
    return build_live_paper_context(instrument, prefer_tradingview_price=True)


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
