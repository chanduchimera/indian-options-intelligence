"""Setup 1 HTTP API — regime overview, evaluate, calls, no-trades, health."""

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.modules.signals import service as signals_service

router = APIRouter(prefix="/setup1", tags=["setup1"])


@router.get("/overview")
async def market_overview(
    user: CurrentUser,
    db: DbSession,
    instrument: str = Query("NIFTY"),
    mode: str = Query("fixture", description="fixture|mock|kite"),
    scenario: str = Query("bullish_trend"),
) -> dict:
    _ = user
    return await signals_service.overview(db, instrument.upper(), mode, scenario)


@router.post("/evaluate")
async def evaluate(
    user: CurrentUser,
    db: DbSession,
    instrument: str = Query("NIFTY"),
    mode: str = Query("fixture"),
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


@router.get("/calls/{call_id}")
async def call_detail(call_id: str, user: CurrentUser, db: DbSession) -> dict:
    _ = user
    data = await signals_service.get_call(db, call_id)
    if not data:
        return {"error": "not_found"}
    return data


@router.get("/no-trades")
async def no_trades(user: CurrentUser, db: DbSession, limit: int = 50) -> list[dict]:
    _ = user
    return await signals_service.list_no_trades(db, limit=limit)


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
            "nse_scraping": "forbidden",
            "preferred_live": "zerodha_kite_connect_when_configured",
            "offline_modes": ["fixture", "mock"],
        },
    }
