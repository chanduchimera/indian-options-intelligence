"""Health and readiness endpoints."""

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    settings = get_settings()
    db_ok = False
    db_error = None
    try:
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:  # noqa: BLE001
        db_error = str(exc)

    redis_status = "disabled"
    if settings.redis_enabled:
        try:
            from redis.asyncio import Redis

            client = Redis.from_url(settings.redis_url)
            pong = await client.ping()
            await client.aclose()
            redis_status = "ok" if pong else "fail"
        except Exception as exc:  # noqa: BLE001
            redis_status = f"error: {exc}"

    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "env": settings.app_env,
        "database": {
            "ok": db_ok,
            "error": db_error,
            "dialect": "sqlite" if settings.is_sqlite else "postgres",
        },
        "redis": redis_status,
        "milestone": 1,
    }
