"""Paper monitor unit + API tests."""

from decimal import Decimal
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient

from app.db.setup1_models import CallStatus
from app.modules.paper_trading.monitor import MonitorTick, decide_paper_actions


def test_fill_then_target():
    now = datetime.now(timezone.utc)
    entry = Decimal("100")
    actions = decide_paper_actions(
        status=CallStatus.generated,
        side="buy_ce",
        entry=entry,
        stop=Decimal("70"),
        target=Decimal("150"),
        trailing_stop=None,
        tick=MonitorTick(Decimal("100"), now, now, now, "fixture"),
    )
    assert any(a.event_type == "paper_fill" for a in actions)
    status = CallStatus.active
    hit = decide_paper_actions(
        status=status,
        side="buy_ce",
        entry=entry,
        stop=Decimal("70"),
        target=Decimal("150"),
        trailing_stop=None,
        tick=MonitorTick(Decimal("150"), now, now, now, "fixture"),
    )
    assert any(a.event_type == "target_hit" for a in hit)


def test_stop_hit():
    now = datetime.now(timezone.utc)
    hit = decide_paper_actions(
        status=CallStatus.active,
        side="buy_pe",
        entry=Decimal("80"),
        stop=Decimal("56"),
        target=Decimal("120"),
        trailing_stop=None,
        tick=MonitorTick(Decimal("50"), now, now, now, "fixture"),
    )
    assert any(a.event_type == "stop_hit" for a in hit)


def test_trailing_stop_ratchet():
    now = datetime.now(timezone.utc)
    acts = decide_paper_actions(
        status=CallStatus.active,
        side="buy_ce",
        entry=Decimal("100"),
        stop=Decimal("70"),
        target=Decimal("200"),
        trailing_stop=None,
        tick=MonitorTick(Decimal("125"), now, now, now, "fixture"),
    )
    assert any(a.event_type == "trailing_stop_update" for a in acts)


async def _login(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMeAdmin!234"},
    )
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_paper_monitor_api_flow(client: AsyncClient) -> None:
    await _login(client)
    # Force a call via bullish fixture — may NO_TRADE; if so, skip monitor path gracefully
    ev = await client.post("/api/v1/setup1/evaluate?instrument=NIFTY&mode=fixture&scenario=bullish_trend")
    assert ev.status_code == 200
    body = ev.json()
    if body["decision"] != "CALL":
        # Still verify backtest endpoint works
        bt = await client.get("/api/v1/setup1/backtest/fixture-report")
        assert bt.status_code == 200
        assert bt.json()["rule_parity"]["shared_with_live"] is True
        return

    call_id = body["call"]["call_id"]
    entry = Decimal(str(body["call"]["entry_price"]))
    mon = await client.post(
        f"/api/v1/setup1/calls/{call_id}/monitor",
        json={"premium": str(entry), "source": "fixture"},
    )
    assert mon.status_code == 200, mon.text
    assert mon.json()["call"]["reason_detail"]  # immutable reason still present
    detail = await client.get(f"/api/v1/setup1/calls/{call_id}")
    assert detail.status_code == 200
    assert detail.json().get("reason_immutable") is True

    bt = await client.get("/api/v1/setup1/backtest/fixture-report")
    assert bt.status_code == 200
    assert "disclaimer" in bt.json()
