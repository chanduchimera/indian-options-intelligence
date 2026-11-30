"""FastAPI application entrypoint — Milestone 1."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.health import router as health_router
from app.api.router import api_router
from app.core.config import get_settings
from app.db.base import Base
from app.db import models as _auth_models  # noqa: F401
from app.db import setup1_models as _setup1_models  # noqa: F401
from app.db.session import get_engine, get_session_factory
from app.modules.auth.service import seed_admin_if_needed
from app.modules.market_data.market_pack import ensure_seeded
from app.modules.signals.service import ensure_strategy_config


@asynccontextmanager
async def lifespan(_: FastAPI):
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    ensure_seeded()
    factory = get_session_factory()
    async with factory() as session:
        await seed_admin_if_needed(session)
        await ensure_strategy_config(session)
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
