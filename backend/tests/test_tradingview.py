"""TradingView temporary market-data check tests."""

from pathlib import Path

import pytest
from httpx import AsyncClient

from app.modules.market_data.context_builder import build_tradingview_context
from app.modules.market_data import tradingview_store as tv_store
from app.modules.market_data.tradingview_store import (
    TradingViewSnapshot,
    parse_tradingview_payload,
    save_snapshot,
)


@pytest.fixture(autouse=True)
def _isolate_tv_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "tradingview_snapshots.json"
    monkeypatch.setattr(tv_store, "STORE_PATH", path)


def test_parse_and_build_context_from_snapshot() -> None:
    snap = parse_tradingview_payload(
        {
            "instrument": "NIFTY",
            "symbol": "NSE:NIFTY",
            "last_price": 24150.25,
            "exchange_ts": "2026-11-30T10:35:00+05:30",
        }
    )
    save_snapshot(snap)
    ctx = build_tradingview_context("NIFTY")
    assert ctx.data_source == "tradingview"
    assert ctx.quote.last_price == 24150.25
    assert ctx.oi.available is False
    assert ctx.vix.available is False
    assert ctx.candles_by_tf["5m"][-1].close == 24150.25


def test_missing_snapshot_stays_tradingview_labeled() -> None:
    ctx = build_tradingview_context("BANKNIFTY")
    assert ctx.data_source == "tradingview"
    assert "TRADINGVIEW_NO_SNAPSHOT" in (ctx.quote.quality_notes or [])


@pytest.mark.asyncio
async def test_snapshot_and_evaluate_api(client: AsyncClient) -> None:
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMeAdmin!234"},
    )
    assert login.status_code == 200, login.text

    created = await client.post(
        "/api/v1/tradingview/snapshots",
        json={
            "instrument": "NIFTY",
            "symbol": "NSE:NIFTY",
            "last_price": 24000.5,
            "exchange_ts": "2026-11-30T10:35:00+05:30",
            "note": "test",
        },
    )
    assert created.status_code == 200, created.text
    assert created.json()["ok"] is True

    listed = await client.get("/api/v1/tradingview/snapshots")
    assert listed.status_code == 200
    assert any(s["instrument"] == "NIFTY" for s in listed.json()["snapshots"])

    # Without OI/VIX, Setup 1 should prefer NO TRADE rather than inventing a call.
    ev = await client.post("/api/v1/setup1/evaluate?instrument=NIFTY&mode=tradingview")
    assert ev.status_code == 200, ev.text
    body = ev.json()
    assert body["data_source"] == "tradingview"
    assert body["decision"] == "NO_TRADE"


@pytest.mark.asyncio
async def test_webhook_accepts_json(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/tradingview/webhook",
        json={"symbol": "NSE:BANKNIFTY", "close": 51234.0, "interval": "5"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["instrument"] == "BANKNIFTY"
    assert r.json()["last_price"] == 51234.0


def test_snapshot_roundtrip_dataclass() -> None:
    snap = TradingViewSnapshot.from_dict(
        {
            "instrument": "sensex",
            "symbol": "BSE:SENSEX",
            "last_price": 80000,
            "received_ts": "2026-11-30T05:00:00+00:00",
        }
    )
    assert snap.instrument == "SENSEX"
    assert snap.to_dict()["last_price"] == 80000.0
