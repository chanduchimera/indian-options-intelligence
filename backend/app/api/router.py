"""Aggregate API router."""

from fastapi import APIRouter

from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.market_data.kite_router import router as kite_router
from app.modules.market_data.market_pack_router import router as market_pack_router
from app.modules.market_data.tradingview_router import router as tradingview_router
from app.modules.research.router import router as research_router
from app.modules.signals.router import router as setup1_router
from app.modules.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(admin_router)
api_router.include_router(setup1_router)
api_router.include_router(tradingview_router)
api_router.include_router(market_pack_router)
api_router.include_router(kite_router)
api_router.include_router(research_router)
