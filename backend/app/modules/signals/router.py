"""Setup 1 HTTP API — regime, calls, paper monitor, alerts, backtest."""

from decimal import Decimal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.core.deps import CurrentUser, DbSession
from app.modules.backtesting.harness import run_fixture_backtest_report
from app.modules.paper_trading import service as paper_service
from app.modules.signals import service as signals_service

router = APIRouter(prefix="/setup1", tags=["setup1"])


class MonitorBody(BaseModel):
    premium: Decimal = Field(..., gt=0)
    source: str = "fixture"
    exchange_ts: str | None = None


class ExitBody(BaseModel):
    premium: Decimal = Field(..., gt=0)
    reason: str = "Manual paper exit"


@router.get("/overview")
async def market_overview(
    user: CurrentUser,
    db: DbSession,
    instrument: str = Query("NIFTY"),
    mode: str = Query("live", description="live|tradingview|fixture|mock|kite"),
    scenario: str = Query("bullish_trend"),
) -> dict:
    _ = user
    return await signals_service.overview(db, instrument.upper(), mode, scenario)


@router.post("/evaluate")
async def evaluate(
    user: CurrentUser,
    db: DbSession,
    instrument: str = Query("NIFTY"),
    mode: str = Query("live"),
    scenario: str = Query("bullish_trend"),
) -> dict:
    _ = user
    return await signals_service.run_evaluation(
        db, instrument=instrument.upper(), mode=mode, scenario=scenario
    )


@router.get("/calls")
async def calls(user: CurrentUser, db: DbSession, limit: int = 50) -> list[dict]:
    _ = user
    return await signals_service.list_calls(db, limit=limit)


@router.get("/calls/active")
async def calls_active(user: CurrentUser, db: DbSession) -> list[dict]:
    _ = user
    return await paper_service.active_calls(db)


@router.get("/calls/{call_id}")
async def call_detail(call_id: str, user: CurrentUser, db: DbSession) -> dict:
    _ = user
    data = await paper_service.get_call_with_events(db, call_id)
    if not data:
        return {"error": "not_found"}
    return data


@router.post("/calls/{call_id}/monitor")
async def monitor_call(call_id: str, body: MonitorBody, user: CurrentUser, db: DbSession) -> dict:
    _ = user
    from datetime import datetime

    exchange_ts = datetime.fromisoformat(body.exchange_ts.replace("Z", "+00:00")) if body.exchange_ts else None
    return await paper_service.monitor_call(
        db,
        call_id,
        premium=body.premium,
        exchange_ts=exchange_ts,
        source=body.source,
    )


@router.post("/calls/{call_id}/exit")
async def exit_call(call_id: str, body: ExitBody, user: CurrentUser, db: DbSession) -> dict:
    _ = user
    return await paper_service.manual_exit(db, call_id, premium=body.premium, reason=body.reason)


@router.get("/no-trades")
async def no_trades(user: CurrentUser, db: DbSession, limit: int = 50) -> list[dict]:
    _ = user
    return await signals_service.list_no_trades(db, limit=limit)


@router.get("/alerts")
async def alerts(user: CurrentUser, db: DbSession, limit: int = 100) -> list[dict]:
    _ = user
    return await paper_service.list_alerts(db, limit=limit)


@router.get("/strategy")
async def strategy_config(user: CurrentUser, db: DbSession) -> dict:
    _ = user
    cfg = await signals_service.ensure_strategy_config(db)
    import json

    return {
        "strategy_id": cfg.strategy_id,
        "version": cfg.version,
        "name": cfg.name,
        "is_active": cfg.is_active,
        "params": json.loads(cfg.params_json),
    }


@router.get("/data-health")
async def data_health(user: CurrentUser, db: DbSession) -> dict:
    _ = user
    from sqlalchemy import select

    from app.db.setup1_models import DataFeedHealth

    rows = (await db.execute(select(DataFeedHealth))).scalars().all()
    return {
        "providers": [
            {
                "provider": r.provider,
                "status": r.status,
                "last_ok_at": r.last_ok_at.isoformat() if r.last_ok_at else None,
                "last_error": r.last_error,
            }
            for r in rows
        ],
        "policy": {
            "default_mode": "live_paper_market_pack",
            "call_generation": "setup1_regime_options",
            "oi_vix_source": "paper_market_pack_until_broker_feed",
            "temporary_price_check": "tradingview_widgets_plus_snapshots",
            "preferred_broker_later": "zerodha_kite_connect_when_configured",
            "offline_modes": ["live", "tradingview", "fixture", "mock"],
            "nse_scraping": "forbidden",
            "tradingview_scraping": "forbidden",
        },
    }


@router.get("/backtest/fixture-report")
async def backtest_fixture_report(user: CurrentUser) -> dict:
    _ = user
    return run_fixture_backtest_report()
