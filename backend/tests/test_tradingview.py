"""TradingView temporary market-data check tests."""

from pathlib import Path

import pytest
from httpx import AsyncClient

from app.modules.market_data.context_builder import build_tradingview_context
from app.modules.market_data import market_pack as pack_mod
from app.modules.market_data import tradingview_store as tv_store
from app.modules.market_data.tradingview_store import (
    TradingViewSnapshot,
    parse_tradingview_payload,
    save_snapshot,
)


@pytest.fixture(autouse=True)
def _isolate_stores(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tv_store, "STORE_PATH", tmp_path / "tradingview_snapshots.json")
    monkeypatch.setattr(pack_mod, "STORE_PATH", tmp_path / "market_pack.json")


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
    assert ctx.data_source == "live"
    assert ctx.quote.last_price == 24150.25
    assert ctx.oi.available is True
    assert ctx.vix.available is True
    assert ctx.candles_by_tf["5m"][-1].close == 24150.25


def test_missing_snapshot_uses_market_pack_price() -> None:
    ctx = build_tradingview_context("BANKNIFTY")
    assert ctx.data_source == "live"
    assert ctx.quote.last_price is not None
    assert ctx.oi.available is True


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

    await client.patch(
        "/api/v1/market-pack/NIFTY",
        json={"scenario": "bullish_trend", "vix": 13.5, "option_chain_available": True},
    )
    ev = await client.post("/api/v1/setup1/evaluate?instrument=NIFTY&mode=live&scenario=bullish_trend")
    assert ev.status_code == 200, ev.text
    body = ev.json()
    assert body["data_source"] == "live"
    assert body["decision"] == "CALL", body.get("audit")
    assert body["call"]["call_id"]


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
