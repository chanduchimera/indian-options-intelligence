"""Research API: previous session, pre-market, CPR, regime (Phase 3)."""

from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.modules.research.cpr import compute_cpr
from app.modules.research.premarket import analyze_premarket
from app.modules.research.previous_session import analyze_previous_session
from app.modules.research.regime_engine import classify_market_regime
from app.modules.strategy.types import Candle

router = APIRouter(prefix="/research", tags=["research"])


class OHLC(BaseModel):
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class CandleIn(BaseModel):
    ts: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0


class PremarketRequest(BaseModel):
    previous: OHLC
    reference_open_or_preopen: float | None = None
    gift_nifty_change_pct: float | None = None
    us_change_pct: float | None = None
    asia_change_pct: float | None = None
    india_vix: float | None = None
    india_vix_change_pct: float | None = None
    scheduled_events: list[str] = Field(default_factory=list)
    news_risk: bool = False


class RegimeRequest(BaseModel):
    daily: list[CandleIn]
    m15: list[CandleIn]
    m5: list[CandleIn]
    previous: OHLC | None = None
    premarket: PremarketRequest | None = None
    india_vix: float | None = None


def _to_candle(c: CandleIn) -> Candle:
    from datetime import datetime

    ts = datetime.fromisoformat(c.ts.replace("Z", "+00:00"))
    return Candle(ts=ts, open=c.open, high=c.high, low=c.low, close=c.close, volume=c.volume, completed=True)


@router.get("/levels/{index}")
async def levels_for_index(
    index: str,
    prev_high: float = Query(...),
    prev_low: float = Query(...),
    prev_close: float = Query(...),
    prev_open: float | None = Query(None),
) -> dict:
    idx = index.upper()
    if idx not in {"NIFTY", "BANKNIFTY", "SENSEX"}:
        return {"error": "index must be NIFTY|BANKNIFTY|SENSEX"}
    cpr = compute_cpr(prev_high, prev_low, prev_close)
    prev = analyze_previous_session(
        open_=prev_open if prev_open is not None else prev_close,
        high=prev_high,
        low=prev_low,
        close=prev_close,
    )
    return {
        "index": idx,
        "previous_session": prev.as_dict(),
        "cpr": cpr.as_dict(),
        "display": {
            "previous_high": prev_high,
            "previous_low": prev_low,
            "previous_close": prev_close,
            "pivot": cpr.pivot,
            "tc": cpr.tc,
            "bc": cpr.bc,
            "r1": cpr.r1,
            "r2": cpr.r2,
            "r3": cpr.r3,
            "s1": cpr.s1,
            "s2": cpr.s2,
            "s3": cpr.s3,
        },
    }


@router.post("/premarket")
async def premarket_endpoint(body: PremarketRequest) -> dict:
    prev = analyze_previous_session(
        open_=body.previous.open,
        high=body.previous.high,
        low=body.previous.low,
        close=body.previous.close,
        volume=body.previous.volume,
    )
    report = analyze_premarket(
        prev,
        reference_open_or_preopen=body.reference_open_or_preopen,
        gift_nifty_change_pct=body.gift_nifty_change_pct,
        us_change_pct=body.us_change_pct,
        asia_change_pct=body.asia_change_pct,
        india_vix=body.india_vix,
        india_vix_change_pct=body.india_vix_change_pct,
        scheduled_events=body.scheduled_events,
        news_risk=body.news_risk,
    )
    return {"previous_session": prev.as_dict(), "premarket": report.as_dict()}


@router.post("/regime")
async def regime_endpoint(body: RegimeRequest) -> dict:
    previous = None
    premarket = None
    if body.previous:
        previous = analyze_previous_session(
            open_=body.previous.open,
            high=body.previous.high,
            low=body.previous.low,
            close=body.previous.close,
            volume=body.previous.volume,
        )
    if body.premarket:
        if previous is None:
            previous = analyze_previous_session(
                open_=body.premarket.previous.open,
                high=body.premarket.previous.high,
                low=body.premarket.previous.low,
                close=body.premarket.previous.close,
                volume=body.premarket.previous.volume,
            )
        premarket = analyze_premarket(
            previous,
            reference_open_or_preopen=body.premarket.reference_open_or_preopen,
            gift_nifty_change_pct=body.premarket.gift_nifty_change_pct,
            us_change_pct=body.premarket.us_change_pct,
            asia_change_pct=body.premarket.asia_change_pct,
            india_vix=body.premarket.india_vix,
            india_vix_change_pct=body.premarket.india_vix_change_pct,
            scheduled_events=body.premarket.scheduled_events,
            news_risk=body.premarket.news_risk,
        )
    result = classify_market_regime(
        daily_candles=[_to_candle(c) for c in body.daily],
        candles_15m=[_to_candle(c) for c in body.m15],
        candles_5m=[_to_candle(c) for c in body.m5],
        previous=previous,
        premarket=premarket,
        india_vix=body.india_vix,
    )
    return {
        "regime": result.as_dict(),
        "previous_session": previous.as_dict() if previous else None,
        "premarket": premarket.as_dict() if premarket else None,
    }
