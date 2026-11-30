"""Setup 1 API integration tests (authenticated)."""

import pytest
from httpx import AsyncClient


async def _login(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMeAdmin!234"},
    )
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_overview_requires_auth(client: AsyncClient) -> None:
    r = await client.get("/api/v1/setup1/overview")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_evaluate_fixture_and_no_trade_scenario(client: AsyncClient) -> None:
    await _login(client)
    ov = await client.get("/api/v1/setup1/overview?instrument=NIFTY&mode=fixture&scenario=bullish_trend")
    assert ov.status_code == 200
    body = ov.json()
    assert body["data_source"] == "fixture"
    assert "regime" in body

    ev = await client.post(
        "/api/v1/setup1/evaluate?instrument=NIFTY&mode=fixture&scenario=uncertain_missing_oi"
    )
    assert ev.status_code == 200
    data = ev.json()
    assert data["decision"] == "NO_TRADE"
    assert "NO TRADE" in data["audit"]["reason"]

    nt = await client.get("/api/v1/setup1/no-trades")
    assert nt.status_code == 200
    assert isinstance(nt.json(), list)
    assert len(nt.json()) >= 1


@pytest.mark.asyncio
async def test_strategy_config_endpoint(client: AsyncClient) -> None:
    await _login(client)
    r = await client.get("/api/v1/setup1/strategy")
    assert r.status_code == 200
    assert r.json()["strategy_id"] == "setup1_regime_options"
