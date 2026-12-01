"""Unit tests for Path A Kite helpers and Phase 3 research engines (no network)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.modules.market_data.kite.client import KiteClient, KiteClientError
from app.modules.market_data.kite.credentials import KiteCredentials
from app.modules.market_data.kite.historical import fetch_candles
from app.modules.market_data.kite.instruments import find_index, nearest_future, option_chain_slice
from app.modules.research.cpr import compute_cpr
from app.modules.research.premarket import analyze_premarket
from app.modules.research.previous_session import analyze_previous_session
from app.modules.research.regime_engine import classify_market_regime
from app.modules.strategy.types import Candle


def test_credentials_status_without_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in (
        "APP_KITE_API_KEY",
        "APP_KITE_API_SECRET",
        "APP_KITE_ACCESS_TOKEN",
        "KITE_API_KEY",
        "KITE_API_SECRET",
        "KITE_ACCESS_TOKEN",
    ):
        monkeypatch.delenv(k, raising=False)
    from app.modules.market_data.kite.credentials import load_kite_credentials

    c = load_kite_credentials()
    assert c.market_data_ready is False
    assert c.status_dict()["api_key_present"] is False


def test_find_index_and_future_from_csv_rows() -> None:
    rows = [
        {
            "instrument_token": "256265",
            "tradingsymbol": "NIFTY 50",
            "name": "NIFTY 50",
            "expiry": "",
            "strike": "0",
            "tick_size": "0.05",
            "lot_size": "1",
            "instrument_type": "EQ",
            "segment": "INDICES",
            "exchange": "NSE",
        },
        {
            "instrument_token": "123",
            "tradingsymbol": "NIFTY25DECFUT",
            "name": "NIFTY",
            "expiry": "2025-12-30",
            "strike": "0",
            "tick_size": "0.05",
            "lot_size": "25",
            "instrument_type": "FUT",
            "segment": "NFO-FUT",
            "exchange": "NFO",
        },
        {
            "instrument_token": "111",
            "tradingsymbol": "NIFTY25DEC24000CE",
            "name": "NIFTY",
            "expiry": "2025-12-30",
            "strike": "24000",
            "tick_size": "0.05",
            "lot_size": "25",
            "instrument_type": "CE",
            "segment": "NFO-OPT",
            "exchange": "NFO",
        },
        {
            "instrument_token": "112",
            "tradingsymbol": "NIFTY25DEC24100CE",
            "name": "NIFTY",
            "expiry": "2025-12-30",
            "strike": "24100",
            "tick_size": "0.05",
            "lot_size": "25",
            "instrument_type": "CE",
            "segment": "NFO-OPT",
            "exchange": "NFO",
        },
        {
            "instrument_token": "113",
            "tradingsymbol": "NIFTY25DEC24000PE",
            "name": "NIFTY",
            "expiry": "2025-12-30",
            "strike": "24000",
            "tick_size": "0.05",
            "lot_size": "25",
            "instrument_type": "PE",
            "segment": "NFO-OPT",
            "exchange": "NFO",
        },
    ]
    idx = find_index(rows, "NIFTY")
    assert idx is not None and idx.instrument_token == 256265
    fut = nearest_future(rows, "NIFTY", as_of=__import__("datetime").date(2025, 12, 1))
    assert fut is not None and fut.kind == "future"
    chain = option_chain_slice(rows, "NIFTY", expiry="2025-12-30", spot=24020, strikes_each_side=1)
    assert len(chain) >= 2
    assert all(o.strike is not None for o in chain)


def test_historical_empty_when_unconfigured() -> None:
    client = KiteClient(KiteCredentials(None, None, None))
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    end = datetime(2025, 1, 2, tzinfo=timezone.utc)
    result = fetch_candles(client, 256265, "5minute", start, end, oi=True, kind="index")
    assert result.raw_count == 0
    assert any("not configured" in x.lower() for x in result.limitations)


def test_kite_client_quote_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "Authorization" in request.headers
        return httpx.Response(200, json={"status": "success", "data": {"NSE:NIFTY 50": {"last_price": 24100}}})

    transport = httpx.MockTransport(handler)
    client = KiteClient(
        KiteCredentials(api_key="k", api_secret="s", access_token="t"),
        transport=transport,
    )
    data = client.get_quote("NSE:NIFTY 50")
    assert data["NSE:NIFTY 50"]["last_price"] == 24100


def test_kite_client_error_on_missing_creds() -> None:
    client = KiteClient(KiteCredentials(None, None, None))
    with pytest.raises(KiteClientError):
        client.get_quote("NSE:NIFTY 50")


def test_cpr_and_previous_session() -> None:
    cpr = compute_cpr(24100, 23800, 24000)
    assert cpr.tc >= cpr.bc
    assert cpr.pivot > 0
    prev = analyze_previous_session(open_=23900, high=24100, low=23800, close=24050, volume=1e6)
    assert prev.structure in {"trending_up", "trending_down", "consolidating", "reversing", "unknown"}
    assert "pivot" in prev.cpr.as_dict()


def test_premarket_no_continuation_assumption() -> None:
    prev = analyze_previous_session(open_=100, high=110, low=95, close=108)
    report = analyze_premarket(
        prev,
        reference_open_or_preopen=112,
        gift_nifty_change_pct=0.4,
        us_change_pct=-0.2,
        scheduled_events=["RBI policy"],
    )
    assert report.continuation_assumed is False
    assert report.gap_direction == "up"
    assert report.expected_volatility == "event"


def _series(start: float, n: int, drift: float) -> list[Candle]:
    out: list[Candle] = []
    ts = datetime(2025, 1, 2, 3, 45, tzinfo=timezone.utc)
    px = start
    for i in range(n):
        o = px
        c = px + drift
        out.append(Candle(ts=ts, open=o, high=max(o, c) + 2, low=min(o, c) - 2, close=c, volume=1000 + i, completed=True))
        px = c
        ts += timedelta(minutes=5)
    return out


def test_regime_requires_pa_gate() -> None:
    bull = _series(24000, 60, 3)
    prev = analyze_previous_session(open_=23800, high=23950, low=23700, close=23900)
    result = classify_market_regime(
        daily_candles=bull[::12],
        candles_15m=bull[::3],
        candles_5m=bull,
        previous=prev,
        india_vix=13,
    )
    assert result.requires_price_action_confirmation is True
    assert 0 <= result.confidence <= 100
    assert result.regime in {"BULLISH", "BEARISH", "SIDEWAYS", "HIGH_VOLATILITY_EVENT", "UNCERTAIN"}
