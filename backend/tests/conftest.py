"""Pytest fixtures for Milestone 1 auth tests."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_m1.db"
os.environ["JWT_SECRET_KEY"] = "TEST_SECRET_KEY_AT_LEAST_32_CHARS_LONG!!"
os.environ["SEED_ADMIN_ON_STARTUP"] = "true"
os.environ["REDIS_ENABLED"] = "false"
os.environ["APP_ENV"] = "test"
os.environ["COOKIE_SECURE"] = "false"
os.environ["SEED_ADMIN_EMAIL"] = "admin@example.com"
os.environ["SEED_ADMIN_PASSWORD"] = "ChangeMeAdmin!234"

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_engine, get_session_factory, reset_engine
from app.modules.auth.service import seed_admin_if_needed

get_settings.cache_clear()
reset_engine()

from app.main import create_app  # noqa: E402


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    if os.path.exists("./test_m1.db"):
        os.remove("./test_m1.db")
    get_settings.cache_clear()
    reset_engine()

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    factory = get_session_factory()
    async with factory() as session:
        await seed_admin_if_needed(session)

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await engine.dispose()
    reset_engine()
    if os.path.exists("./test_m1.db"):
        os.remove("./test_m1.db")
