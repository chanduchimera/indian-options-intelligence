"""Live paper market pack + Setup 1 call generation."""

from pathlib import Path

import pytest
from httpx import AsyncClient

from app.modules.market_data import market_pack as pack_mod
from app.modules.market_data.context_builder import build_fixture_context, build_live_paper_context
from app.modules.signals.call_engine import evaluate_setup1
from app.modules.strategy.params import DEFAULT_PARAMS
from app.db.setup1_models import CallSide


@pytest.fixture(autouse=True)
def _isolate_pack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pack_mod, "STORE_PATH", tmp_path / "market_pack.json")


def test_live_paper_generates_buy_ce() -> None:
    ctx = build_live_paper_context("NIFTY", scenario="bullish_trend")
    assert ctx.data_source == "live"
    assert ctx.oi.available is True
    assert ctx.vix.available is True
    assert ctx.option_chain_available is True
    proposal, audit = evaluate_setup1(ctx, DEFAULT_PARAMS)
    assert audit["decision"] == "CALL"
    assert proposal is not None
    assert proposal.side == CallSide.buy_ce
    assert proposal.entry is not None
    assert proposal.reason_detail


def test_live_paper_generates_buy_pe() -> None:
    ctx = build_live_paper_context("BANKNIFTY", scenario="bearish_trend")
    proposal, audit = evaluate_setup1(ctx, DEFAULT_PARAMS)
    assert audit["decision"] == "CALL"
    assert proposal is not None
    assert proposal.side == CallSide.buy_pe


def test_bullish_fixture_generates_call() -> None:
    ctx = build_fixture_context("NIFTY", scenario="bullish_trend")
    proposal, audit = evaluate_setup1(ctx, DEFAULT_PARAMS)
    assert audit["decision"] == "CALL"
    assert proposal is not None
    assert proposal.side == CallSide.buy_ce


@pytest.mark.asyncio
async def test_evaluate_live_api_creates_call(client: AsyncClient) -> None:
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMeAdmin!234"},
    )
    assert login.status_code == 200, login.text

    packs = await client.get("/api/v1/market-pack")
    assert packs.status_code == 200
    assert any(p["instrument"] == "NIFTY" for p in packs.json()["packs"])

    patched = await client.patch(
        "/api/v1/market-pack/NIFTY",
        json={"scenario": "bullish_trend", "vix": 14.0, "option_chain_available": True},
    )
    assert patched.status_code == 200, patched.text

    ev = await client.post("/api/v1/setup1/evaluate?instrument=NIFTY&mode=live&scenario=bullish_trend")
    assert ev.status_code == 200, ev.text
    body = ev.json()
    assert body["decision"] == "CALL"
    assert body["data_source"] == "live"
    assert body["call"]["side"] == "buy_ce"
    assert body["call"]["call_id"]

    calls = await client.get("/api/v1/setup1/calls")
    assert calls.status_code == 200
    assert any(c["call_id"] == body["call"]["call_id"] for c in calls.json())
